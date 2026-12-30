"""Cambios que exigen aprobación humana entre una rama base y HEAD.

Lo usa el job `approval-gate` de CI. Es la última línea de defensa: aunque un agente
salte los hooks locales (p. ej. editando con un script), el cambio aparece aquí.
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import PurePosixPath
from typing import Dict, Iterable, List, Optional, Set, Tuple

from . import gitutil
from .approved import epic_changes, requirement_changes
from .project import EPICS_FILE, Project, fold, match_any, match_glob, parse_front_matter
from .scope import DRAFT_STATUSES, approvers, changed_fields, done_approval, is_approved, locked_patterns, new_human_evidence, ready_approval, tests_sha256
from .transitions import is_allowed, skipped_approval

HUMAN_GATED_TARGETS = {"ready", "done"}
WEB_CODE = {".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts"}  # pasar un test de una a otra es lo normal al migrar a TypeScript
REVIEWABLE_DOC_STATUSES = {"draft", "in_review"}  # un documento puede volver aquí sin aviso: necesitará otra aprobación


@dataclass
class Finding:
    kind: str          # human_gate | invalid | info
    category: str      # merge | name | link | status | approval | scope | doc_approval | requirement | epic | protected | dependencies | evidence | design | tests | locked_tests | secret
    path: str
    detail: str

    def __str__(self) -> str:
        return printable(f"[{self.category}] {self.path}: {self.detail}")


def printable(text: str) -> str:
    """Escapa lo que no se puede imprimir y «##[»: un nombre de fichero no debe dar órdenes al log de GitHub Actions."""
    text = "".join(c if c.isprintable() else c.encode("unicode_escape").decode("ascii") for c in text)
    return text.replace("##[", "#\\x23[")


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


def status_history(root, base: str, head: str, path: str, prev_path: str, old: Optional[dict]) -> List[str]:
    """Estados sucesivos de una tarea: el de la base y el de cada commit que la cambia."""
    seq: List[str] = [old.get("status")] if old else []
    for commit in gitutil.commits_touching(root, base, head, sorted({path, prev_path})):
        data = _load_json(gitutil.show(root, commit, path)) or _load_json(gitutil.show(root, commit, prev_path))
        status = (data or {}).get("status")
        if status and (not seq or seq[-1] != status):
            seq.append(status)
    final = (_load_json(gitutil.show(root, head, path)) or {}).get("status")
    if final and (not seq or seq[-1] != final):
        seq.append(final)
    return seq


def _locked_paths_at(project: Project, ref: str) -> List[Tuple[str, str, str]]:
    """(tarea, estado, patrón) de los locked_paths de las tareas aprobadas en ref.

    Se leen de la base y no del árbol de trabajo: una PR no puede vaciarlos para cambiar los tests.
    """
    tasks = {path: oid for path, oid in gitutil.tree(project.root, ref).items() if project.is_task_path(path)}
    locks: List[Tuple[str, str, str]] = []
    for path, text in zip(tasks, gitutil.blobs(project.root, list(tasks.values()))):
        data = _load_json(text) or {}
        locks.extend((str(data.get("id", path)), data["status"], pattern) for pattern in locked_patterns(data))
    return locks


def _locked_test_finding(locks: List[Tuple[str, str, str]], code: str, path: str, prev_path: str) -> Optional[Finding]:
    # El fichero ya existía entre los tests bloqueados: cambiarlo, borrarlo o moverlo cambia lo aprobado.
    owners = {task for task, _, pattern in locks if match_glob(prev_path, pattern)} if code != "A" else set()
    if owners:
        return Finding("human_gate", "locked_tests", prev_path, f"cambia un test bloqueado por {', '.join(sorted(owners))} (locked_paths)")
    # Un fichero nuevo junto a ellos puede alterar lo que prueban (conftest.py, fixtures). En una tarea
    # terminada no cuenta: las tareas siguientes añaden sus tests en las mismas carpetas.
    owners = {task for task, status, pattern in locks if status != "done" and match_glob(path, pattern)}
    if owners:
        return Finding("human_gate", "locked_tests", path, f"añade un fichero a los tests bloqueados por {', '.join(sorted(owners))} (locked_paths)")
    return None


REQUIREMENT_DETAILS = {
    "approved": "requisitos que pasan a aprobados",
    "unmarked": "requisitos sin columna Estado, que contarían como aprobados",
    "edited": "cambian requisitos ya aprobados",
    "withdrawn": "requisitos aprobados que se quitan o se retiran",
}

EPIC_DETAILS = {"approved": "épicas que pasan a aprobadas", "edited": "cambian épicas ya aprobadas"}


def _product_findings(project: Project, old_ref: str, new_ref: str, code: str, path: str, prev_path: str) -> List[Finding]:
    """Aprobaciones de requisitos y épicas, que no están en la cabecera de ningún documento."""
    def texts(is_source) -> Tuple[str, str]:
        old = gitutil.show(project.root, old_ref, prev_path) if code != "A" and is_source(prev_path) else None
        new = gitutil.show(project.root, new_ref, path) if code != "D" and is_source(path) else None
        return old or "", new or ""

    findings: List[Finding] = []
    for kind, ids in requirement_changes(*texts(project.is_requirement_source)).items():
        where = prev_path if kind == "withdrawn" else path
        findings.append(Finding("human_gate", "requirement", where, f"{REQUIREMENT_DETAILS[kind]}: {', '.join(ids)}"))
    for kind, ids in epic_changes(*texts(lambda p: p == EPICS_FILE)).items():
        findings.append(Finding("human_gate", "epic", path, f"{EPIC_DETAILS[kind]}: {', '.join(ids)}"))
    return findings


def _merged_status_finding(path: str, old: dict, new: dict) -> List[Finding]:
    """Cambio de estado respecto a la base actual. `collect` descarta los que ya se ven en los commits de la rama."""
    before, after = old.get("status"), new.get("status")
    leaves_draft = before in DRAFT_STATUSES and after not in DRAFT_STATUSES and ready_approval(old) and old.get("approvals") == new.get("approvals")
    if before != after and (before == "done" or after in HUMAN_GATED_TARGETS or leaves_draft):
        return [Finding("human_gate", "status", path, f"{before} → {after} al fusionar" + (" en una tarea ya aprobada, sin otra aprobación" if leaves_draft else ""))]
    return []


def _not_an_approver(project: Project, old: dict, new: dict) -> str:
    """Aprobaciones nuevas de alguien que no está en la lista de la base, aunque antes aprobara."""
    known = {fold(name) for name in approvers(project.cfg("approval"))}
    before, after = (task.get("approvals") if isinstance(task.get("approvals"), list) else [] for task in (old, new))
    others = sorted({str(a.get("by")) for a in after if isinstance(a, dict) and a not in before and fold(str(a.get("by"))) not in known})
    return f": {', '.join(others)} no está en approval.approvers" if known and others else ""


def _tests_are_not_the_approved_ones(root, old_ref: str, new_ref: str, old: dict, new: dict) -> bool:
    """Los candados de la base no bastan: si la tarea se aprueba en esta misma PR, en la base aún no los hay."""
    approved = (ready_approval(new) or {}).get("tests_sha256")
    if not approved or not is_approved(new) or old.get("status") == "done":
        return False
    now = tests_sha256(new, gitutil.tree(root, new_ref))
    # Ya se trabajaba en ella y con los mismos tests a los dos lados: si no son los aprobados, no los ha cambiado esta PR.
    # Si vuelve de definición, sí hay que decirlo: allí los tests no están bloqueados y nadie los ha mirado.
    inherited = is_approved(old) and (ready_approval(old) or {}).get("tests_sha256") == approved and now == tests_sha256(new, gitutil.tree(root, old_ref))
    return now != approved and not inherited


def collect(project: Project, base: str, head: str = "HEAD") -> List[Finding]:
    """Lo que la rama cambia desde que nació y, si la base ha avanzado, también lo que cambiaría en ella al fusionarse.

    Sin lo segundo, una rama creada antes de una aprobación podría cambiar lo aprobado: donde nació, aún no lo estaba.
    """
    root = project.root
    born = gitutil.merge_base(root, base, head)
    findings = _compare(project, born, head, steps=True)
    if gitutil.commit_id(root, base) != born:
        merged, conflicts = gitutil.merged_tree(root, base, head)
        if merged is None:
            findings += [Finding("invalid", "merge", path, "conflicto con la rama principal: fusiónala en esta y resuélvelo") for path in conflicts]
        else:
            seen = {step for f in findings for step in _status_step(f)}
            findings += [f for f in _compare(project, base, merged, steps=False) if f not in findings and not _status_step(f) & seen]
    return findings


def _may_stop_running(project: Project, old_path: str, new_path: str) -> bool:
    """Muchas herramientas encuentran los tests por el nombre: el nuevo ya no cumple ningún patrón, o tiene otra extensión."""
    by_name = [g for g in project.cfg("test_globs") if not g.rstrip("/").endswith("**")]  # **/*Test.kt sí; **/test/** no
    old, new = PurePosixPath(old_path), PurePosixPath(new_path)
    if match_any(old_path, by_name) and not (match_any(new_path, by_name) and (old.suffix == new.suffix or {old.suffix, new.suffix} <= WEB_CODE)):
        return True
    return bool(old.suffix) and new.name.startswith(old.name + ".")  # a.js → a.js.bak, aunque su nombre no diga que es un test


def _status_step(finding: Finding) -> Set[Tuple[str, str, str]]:
    """Para no repetir un aviso: sale del mismo estado («done → in_progress al fusionar») o llega al mismo ready o done."""
    step = re.search(r"(\w+) → (\w+)", finding.detail) if finding.category == "status" else None
    if not step:
        return set()
    # Con «sin otra aprobación» no basta con llegar al mismo sitio: la rama lo enseña como un cierre normal.
    same_end = step[2] in HUMAN_GATED_TARGETS and "sin otra aprobación" not in finding.detail
    return {(finding.path, "desde", step[1])} | ({(finding.path, "hasta", step[2])} if same_end else set())


def _prefixes(paths: Iterable[str]) -> Dict[str, Set[str]]:
    """{nombre sin distinguir mayúsculas: cómo aparece escrito} de cada fichero y de las carpetas que lo contienen."""
    out: Dict[str, Set[str]] = {}
    for path in paths:
        parts = path.split("/")
        for i in range(len(parts), 0, -1):
            prefix = "/".join(parts[:i])
            if prefix in out.setdefault(fold(prefix), set()):
                break  # sus carpetas ya están
            out[fold(prefix)].add(prefix)
    return out


def _case_clash(path: str, before: Dict[str, Set[str]], after: Dict[str, Set[str]]) -> Optional[str]:
    """Con qué choca una ruta nueva en un disco que no distingue mayúsculas. No cuenta si ya chocaba antes."""
    parts = path.split("/")
    for i in range(1, len(parts) + 1):
        prefix = "/".join(parts[:i])
        others = after.get(fold(prefix), set()) - {prefix}
        if others and prefix not in before.get(fold(prefix), set()):
            return sorted(others)[0]
    return None


def _path_findings(project: Project, change: gitutil.Change, clash: Optional[str]) -> List[Finding]:
    """Lo que se sabe solo con la ruta, sin leer el contenido."""
    code, path, old_path, mode = change
    findings: List[Finding] = []
    if clash:
        findings.append(Finding("human_gate", "name", path, f"solo se diferencia de {clash} en las mayúsculas: en macOS y Windows es el mismo nombre"))
    elif code in "ARC" and project.is_lost_by_case(path):
        findings.append(Finding("human_gate", "name", path, "con estas mayúsculas, en Linux el sistema no lo encuentra y sus reglas dejan de aplicarse"))

    if "\\" in path and code != "D":
        findings.append(Finding("human_gate", "name", path, "barra invertida en el nombre: en Windows sería una carpeta y en Linux o macOS no"))
    # Un submódulo trae un repositorio entero, con sus instrucciones y su código: avisa esté donde esté.
    if mode in gitutil.LINK_MODES and (mode == gitutil.SUBMODULE or project.is_read_by_system(path) or project.is_governed(path)
                                       or project.is_test_path(path) or project.is_protected(path)):
        findings.append(Finding("human_gate", "link", path, f"{gitutil.LINK_MODES[mode]}: la puerta no vigila lo que hay detrás"))

    if project.is_protected(path) or (old_path and project.is_protected(old_path)):
        findings.append(Finding("human_gate", "protected", path, "cambio en ruta protegida (guardarraíles del sistema)"))

    if project.is_dependency_file(path) and code != "D":
        findings.append(Finding("human_gate", "dependencies", path, "cambia un fichero que declara librerías: si hay alguna nueva, comprueba que existe y es de fiar"))

    if match_any(path, project.cfg("design_files") or []) or (old_path and match_any(old_path, project.cfg("design_files") or [])):
        findings.append(Finding("human_gate", "design", path, "cambio en un diseño (.pen): revisa que coincide con lo aprobado"))

    if project.is_secret(path) and code != "D":
        findings.append(Finding("invalid", "secret", path, "fichero de secretos añadido al repositorio"))
    return findings


def _test_findings(project: Project, old_ref: str, new_ref: str, code: str, path: str, prev_path: str) -> List[Finding]:
    root, findings = project.root, []
    if project.is_test_path(prev_path) and code == "D":
        findings.append(Finding("human_gate", "tests", prev_path, "test eliminado"))
    elif project.is_test_path(prev_path) and not project.is_test_path(path):
        findings.append(Finding("human_gate", "tests", prev_path, f"deja de estar en una ruta de test (ahora en {path})"))
    elif project.is_test_path(prev_path) and _may_stop_running(project, prev_path, path):
        findings.append(Finding("human_gate", "tests", prev_path, f"con su nuevo nombre puede dejar de ejecutarse (ahora {path})"))
    if project.is_test_path(path) and code != "D":
        added = gitutil.added_lines(root, old_ref, path, new_ref)
        markers = [m for m in project.cfg("skip_markers") if any(m in line for line in added)]
        if markers:
            findings.append(Finding("human_gate", "tests", path, f"añade marcadores de test desactivado: {markers}"))
    return findings


def _status_findings(project: Project, old_ref: str, new_ref: str, path: str, prev_path: str, old: Optional[dict]) -> List[Finding]:
    """Cada cambio de estado de una tarea, commit a commit."""
    findings: List[Finding] = []
    # Una PR suele llevar varios pasos (ready → in_progress → … → done): se valida
    # cada cambio de estado commit a commit, no solo el principio y el final.
    history = status_history(project.root, old_ref, new_ref, path, prev_path, old)
    if old is None and history and history[0] not in DRAFT_STATUSES:
        if history[0] in HUMAN_GATED_TARGETS | {"blocked"}:
            findings.append(Finding("human_gate", "status", path, f"tarea nueva creada directamente en '{history[0]}'"))
        else:
            findings.append(Finding("invalid", "status", path, f"una tarea nueva debe empezar en backlog o needs_definition, no en '{history[0]}'"))
    for i, (os_, ns) in enumerate(zip(history, history[1:]), start=1):
        skipped = skipped_approval(old, history[:i], ns)
        if skipped:
            findings.append(Finding("invalid", "status", path, f"transición no permitida {os_} → {ns}: {skipped}"))
        elif not is_allowed(os_, ns):
            findings.append(Finding("human_gate", "status", path, f"{os_} → {ns}, con un estado intermedio sin registrar"))
        elif ns in HUMAN_GATED_TARGETS or os_ == "done":
            findings.append(Finding("human_gate", "status", path, f"{os_} → {ns}"))
        elif os_ in DRAFT_STATUSES and ns == "blocked" and ready_approval(old or {}):
            findings.append(Finding("human_gate", "status", path, f"{os_} → {ns} en una tarea ya aprobada: desde ahí puede seguir sin otra aprobación"))
    return findings


def _task_findings(project: Project, old_ref: str, new_ref: str, path: str, old: Optional[dict], new: dict) -> List[Finding]:
    """Lo que cambia en una tarea además de su estado: aprobaciones, evidencia y alcance."""
    root, findings = project.root, []
    if _tests_are_not_the_approved_ones(root, old_ref, new_ref, old or {}, new):
        findings.append(Finding("human_gate", "locked_tests", path, f"los tests de locked_paths no son los que había al aprobar {new.get('id')}"))
    if ((old or {}).get("approvals") or []) != (new.get("approvals") or []):
        findings.append(Finding("human_gate", "approval", path, "cambia el registro de aprobaciones" + _not_an_approver(project, old or {}, new)))
    signed = sorted({str(e.get("by")) for e in new_human_evidence(old or {}, new, project.cfg("approval"))})
    if signed:
        findings.append(Finding("human_gate", "evidence", path, f"evidencia nueva firmada por {', '.join(signed)}: comprueba que la ha escrito esa persona"))
    if new.get("status") == "done":
        if (old or {}).get("status") != "done" and "evidence_sha256" not in (done_approval(new) or {"evidence_sha256": ""}):  # sin cierre, ya es un error
            findings.append(Finding("human_gate", "evidence", path, "se cierra sin la huella de su evidencia: no se ha hecho con `aps.py approve` de esta versión, y `aps validate` solo avisa de lo que falte"))
        elif (old or {}).get("status") == "done" and (old.get("evidence") or []) != (new.get("evidence") or []):
            findings.append(Finding("human_gate", "evidence", path, "cambia la evidencia de una tarea terminada"))
    if old and is_approved(old):
        changed = changed_fields(old, new)
        if changed:
            findings.append(Finding("human_gate", "scope", path, f"cambia el alcance aprobado {changed} (estaba en '{old['status']}')"))
    return findings


def _doc_findings(project: Project, old_ref: str, new_ref: str, code: str, path: str, prev_path: str) -> List[Finding]:
    root, findings = project.root, []
    old_doc = gitutil.show(root, old_ref, prev_path) if code != "A" and project.is_governed_doc(prev_path) else None
    new_doc = gitutil.show(root, new_ref, path) if code != "D" and project.is_governed_doc(path) else None
    old_f = parse_front_matter(old_doc or "") or {}
    new_f = parse_front_matter(new_doc or "") or {}
    if old_f.get("status") == "approved":
        new_status = new_f.get("status")
        if new_doc is None:
            findings.append(Finding("human_gate", "doc_approval", prev_path, "documento aprobado eliminado o movido fuera de la documentación"))
        elif new_status == "approved" and new_doc != old_doc:
            findings.append(Finding("human_gate", "doc_approval", path, "cambia el contenido de un documento aprobado: comprueba que apruebas lo que dice ahora"))
        elif not new_status:
            findings.append(Finding("human_gate", "doc_approval", path, "documento aprobado que pierde su estado (cabecera sin status)"))
        elif new_status not in {"approved", *REVIEWABLE_DOC_STATUSES}:
            findings.append(Finding("human_gate", "doc_approval", path, f"documento aprobado que pasa a '{new_status}'"))
        elif path != prev_path:
            findings.append(Finding("human_gate", "doc_approval", path, f"documento aprobado movido desde {prev_path}"))
    if new_doc is not None:
        if new_f.get("status") == "approved" and old_f.get("status") != "approved":
            findings.append(Finding("human_gate", "doc_approval", path, "documento marcado como aprobado"))
        for key in ("approved_by", "approved_at", "approval_ref"):
            if old_f.get(key, "") != new_f.get(key, "") and new_f.get(key):
                findings.append(Finding("human_gate", "doc_approval", path, f"cambia {key}"))
                break
    return findings


def _compare(project: Project, old_ref: str, new_ref: str, steps: bool) -> List[Finding]:
    """Hallazgos entre dos commits o árboles. Con steps, valida también cada cambio de estado, commit a commit."""
    root = project.root
    project = _project_at(project, old_ref)
    locks = _locked_paths_at(project, old_ref)
    findings: List[Finding] = []
    changes = gitutil.changed_files(root, old_ref, new_ref)
    added = any(c.code in "ARC" for c in changes)
    before, after = (_prefixes(gitutil.tree(root, ref)) if added else {} for ref in (old_ref, new_ref))
    for change in changes:
        code, path, old_path, _ = change
        prev_path = old_path or path
        clash = _case_clash(path, before, after) if code in "ARC" else None
        findings.extend(_path_findings(project, change, clash))
        findings.extend(_test_findings(project, old_ref, new_ref, code, path, prev_path))
        locked_test = _locked_test_finding(locks, code, path, prev_path)
        if locked_test:
            findings.append(locked_test)

        if project.is_task_path(path) and code != "D":
            new = _load_json(gitutil.show(root, new_ref, path))
            old = _load_json(gitutil.show(root, old_ref, prev_path)) if code != "A" else None
            if new is None:
                findings.append(Finding("invalid", "status", path, "JSON de tarea inválido"))
                continue
            if steps:
                findings.extend(_status_findings(project, old_ref, new_ref, path, prev_path, old))
            elif old:
                findings.extend(_merged_status_finding(path, old, new))
            findings.extend(_task_findings(project, old_ref, new_ref, path, old, new))
        elif project.is_task_path(prev_path):
            findings.append(Finding("human_gate", "status", prev_path, "tarea eliminada o movida fuera de las carpetas de tareas"))

        findings.extend(_doc_findings(project, old_ref, new_ref, code, path, prev_path))
        findings.extend(_product_findings(project, old_ref, new_ref, code, path, prev_path))
    return findings


def to_json(findings: List[Finding]) -> str:
    data = [{key: printable(value) for key, value in asdict(f).items()} for f in findings]
    return json.dumps(data, ensure_ascii=False, indent=2)
