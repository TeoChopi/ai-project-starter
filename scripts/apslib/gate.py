"""Cambios que exigen aprobación humana entre una rama base y HEAD.

Lo usa el job `approval-gate` de CI. Es la última línea de defensa: aunque un agente
salte los hooks locales (p. ej. editando con un script), el cambio aparece aquí.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from typing import List, Optional

from . import gitutil
from .project import Project, parse_front_matter

ALLOWED_TRANSITIONS = {
    "backlog": {"needs_definition", "ready", "blocked"},
    "needs_definition": {"backlog", "ready", "blocked"},
    "ready": {"in_progress", "needs_definition", "blocked", "backlog"},
    "in_progress": {"automated_validation", "blocked", "needs_definition", "ready"},
    "automated_validation": {"human_review", "in_progress", "blocked"},
    "human_review": {"done", "in_progress", "blocked"},
    "blocked": {"backlog", "needs_definition", "ready", "in_progress"},
    "done": {"in_progress"},
}
HUMAN_GATED_TARGETS = {"ready", "done"}
INITIAL_STATUSES = {"backlog", "needs_definition"}


@dataclass
class Finding:
    kind: str          # human_gate | invalid | info
    category: str      # status | approval | doc_approval | protected | tests | secret
    path: str
    detail: str


def _load_json(text: Optional[str]) -> Optional[dict]:
    if text is None:
        return None
    try:
        data = json.loads(text)
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def _project_at(project: Project, ref: str) -> Project:
    """La clasificación usa la configuración de la base: un cambio no puede desprotegerse a sí mismo."""
    from .project import CONFIG_FILE, DEFAULT_CONFIG

    base_cfg = _load_json(gitutil.show(project.root, ref, CONFIG_FILE))
    if base_cfg is None:
        return project
    cfg = dict(DEFAULT_CONFIG)
    cfg.update(base_cfg)
    return Project(root=project.root, config=cfg)


def collect(project: Project, base: str, head: str = "HEAD") -> List[Finding]:
    root = project.root
    mb = gitutil.merge_base(root, base, head)
    project = _project_at(project, mb)
    findings: List[Finding] = []
    for code, path, old_path in gitutil.changed_files(root, base, head):
        prev_path = old_path or path

        if project.is_protected(path) or (old_path and project.is_protected(old_path)):
            findings.append(Finding("human_gate", "protected", path, "cambio en ruta protegida (guardarraíles del sistema)"))

        if project.is_secret(path) and code != "D":
            findings.append(Finding("invalid", "secret", path, "fichero de secretos añadido al repositorio"))

        if project.is_test_path(prev_path) and code == "D":
            findings.append(Finding("human_gate", "tests", prev_path, "test eliminado"))
        if project.is_test_path(path) and code in {"M", "A", "R"}:
            added = gitutil.added_lines(root, base, path, head)
            markers = [m for m in project.cfg("skip_markers") if any(m in line for line in added)]
            if markers:
                findings.append(Finding("human_gate", "tests", path, f"añade marcadores de test desactivado: {markers}"))

        if project.is_task_path(path) and code != "D":
            new = _load_json(gitutil.show(root, head, path))
            old = _load_json(gitutil.show(root, mb, prev_path)) if code != "A" else None
            if new is None:
                findings.append(Finding("invalid", "status", path, "JSON de tarea inválido"))
                continue
            ns = new.get("status")
            if old is None:
                if ns in HUMAN_GATED_TARGETS:
                    findings.append(Finding("human_gate", "status", path, f"tarea nueva creada directamente en '{ns}'"))
                elif ns not in INITIAL_STATUSES:
                    findings.append(Finding("invalid", "status", path, f"una tarea nueva debe empezar en backlog o needs_definition, no en '{ns}'"))
            else:
                os_ = old.get("status")
                if os_ != ns:
                    if ns not in ALLOWED_TRANSITIONS.get(os_, set()):
                        findings.append(Finding("invalid", "status", path, f"transición no permitida {os_} → {ns}"))
                    elif ns in HUMAN_GATED_TARGETS or os_ == "done":
                        findings.append(Finding("human_gate", "status", path, f"{os_} → {ns}"))
            if (old or {}).get("approvals") != new.get("approvals") and new.get("approvals"):
                findings.append(Finding("human_gate", "approval", path, "cambia el registro de aprobaciones"))
        elif project.is_task_path(prev_path) and code == "D":
            findings.append(Finding("human_gate", "status", prev_path, "tarea eliminada"))

        if project.is_governed_doc(path) and code != "D":
            new_f = parse_front_matter(gitutil.show(root, head, path) or "") or {}
            old_f = {} if code == "A" else (parse_front_matter(gitutil.show(root, mb, prev_path) or "") or {})
            if new_f.get("status") == "approved" and old_f.get("status") != "approved":
                findings.append(Finding("human_gate", "doc_approval", path, "documento marcado como aprobado"))
            for key in ("approved_by", "approved_at", "approval_ref"):
                if old_f.get(key, "") != new_f.get(key, "") and new_f.get(key):
                    findings.append(Finding("human_gate", "doc_approval", path, f"cambia {key}"))
                    break
    return findings


def to_json(findings: List[Finding]) -> str:
    return json.dumps([asdict(f) for f in findings], ensure_ascii=False, indent=2)
