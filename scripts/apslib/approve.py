"""Aprobaciones humanas con un comando: tareas, specs, documentos, requisitos y épicas.

`aps.py approve` lo ejecuta una persona en su terminal. Calcula los cambios, los escribe,
valida el proyecto y, si algo falla, deja todo como estaba. Después hace commit solo de
los ficheros que ha cambiado.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from . import gitutil, rules
from .project import EPICS_FILE, FRONT_RE, REQ_ID_RE, Project, fold, parse_front_matter, repeated_json_keys
from .scope import evidence_sha256, ready_approval, scope_sha256, tests_sha256
from .transitions import committed_status, is_allowed

READY_FROM = {"backlog", "needs_definition", "blocked"}
PROTECTED_BRANCHES = {"main", "master"}


class ApproveError(Exception):
    pass


@dataclass
class Plan:
    texts: Dict[Path, str] = field(default_factory=dict)      # contenido nuevo por fichero
    originals: Dict[Path, str] = field(default_factory=dict)  # contenido original por fichero
    lines: List[str] = field(default_factory=list)             # lo que se ha hecho, para la persona
    needs_pr: List[str] = field(default_factory=list)          # objetivos que necesitan --pr
    warnings: List[str] = field(default_factory=list)          # avisos de las tareas aprobadas

    def text(self, path: Path) -> str:
        if path not in self.texts:
            self.originals[path] = path.read_text(encoding="utf-8")
            self.texts[path] = self.originals[path]
        return self.texts[path]

    def set(self, path: Path, text: str) -> None:
        self.text(path)
        self.texts[path] = text


# ---------------------------------------------------------------------------
# Ayudas de entorno: quién aprueba y qué PR
# ---------------------------------------------------------------------------
def _gh_in(root: Path, *args: str) -> Optional[str]:
    if not shutil.which("gh"):
        return None
    try:
        proc = subprocess.run(["gh", *args], capture_output=True, text=True, timeout=20, cwd=root)
    except (OSError, subprocess.TimeoutExpired):
        return None
    out = proc.stdout.strip()
    return out if proc.returncode == 0 and out else None


def detect_pr(root: Path) -> Optional[str]:
    """URL de la PR abierta para la rama actual, si `gh` está instalado y autenticado."""
    return _gh_in(root, "pr", "view", "--json", "url", "--jq", ".url")


def detect_user(root: Path) -> Optional[str]:
    return _gh_in(root, "api", "user", "--jq", ".login")


def resolve_approver(project: Project, given: Optional[str]) -> str:
    approvers = project.cfg("approval").get("approvers") or []
    by = given or (approvers[0] if len(approvers) == 1 else None) or detect_user(project.root)
    if not by:
        raise ApproveError("No sé quién aprueba: indícalo con --by <tu-usuario-de-GitHub>.")
    if not approvers:
        return by
    match = next((a for a in approvers if fold(a) == fold(by)), None)  # en GitHub, Ana y ana son el mismo usuario
    if match is None:
        raise ApproveError(f"{by} no está en ai-project.json → approval.approvers {approvers}.")
    return match


# ---------------------------------------------------------------------------
# Ediciones
# ---------------------------------------------------------------------------
def set_front_matter(text: str, values: Dict[str, str]) -> str:
    m = FRONT_RE.match(text)
    if not m:
        raise ApproveError("no tiene cabecera (front matter)")
    body = m.group(1).split("\n")
    pending = dict(values)
    for i, line in enumerate(body):
        key = line.split(":", 1)[0].strip() if ":" in line and not line.startswith((" ", "\t", "#")) else None
        if key in pending:
            body[i] = f"{key}: {pending.pop(key)}"
    body.extend(f"{k}: {v}" for k, v in pending.items())
    start, end = m.span(1)
    return text[:start] + "\n".join(body) + text[end:]


def _quote(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def approve_doc(plan: Plan, project: Project, path: Path, by: str, today: str, pr: Optional[str]) -> bool:
    rel = project.rel(path)
    front = parse_front_matter(plan.text(path))
    if front is None:
        raise ApproveError(f"{rel}: no tiene cabecera (front matter); no es un documento aprobable")
    if front.get("status") == "approved":
        plan.lines.append(f"{rel}: ya estaba aprobado")
        return False
    values = {"status": "approved", "approved_by": _quote(by), "approved_at": _quote(today)}
    if pr:
        values["approval_ref"] = _quote(pr)
    plan.set(path, set_front_matter(plan.text(path), values))
    plan.lines.append(f"{rel}: {front.get('status') or 'sin estado'} → approved")
    return True


def _requirement_rows(text: str) -> List[Tuple[int, str, int]]:
    """(línea, ID, columna de Estado) de cada fila de requisito con columna Estado."""
    rows = []
    header: Optional[List[str]] = None
    in_code = False
    for idx, line in enumerate(text.split("\n")):
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code or not line.lstrip().startswith("|"):
            header = None if not in_code else header
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue
        if header is None:
            header = [c.lower() for c in cells]
            continue
        if cells and REQ_ID_RE.match(cells[0]):
            for name in ("estado", "status"):
                if name in header:
                    rows.append((idx, cells[0], header.index(name)))
                    break
    return rows


def approve_requirements(plan: Plan, project: Project, path: Path, ids: Optional[List[str]] = None) -> List[str]:
    """Pasa a «Aprobado» las filas de requisito (todas las del fichero si ids es None)."""
    registry, _ = project.requirements()
    lines = plan.text(path).split("\n")
    done = []
    for idx, rid, col in _requirement_rows(plan.text(path)):
        if ids is not None and rid not in ids:
            continue
        req = registry.get(rid)
        if req is None or req.file != project.rel(path) or req.is_approved:
            continue  # fila de ejemplo, de otro fichero o ya aprobada
        parts = lines[idx].split("|")
        # parts[0] es lo anterior a la primera barra; la columna c está en parts[c + 1]
        cell = parts[col + 1]
        width = len(cell)
        parts[col + 1] = (" Aprobado ").ljust(width)
        lines[idx] = "|".join(parts)
        done.append(rid)
    if done:
        plan.set(path, "\n".join(lines))
    return done


def _committed_files(project: Project) -> Dict[str, str]:
    try:
        return gitutil.tree(project.root, "HEAD")
    except gitutil.GitError:
        return {}  # sin repositorio o sin ningún commit


def approve_task(plan: Plan, project: Project, path: Path, by: str, today: str,
                 pr: Optional[str], risk: Optional[str], checked: Optional[str] = None) -> None:
    rel = project.rel(path)
    repeated = repeated_json_keys(plan.text(path))
    if repeated:  # al reescribir el JSON desaparecería una de las dos, y no se sabe cuál has leído
        raise ApproveError(f"{rel}: claves repetidas {repeated}. Deja solo la buena y repite.")
    data = json.loads(plan.text(path))
    tid, old = data.get("id"), data.get("status")
    entry = {"by": by, "at": today}
    if checked and (risk or old != "human_review"):
        raise ApproveError(f"--comprobado es para cerrar una tarea que está en human_review, y {tid} está en '{old}'")
    fingerprint = scope_sha256(data)
    stale = old == "ready" and (ready_approval(data) or {}).get("scope_sha256") != fingerprint
    if risk:
        entry = {"gate": "risk_accepted", **entry, "conditions": risk}
        plan.lines.append(f"{tid}: riesgo aceptado ({old})")
    elif old in READY_FROM or stale:
        data["status"] = "ready"
        entry = {"gate": "ready", **entry, "scope_sha256": fingerprint}
        tests = tests_sha256(data, _committed_files(project))
        if tests:
            before = (ready_approval(data) or {}).get("tests_sha256")
            if before and before != tests:
                plan.warnings.append(f"{tid}: los tests bloqueados no son los de la aprobación anterior. Revísalos en la PR")
            entry["tests_sha256"] = tests
        plan.lines.append(f"{tid}: alcance aprobado de nuevo (ready)" if stale else f"{tid}: {old} → ready")
    elif old == "human_review":
        if not pr:
            plan.needs_pr.append(tid)
            return
        wrong = [e for e in rules.validate_project(project).errors if e.startswith(f"{rel}:")]
        if wrong:  # algunos, como una ejecución de CI de otro repositorio, en una tarea terminada solo son avisos
            raise ApproveError("\n".join(f"ERROR: {e}" for e in wrong))
        reviews = (project.cfg("risk_policy").get(data.get("risk", "medium")) or {}).get("required_reviews") or []
        if "human" in reviews and not checked:  # aunque ya haya una comprobación con tu nombre: puede no ser tuya
            raise ApproveError(f"{tid} es de riesgo {data.get('risk')}: di qué has comprobado tú con `aps.py approve {tid} --comprobado \"…\"`")
        data["status"] = "done"
        if checked:
            data.setdefault("evidence", []).append({"type": "manual_check", "ref": pr, "summary": checked, "by": by, "verdict": "PASS", "created_at": today})
        entry = {"gate": "done", **entry, "ref": pr, "evidence_sha256": evidence_sha256(data)}
        plan.lines.append(f"{tid}: human_review → done")
    elif old in ("ready", "done"):
        raise ApproveError(f"{tid} ya está en '{old}'")
    else:
        raise ApproveError(f"{tid} está en '{old}': el agente aún no ha terminado (para cerrarla tiene que llegar a human_review)")
    if not stale and entry["gate"] in ("ready", "done") and not is_allowed(old, entry["gate"]):
        raise ApproveError(f"{tid} está en '{old}': no puede pasar a '{entry['gate']}'")
    committed = committed_status(project.root, rel)
    if not risk and committed not in (None, old) and not is_allowed(committed, entry["gate"]):
        # La puerta valida los estados commit a commit: un salto no se arregla con más commits.
        raise ApproveError(f"En el último commit, {tid} está en '{committed}'. Haz commit del paso a '{old}' y repite.")
    data.setdefault("approvals", []).append(entry)
    plan.set(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def approve_epic(plan: Plan, project: Project, epic_id: str) -> None:
    path = project.root / EPICS_FILE
    data = json.loads(plan.text(path))
    epic = next((e for e in data.get("epics", []) if e.get("id") == epic_id), None)
    if epic is None:
        raise ApproveError(f"No existe la épica {epic_id} en {EPICS_FILE}")
    if epic.get("status") == "approved":
        plan.lines.append(f"{epic_id}: ya estaba aprobada")
        return
    plan.lines.append(f"{epic_id}: {epic.get('status')} → approved")
    epic["status"] = "approved"
    plan.set(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


# ---------------------------------------------------------------------------
# Orquestación
# ---------------------------------------------------------------------------
def build_plan(project: Project, targets: List[str], by: str, today: str,
               pr: Optional[str], risk: Optional[str], checked: Optional[str] = None) -> Plan:
    plan = Plan()
    tasks = {}
    for t in (t for t in project.load_tasks() if t.data):
        tid = t.data.get("id")
        if tid in targets and tid in tasks:
            raise ApproveError(f"{tid} está en {tasks[tid].rel} y en {t.rel}. Deja solo una y repite.")
        tasks[tid] = t
    specs = {(s.front or {}).get("id"): s for s in project.specs() if s.front}
    registry, _ = project.requirements()
    for target in targets:
        if target in tasks:
            approve_task(plan, project, tasks[target].path, by, today, pr, risk, checked)
            continue
        if risk:
            raise ApproveError("--riesgo solo vale para tareas (TASK-###)")
        if checked:
            raise ApproveError("--comprobado solo vale para tareas (TASK-###)")
        if target in specs:
            spec_path = project.root / specs[target].spec_rel
            approve_doc(plan, project, spec_path, by, today, pr)
            reqs = approve_requirements(plan, project, spec_path)
            if reqs:
                plan.lines.append(f"{target}: requisitos aprobados {', '.join(reqs)}")
            continue
        if re.fullmatch(r"EP-[0-9]{3,}", target):
            approve_epic(plan, project, target)
            continue
        if REQ_ID_RE.match(target):
            req = registry.get(target)
            if req is None:
                raise ApproveError(f"No existe el requisito {target}")
            if not approve_requirements(plan, project, project.root / req.file, [target]):
                plan.lines.append(f"{target}: ya estaba aprobado")
            else:
                plan.lines.append(f"{target}: {req.status} → Aprobado")
            continue
        path = (project.root / target).resolve()
        if path.is_file() and project.is_governed_doc(project.rel(path)):
            approve_doc(plan, project, path, by, today, pr)
            continue
        raise ApproveError(f"No sé qué aprobar con «{target}»: usa TASK-###, SPEC-###, EP-###, FR/NFR/BR-### o la ruta de un documento")
    return plan


def apply(project: Project, plan: Plan) -> List[str]:
    """Escribe, valida y devuelve los errores de los ficheros tocados (deshace si hay)."""
    for path, text in plan.texts.items():
        path.write_text(text, encoding="utf-8")
    rep = rules.validate_project(Project.load(project.root))
    touched = [project.rel(p) for p in plan.texts]
    errors = [e for e in rep.errors if any(e.startswith(t) for t in touched)]
    plan.warnings += [w for w in rep.warnings if any(w.startswith(t) for t in touched if project.is_task_path(t))]
    if errors:
        for path, text in plan.originals.items():
            path.write_text(text, encoding="utf-8")
    return errors


def commit(project: Project, plan: Plan, summary: str) -> Tuple[bool, str]:
    paths = [project.rel(p) for p in plan.texts if plan.texts[p] != plan.originals.get(p)]
    if not paths:
        return True, "sin cambios"
    gitutil.git(project.root, "add", "--", *paths)
    proc = subprocess.run(["git", "-C", str(project.root), "commit", "-m", summary, "--", *paths],
                          capture_output=True, text=True)
    return proc.returncode == 0, (proc.stdout + proc.stderr).strip()


def push_if_tracked(project: Project) -> Tuple[Optional[bool], str]:
    """Hace push si la rama ya tiene remoto (la rama de una PR). None si no tiene."""
    up = subprocess.run(["git", "-C", str(project.root), "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}"],
                        capture_output=True, text=True)
    if up.returncode != 0:
        return None, ""
    proc = subprocess.run(["git", "-C", str(project.root), "push"], capture_output=True, text=True)
    return proc.returncode == 0, (proc.stdout + proc.stderr).strip()


def current_branch(project: Project) -> Optional[str]:
    if not gitutil.is_repo(project.root):
        return None
    return gitutil.current_branch(project.root)
