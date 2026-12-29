#!/usr/bin/env python3
"""Puerta de aprobación humana para PR (GitHub Actions).

Lee los hallazgos de `aps.py gate` y comprueba que una persona autorizada ha aprobado:
- modo team: revisiones APPROVED de aprobadores (o de cualquier persona distinta del autor
  si la lista está vacía) sobre el último commit de la PR;
- modo solo: la etiqueta de aprobación puesta por un aprobador. Cada push nuevo retira la
  etiqueta, así que la aprobación siempre corresponde a lo último que se ha revisado.

Solo usa la biblioteca estándar. La lógica está en `evaluate()` para poder probarla.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from typing import List, Optional, Tuple

API = os.environ.get("GITHUB_API_URL", "https://api.github.com")


# Un comentario posterior no cambia lo que esa persona decidió.
DECISIONS = {"APPROVED", "CHANGES_REQUESTED", "DISMISSED"}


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
    last = None
    for ev in label_events:
        if ev.get("event") == "labeled" and (ev.get("label") or {}).get("name") == label:
            last = ev
    actor = ((last or {}).get("actor") or {})
    if not last or actor.get("type") != "User" or actor.get("login", "").lower() not in approvers:
        return False, msgs + [f"La etiqueta '{label}' no la ha puesto un aprobador ({sorted(approvers)})."]
    # Defensa adicional: la etiqueta tiene que ser posterior al último commit revisado, por si no se pudo retirar.
    if head_committed_at and (last.get("created_at") or "") < head_committed_at:
        return False, msgs + [f"La etiqueta '{label}' es anterior al último commit ({head_committed_at}): quítala, revisa los cambios nuevos y vuelve a ponerla."]
    return True, msgs + [f"Aprobado con la etiqueta '{label}' por {actor.get('login')}."]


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


def _api_ok(path: str, token: str, method: str) -> bool:
    req = urllib.request.Request(f"{API}{path}", method=method, headers={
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
    label = cfg.get("approval", {}).get("label", "human-approved")
    labels = [l.get("name") for l in pr.get("labels", [])]

    if event.get("action") == "synchronize" and label in labels:
        removed = _api_ok(f"/repos/{repo}/issues/{number}/labels/{label}", token, method="DELETE")
        labels.remove(label)
        if removed:
            print(f"Push nuevo: se retira '{label}'. Hay que revisar y aprobar de nuevo.")
        else:
            print(f"::error::Push nuevo, pero no se pudo retirar '{label}'. Quítala a mano antes de volver a aprobar.")

    reviews = _paged(f"/repos/{repo}/pulls/{number}/reviews", token)
    head_commit = _api(f"/repos/{repo}/commits/{head_sha}", token) or {}
    head_committed_at = ((head_commit.get("commit") or {}).get("committer") or {}).get("date", "")
    events = _paged(f"/repos/{repo}/issues/{number}/events", token)
    ok, msgs = evaluate(findings, cfg, author=(pr.get("user") or {}).get("login", ""), head_sha=head_sha,
                        reviews=reviews, labels=labels, label_events=events, head_committed_at=head_committed_at)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    text = "\n".join(f"- {m}" for m in msgs)
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write(f"## Puerta de aprobación humana: {'✅' if ok else '❌'}\n\n{text}\n")
    print(text)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
