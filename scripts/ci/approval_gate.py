#!/usr/bin/env python3
"""Puerta de aprobación humana para PR (GitHub Actions).

Lee los hallazgos de `aps.py gate` y comprueba que una persona autorizada ha aprobado:
- modo team: revisiones APPROVED de aprobadores (o de cualquier persona distinta del autor
  si la lista está vacía) sobre el último commit de la PR;
- modo solo: la etiqueta de aprobación puesta por un aprobador sobre ese commit. La etiqueta es de
  la PR, no del commit: al ponerla, se guarda un estado en el commit, y después solo vale con él.
  Cada push nuevo la retira.

Solo usa la biblioteca estándar. La lógica está en `evaluate()` para poder probarla.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request
from typing import List, Optional, Tuple

API = os.environ.get("GITHUB_API_URL", "https://api.github.com")


# Un comentario posterior no cambia lo que esa persona decidió.
DECISIONS = {"APPROVED", "CHANGES_REQUESTED", "DISMISSED"}

# Estado que guarda en el commit que alguien lo aprobó con la etiqueta. Solo cuenta si lo escribe el workflow.
STATUS = "approval-gate/commit-revisado"
WORKFLOW_USER = ("github-actions[bot]", "Bot")


def evaluate(findings: List[dict], cfg: dict, *, author: str, head_sha: str, reviews: List[dict],
             labels: List[str], label_events: List[dict], head_committed_at: str = "") -> Tuple[bool, List[str]]:
    msgs: List[str] = []
    invalid = [f for f in findings if f.get("kind") == "invalid"]
    gated = [f for f in findings if f.get("kind") == "human_gate"]
    for f in invalid:
        msgs.append(f"INVÁLIDO [{f['category']}] {f['path']}: {f['detail']}")
    if invalid:
        return False, msgs + ["Corrige los cambios inválidos; no se pueden aprobar."]
    if not gated:
        return True, msgs + ["Sin cambios que requieran aprobación humana."]
    for f in gated:
        msgs.append(f"Requiere aprobación humana [{f['category']}] {f['path']}: {f['detail']}")

    approval = cfg.get("approval", {})
    mode = approval.get("mode", "solo")
    approvers = {a.lower() for a in approval.get("approvers", [])}
    needed = int(approval.get("min_approvals", 1))

    if mode == "team":
        latest = {}
        for r in reviews:
            user = (r.get("user") or {})
            if user.get("type") != "User" or r.get("state") not in DECISIONS:
                continue
            latest[user.get("login", "").lower()] = r
        ok_users = [u for u, r in latest.items()
                    if r.get("state") == "APPROVED" and r.get("commit_id") == head_sha and u != author.lower()
                    and (not approvers or u in approvers)]
        if len(ok_users) >= needed:
            return True, msgs + [f"Aprobado por: {', '.join(sorted(ok_users))}"]
        return False, msgs + [f"Faltan aprobaciones: {len(ok_users)}/{needed} sobre el commit {head_sha[:7]} (aprobadores: {sorted(approvers) or 'cualquier persona distinta del autor'})."]

    label = approval.get("label", "human-approved")
    if not approvers:
        return False, msgs + ["Modo solo sin approval.approvers en ai-project.json: no se puede verificar quién aprueba."]
    if label not in labels:
        return False, msgs + [f"Falta la etiqueta '{label}'. Revisa el diff y añádela tú (un agente no puede)."]
    last = last_label_event(label_events, label)
    actor = last.get("actor") or {}
    if last.get("event") != "labeled" or actor.get("type") != "User" or actor.get("login", "").lower() not in approvers:
        return False, msgs + [f"La etiqueta '{label}' no la ha puesto un aprobador ({sorted(approvers)})."]
    # Defensa adicional: la etiqueta tiene que ser posterior al último commit revisado, por si no se pudo retirar.
    if head_committed_at and (last.get("created_at") or "") < head_committed_at:
        return False, msgs + [f"La etiqueta '{label}' es anterior al último commit ({head_committed_at}): quítala, revisa los cambios nuevos y vuelve a ponerla."]
    return True, msgs + [f"Aprobado con la etiqueta '{label}' por {actor.get('login')}."]


def last_label_event(events: List[dict], label: str) -> dict:
    """La última vez que alguien puso o quitó esa etiqueta. La API las da en orden."""
    return next((ev for ev in reversed(events) if ev.get("event") in ("labeled", "unlabeled")
                 and (ev.get("label") or {}).get("name") == label), {})


def fingerprint(findings: List[dict]) -> str:
    """Resume los avisos que hay que aprobar. En el mismo commit pueden ser otros si `main` avanza."""
    gated = sorted([f["category"], f["path"], f["detail"]] for f in findings if f.get("kind") == "human_gate")
    return hashlib.sha256(json.dumps(gated).encode()).hexdigest()[:16]


def is_labeling(event: dict, label: str, approvers: List[str], attempt: str) -> bool:
    """¿Se ejecuta porque un aprobador acaba de poner la etiqueta? Entonces aprueba el commit de este evento.

    Repetir la ejecución repite el evento, aunque ya nadie esté aprobando nada: solo vale la primera.
    """
    sender = (event.get("sender") or {}).get("login", "")
    return (event.get("action") == "labeled" and (event.get("label") or {}).get("name") == label and attempt == "1"
            and sender.lower() in {a.lower() for a in approvers})


def saved_approval(statuses: List[dict], findings: List[dict], labeling, head_sha: str, label: str) -> Tuple[bool, str]:
    """¿Se puso esta etiqueta (`labeling`, el id de cuando se puso) sobre este commit, y para aprobar esto mismo?"""
    again = f"quita la etiqueta '{label}', revisa la PR y vuelve a ponerla."
    saved = [(s.get("description") or "").split(" · ")[1:] for s in statuses if s.get("context") == STATUS
             and ((s.get("creator") or {}).get("login"), (s.get("creator") or {}).get("type")) == WORKFLOW_USER]
    if [str(labeling), fingerprint(findings)] in saved:
        return True, ""
    if str(labeling) in [s[0] for s in saved if s]:
        return False, f"Desde que aprobaste el commit {head_sha[:7]} ha cambiado lo que hay que aprobar: {again}"
    return False, f"No consta que la etiqueta '{label}' se pusiera sobre el commit {head_sha[:7]}: {again}"


def as_code(text: str) -> str:
    """Código en Markdown: un nombre de fichero no debe poder escribir formato ni enlaces en el resumen."""
    ticks = "`" * (max(map(len, re.findall("`+", text)), default=0) + 1)
    return f"{ticks} {text} {ticks}"


# ---------------------------------------------------------------------------
def _api(path: str, token: str, method: str = "GET") -> Optional[object]:
    req = urllib.request.Request(f"{API}{path}", method=method, headers={
        "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read()
            return json.loads(body) if body else None
    except urllib.error.HTTPError as exc:
        if method != "GET":
            print(f"AVISO: {method} {path} → {exc.code}", file=sys.stderr)
            return None
        raise


def _api_ok(path: str, token: str, method: str, body: Optional[dict] = None) -> bool:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(f"{API}{path}", method=method, data=data, headers={
        "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"})
    try:
        with urllib.request.urlopen(req, timeout=30):
            return True
    except urllib.error.HTTPError as exc:
        print(f"AVISO: {method} {path} → {exc.code}", file=sys.stderr)
        return False


def _paged(path: str, token: str) -> List[dict]:
    out, page = [], 1
    while True:
        sep = "&" if "?" in path else "?"
        chunk = _api(f"{path}{sep}per_page=100&page={page}", token) or []
        out.extend(chunk)
        if len(chunk) < 100:
            return out
        page += 1


def main() -> int:
    findings_path, cfg_path = sys.argv[1], sys.argv[2]
    findings = json.loads(open(findings_path, encoding="utf-8").read())
    cfg = json.loads(open(cfg_path, encoding="utf-8").read())
    event = json.loads(open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8").read())
    pr = event.get("pull_request") or {}
    repo = os.environ["GITHUB_REPOSITORY"]
    token = os.environ.get("GITHUB_TOKEN", "")
    number = pr.get("number")
    head_sha = (pr.get("head") or {}).get("sha", "")
    approval = cfg.get("approval", {})
    label = approval.get("label", "human-approved")
    attempt = os.environ.get("GITHUB_RUN_ATTEMPT", "")
    # El evento dice cómo estaba la PR cuando ocurrió. Si se ejecuta tarde o se repite, puede haber cambiado.
    now = _api(f"/repos/{repo}/pulls/{number}", token) or {}
    labels = [l.get("name") for l in now.get("labels", [])]
    had_label = label in [l.get("name") for l in pr.get("labels", [])]

    # Con la PR cerrada, un push no lanza nada: se ve al reabrirla.
    if event.get("action") in ("synchronize", "reopened") and attempt == "1" and had_label and label in labels:
        what = "Push nuevo" if event["action"] == "synchronize" else "PR reabierta"
        removed = _api_ok(f"/repos/{repo}/issues/{number}/labels/{label}", token, method="DELETE")
        labels.remove(label)
        if removed:
            print(f"{what}: se retira '{label}'. Hay que revisar y aprobar de nuevo.")
        else:
            print(f"::error::{what}, pero no se pudo retirar '{label}'. Quítala a mano antes de volver a aprobar.")

    reviews = _paged(f"/repos/{repo}/pulls/{number}/reviews", token)
    head_commit = _api(f"/repos/{repo}/commits/{head_sha}", token) or {}
    head_committed_at = ((head_commit.get("commit") or {}).get("committer") or {}).get("date", "")
    events = _paged(f"/repos/{repo}/issues/{number}/events", token)
    ok, msgs = evaluate(findings, cfg, author=(pr.get("user") or {}).get("login", ""), head_sha=head_sha,
                        reviews=reviews, labels=labels, label_events=events, head_committed_at=head_committed_at)
    if ok and approval.get("mode", "solo") != "team" and any(f.get("kind") == "human_gate" for f in findings):
        labeling = last_label_event(events, label).get("id")
        is_last_commit = (now.get("head") or {}).get("sha") == head_sha
        if is_labeling(event, label, approval.get("approvers", []), attempt) and is_last_commit:
            saved = _api_ok(f"/repos/{repo}/statuses/{head_sha}", token, method="POST", body={
                "state": "success", "context": STATUS,
                "description": f"Etiqueta puesta por {event['sender']['login']} · {labeling} · {fingerprint(findings)}"})
            if not saved:  # en una PR desde un fork, el token es de solo lectura
                print("::warning::No se ha podido guardar la aprobación en el commit. Si la PR vuelve a pasar por aquí "
                      f"antes de fusionarla, tendrás que quitar '{label}' y volver a ponerla.")
        else:
            ok, why = saved_approval(_paged(f"/repos/{repo}/commits/{head_sha}/statuses", token), findings, labeling, head_sha, label)
            msgs = msgs if ok else msgs[:-1] + [why]
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        lines = "\n".join(f"- {as_code(m)}" for m in msgs)
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write(f"## Puerta de aprobación humana: {'✅' if ok else '❌'}\n\n{lines}\n")
    print("\n".join(f"- {m}" for m in msgs))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
