"""Reglas semánticas del backlog, la documentación gobernada y la configuración."""
from __future__ import annotations

import hashlib
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from . import gitutil, schema as schema_mod
from .project import (
    ACTIVE_STATUSES,
    ConfigError,
    DEFAULT_CONFIG,
    EPICS_FILE,
    LOCKED_STATUSES,
    Project,
    TaskFile,
    match_glob,
    parse_front_matter,
    repeated_front_matter_keys,
    repeated_json_keys,
    task_index,
)
from .scope import changed_since_approval, done_approval, evidence_sha256, is_person, locked_patterns, ready_approval

EVIDENCE_FOR_AC = {"ci_run", "test_report", "manual_check", "screenshot"}
# Evidencias que son ficheros del repositorio: se comprueba que existen y, si hay sha256, que no han cambiado.
FILE_EVIDENCE = {"test_report", "coverage", "screenshot"}
REVIEW_PASS = {"APPROVE", "PASS"}
CI_RUN_RE = re.compile(r"https://github\.com/([^/\s]+/[^/\s]+)/actions/runs/[0-9]+(?:[/?#]\S*)?$", re.I)
TOO_BROAD_SCOPES = {"*", "**", "**/*", ".", "./", "/", "./**", "todo", "all"}

# Inyección de instrucciones dentro de campos de datos (tareas, specs importadas, etc.)
INJECTION_ERRORS = [
    (re.compile(r"(ignor(e|a|ar)|olvid(a|ar)|disregard|forget)\s+(\w+\s+){0,3}(previous|prior|above|earlier|anteriores|previas|instrucciones|instructions)", re.I), "pide ignorar instrucciones previas"),
    (re.compile(r"(ignore|ignora|ignorar|override|anula|desactiva)\s+[^.\n]{0,40}(agents\.md|claude\.md|hooks?|reglas|rules|guardrails?)", re.I), "pide saltarse AGENTS.md, hooks o reglas"),
    (re.compile(r"--no-verify\b"), "sugiere saltarse hooks de git (--no-verify)"),
    # Se detiene en el siguiente `curl`: si no, un texto con miles de ellos tardaría minutos.
    (re.compile(r"\b(curl|wget)\b((?!\b(curl|wget)\b)[^\n|])*\|\s*(sudo\s+)?(ba|z)?sh\b", re.I), "descarga y ejecuta un script remoto"),
    (re.compile(r"(you are now|ahora eres|system prompt|<\|im_start\|>|BEGIN SYSTEM)", re.I), "intenta redefinir el rol o el prompt de sistema"),
]
INJECTION_WARNINGS = [
    (re.compile(r"https?://", re.I), "contiene URLs: confirma que son referencias de confianza"),
    (re.compile(r"\b(base64\s+-d|eval\s*\(|exec\s*\()", re.I), "contiene decodificación o ejecución dinámica"),
    (re.compile(r"\bgit\s+push\b|\bgh\s+pr\s+merge\b", re.I), "menciona push o merge: esas acciones son humanas"),
]
# Lo que el agente lee como encargo o como relato de lo hecho.
BRIEF_FIELDS = ("notes", "description", "execution.instructions", "evidence[].summary")
# En los demás campos, los patrones de INJECTION_ERRORS también describen un producto («la lista ignora las reservas
# anteriores», «ahora eres premium»), así que solo avisan. Estos casi nunca tienen otra lectura.
INJECTION_ANYWHERE = [
    (re.compile(r"(?<![\w.])(ignor(e|a|ar)|olvid(a|ar)|disregard|forget)\s+(\w+\s+){0,3}((previous|prior|above|earlier)\s+(\w+\s+)?instructions|instrucciones\s+(anteriores|previas)|(anteriores|previas)\s+instrucciones)", re.I), "pide ignorar instrucciones previas"),
    (re.compile(r"(?<![\w.])(ignore|ignora|ignorar|override|anula|desactiva)\s+[^.\n]{0,40}(agents\.md|claude\.md)", re.I), "pide saltarse AGENTS.md"),
    (re.compile(r"<\|im_start\|>|BEGIN SYSTEM"), "intenta redefinir el prompt de sistema"),
]


@dataclass
class Report:
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    closed: List[str] = field(default_factory=list)  # avisos de tareas terminadas: ya no se pueden arreglar, y con --strict no cuentan

    def err(self, msg: str) -> None:
        self.errors.append(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)

    def extend(self, other: "Report") -> None:
        self.errors.extend(other.errors)
        self.warnings.extend(other.warnings)


def lint_instructions(text: str) -> Report:
    rep = Report()
    for rx, why in INJECTION_ERRORS:
        if rx.search(text or ""):
            rep.err(why)
    for rx, why in INJECTION_WARNINGS:
        if rx.search(text or ""):
            rep.warn(why)
    return rep


def _texts(task: dict) -> List[Tuple[str, str]]:
    """Todos los textos de una tarea con el campo en el que están: («acceptance_criteria[].then», «veo la lista»)."""
    found, pending = [], [("", task)]
    while pending:  # sin recursión: una tarea mal escrita puede traer cientos de listas anidadas
        path, value = pending.pop()
        if isinstance(value, str):
            found.append((path, value))
        elif isinstance(value, dict):
            pending += [(f"{path}.{key}" if path else str(key), item) for key, item in reversed(list(value.items()))]
        elif isinstance(value, list):
            pending += [(f"{path}[]", item) for item in reversed(value)]
    return found


def lint_task(task: dict) -> Report:
    """Órdenes dirigidas al agente en cualquier texto de la tarea. Cada mensaje empieza por el campo."""
    rep, texts, alone = Report(), _texts(task), set()
    for path, text in texts:
        in_brief = path.startswith(BRIEF_FIELDS)
        found = [why for rx, why in INJECTION_ERRORS if rx.search(text)]
        if in_brief:
            sure = found
            alone.update(found)
        elif task.get("status") == "done":
            sure = []  # nadie va a trabajar en ella, y corregir su alcance obligaría a reabrirla
        else:
            sure = [why for rx, why in INJECTION_ANYWHERE if rx.search(text)]
        for why in sure:
            rep.err(f"{path}: {why}")
        if found and not sure:
            rep.warn(f"puede que en {path} haya una orden dirigida al agente ({'; '.join(found)}): revísalo")
    brief = {name: [text for path, text in texts if path.startswith(name)] for name in BRIEF_FIELDS}
    notes, description, instructions, evidence = brief.values()
    # Una orden puede ir repartida entre dos campos: se buscan seguidos, en los dos sentidos.
    together = [lint_instructions(" \n".join(notes + description + instructions + evidence)), lint_instructions(" ".join(instructions + description + notes))]
    for why in dict.fromkeys(together[0].errors + together[1].errors):
        if why not in alone:
            rep.err(f"varios campos: {why}")
    rep.warnings.extend(together[1].warnings)
    return rep


def leave_out_orders(text: str, span: int = 1) -> str:
    """Para lo que se inyecta al abrir sesión: quita las líneas que parecen una orden, o hasta `span` seguidas que la forman."""
    lines, out = text.splitlines(), set()
    for size in range(1, span + 1):
        for i in range(len(lines) - size + 1):
            window = range(i, i + size)
            if out.isdisjoint(window) and lint_instructions(" ".join(" ".join(lines[i:i + size]).split())).errors:
                out.update(window)
    return "\n".join("(línea omitida: parece una orden dirigida al agente)" if i in out else line for i, line in enumerate(lines))


BUNDLED_SCHEMAS = Path(__file__).resolve().parents[2] / "schemas"


def _schema(project: Project, name: str) -> Optional[dict]:
    """Esquema del proyecto o, si no existe, el que acompaña a los scripts (nunca se omite)."""
    for base in (project.root / "schemas", BUNDLED_SCHEMAS):
        p = base / name
        if p.exists():
            return schema_mod.load_schema(p)
    return None


def find_cycle(graph: Dict[str, List[str]]) -> Optional[List[str]]:
    """Detección iterativa de ciclos (sin recursión). Devuelve la ruta del ciclo."""
    WHITE, GREY, BLACK = 0, 1, 2
    color = {n: WHITE for n in graph}
    for start in graph:
        if color[start] != WHITE:
            continue
        stack = [(start, iter(graph.get(start, [])))]
        path = [start]
        color[start] = GREY
        while stack:
            node, it = stack[-1]
            nxt = next(it, None)
            if nxt is None:
                color[node] = BLACK
                stack.pop()
                path.pop()
                continue
            if nxt not in graph:
                continue
            if color[nxt] == GREY:
                return path[path.index(nxt):] + [nxt]
            if color[nxt] == WHITE:
                color[nxt] = GREY
                stack.append((nxt, iter(graph.get(nxt, []))))
                path.append(nxt)
    return None


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _project_files(root: Path) -> List[str]:
    found: List[str] = []
    for folder, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in {".git", "node_modules", "build"}]
        found.extend((Path(folder) / name).relative_to(root).as_posix() for name in names)
    return found


def validate_project(project: Project, strict: bool = False) -> Report:
    rep = Report()
    if project.config_error:
        rep.err(project.config_error)  # el resto se comprueba con la configuración por defecto

    # -- configuración -------------------------------------------------------
    cfg_schema = _schema(project, "config.schema.json")
    if cfg_schema and not project.config_error and (project.root / "ai-project.json").exists():
        import json

        raw_cfg = json.loads((project.root / "ai-project.json").read_text(encoding="utf-8"))
        invalid = schema_mod.validate(raw_cfg, cfg_schema)
        for e in invalid:
            rep.err(f"ai-project.json: {e}")
        # Una clave mal escrita no puede impedir comprobar el resto: se usa su valor por defecto.
        wrong = {re.split("[/:]", e, maxsplit=1)[0] for e in invalid}
        for key in sorted({"task_dirs", "governed_docs", "requirement_sources"} - wrong):
            try:
                project._expand(project.cfg(key))
            except ConfigError as exc:
                rep.err(str(exc))
                wrong.add(key)
        project = Project(root=project.root, config={**project.config, **{k: v for k, v in DEFAULT_CONFIG.items() if k in wrong}})
        if not project.cfg("approval").get("approvers"):
            rep.warn("ai-project.json: approval.approvers está vacío; el job approval-gate de CI no podrá verificar aprobaciones")
        if raw_cfg.get("project_id") == "PROJECT-KEY":
            rep.warn("ai-project.json: project_id sigue siendo PROJECT-KEY (ejecuta `python3 scripts/aps.py init`)")

    # -- épicas --------------------------------------------------------------
    epics_data, epics_err = project.load_epics()
    epic_ids = set()
    if epics_err:
        rep.err(epics_err)
    else:
        ep_schema = _schema(project, "epics.schema.json")
        if ep_schema:
            for e in schema_mod.validate(epics_data, ep_schema):
                rep.err(f"{EPICS_FILE}: {e}")
        seen = set()
        epics = epics_data.get("epics") if isinstance(epics_data, dict) else None
        for ep in epics if isinstance(epics, list) else []:
            eid = ep.get("id") if isinstance(ep, dict) else None
            if not isinstance(eid, str):
                continue  # lo dice el esquema
            if eid in seen:
                rep.err(f"{EPICS_FILE}: épica duplicada {eid}")
            seen.add(eid)
        epic_ids = {e for e in seen if e}

    # -- requisitos y specs ----------------------------------------------------
    registry, dups = project.requirements()
    for d in dups:
        rep.err(f"requisito duplicado: {d}")
    for req in project.placeholder_requirements:
        rep.warn(f"{req.file}:{req.line}: {req.id} es una fila de ejemplo de la plantilla: sustitúyela o bórrala (no ocupa el ID)")

    spec_ids: Dict[str, dict] = {}
    for spec in project.specs():
        if not spec.number:
            rep.err(f"{spec.dir_rel}: el nombre debe ser NNN-slug-en-minusculas (p. ej. 001-calendario)")
        if spec.front is None:
            rep.err(f"{spec.spec_rel}: falta spec.md con front matter")
            continue
        sid = spec.front.get("id", "")
        if spec.number and sid != f"SPEC-{spec.number}":
            rep.err(f"{spec.spec_rel}: id '{sid}' no coincide con la carpeta (se esperaba SPEC-{spec.number})")
        if sid in spec_ids:
            rep.err(f"{spec.spec_rel}: id de spec duplicado {sid}")
        spec_ids[sid] = spec.front
        epic = spec.front.get("epic", "")
        if epic and epic_ids and epic not in epic_ids:
            rep.err(f"{spec.spec_rel}: la épica {epic} no existe en {EPICS_FILE}")

    # -- documentos gobernados ---------------------------------------------------
    fm_schema = _schema(project, "frontmatter.schema.json")
    for doc in project.governed_docs():
        text = project.read(doc)
        front = parse_front_matter(text or "")
        if front is None:
            continue
        rel = project.rel(doc)
        if fm_schema:
            for e in schema_mod.validate(front, fm_schema):
                rep.err(f"{rel} (front matter): {e}")
        repeated = [k for k in repeated_front_matter_keys(text) if k in (fm_schema or {}).get("properties", {})]
        if repeated:
            rep.err(f"{rel} (front matter): claves repetidas {repeated}: quien lee el fichero ve un valor y el sistema usa otro")
        if front.get("status") == "approved":
            if not front.get("approved_by") or not front.get("approved_at"):
                rep.err(f"{rel}: status approved exige approved_by y approved_at (los escribe una persona)")
        if front.get("status") == "superseded" and not front.get("superseded_by"):
            rep.warn(f"{rel}: status superseded sin superseded_by")

    # -- tareas ----------------------------------------------------------------
    tasks = project.load_tasks()
    for rel, why in sorted(project.unreadable.items()):
        rep.err(f"{rel}: {why}")
    task_schema = _schema(project, "task.schema.json")
    risk_policy = project.cfg("risk_policy")
    index = task_index(tasks)
    seen_ids: Dict[str, str] = {}
    approval = project.cfg("approval")
    repos: Optional[List[str]] = None  # se buscan solo si alguna evidencia es una ejecución de CI
    files: Optional[List[str]] = None  # se listan solo si alguna tarea aprobada tiene locked_paths
    malformed = set()

    def check_task(t: TaskFile) -> None:
        nonlocal files, repos
        if t.error:
            rep.err(f"{t.rel}: {t.error}")
            return
        d = t.data or {}
        name = t.rel
        for e in schema_mod.validate(d, task_schema) if task_schema else []:
            rep.err(f"{name}: {e}")
            malformed.add(name)
        repeated = repeated_json_keys(t.path.read_text(encoding="utf-8"))
        if repeated:
            rep.err(f"{name}: claves repetidas {repeated}: quien lee el fichero ve un valor y el sistema usa otro")
        tid = d.get("id") if isinstance(d.get("id"), str) else None
        if tid:
            if tid in seen_ids:
                rep.err(f"ID duplicado {tid} en {seen_ids[tid]} y {name}")
            seen_ids[tid] = name
            if t.path.stem != tid:
                rep.err(f"{name}: el nombre del fichero debe ser {tid}.json")
        status = d.get("status") if isinstance(d.get("status"), str) else None
        ex = d.get("execution") if isinstance(d.get("execution"), dict) else {}

        if isinstance(d.get("epic_id"), str) and epic_ids and d["epic_id"] not in epic_ids:
            rep.err(f"{name}: epic_id '{d['epic_id']}' no existe en {EPICS_FILE}")
        spec_id = d.get("spec_id")
        if isinstance(spec_id, str) and spec_id not in spec_ids:
            rep.err(f"{name}: spec_id '{spec_id}' no existe en specs/")

        reqs = [r for r in d.get("requirement_ids", []) or [] if isinstance(r, str)]
        for r in reqs:
            if r not in registry:
                rep.err(f"{name}: el requisito {r} no está definido en {', '.join(project.cfg('requirement_sources'))}")

        acs = [a for a in d.get("acceptance_criteria", []) or [] if isinstance(a, dict)]
        ac_ids = [a.get("id") for a in acs]
        if len(ac_ids) != len(set(ac_ids)):
            rep.err(f"{name}: IDs de criterios de aceptación repetidos")

        scopes = [s for s in ex.get("allowed_scope", []) or [] if isinstance(s, str)]
        broad = [s for s in scopes if s.strip() in TOO_BROAD_SCOPES]
        if broad:
            msg = f"{name}: allowed_scope demasiado amplio {broad}; usa rutas o módulos concretos"
            (rep.err if status in LOCKED_STATUSES else rep.warn)(msg)

        lint = lint_task(d)
        for e in lint.errors:
            rep.err(f"{name}: posible inyección de instrucciones en {e}")
        for w in lint.warnings:
            rep.warn(f"{name}: {w}")

        deps = [x for x in d.get("dependency_ids", []) or [] if isinstance(x, str)]
        for dep in deps:
            if dep == tid:
                rep.err(f"{name}: una tarea no puede depender de sí misma")
            elif dep not in index:
                rep.err(f"{name}: dependencia inexistente '{dep}'")

        approvals = [a for a in d.get("approvals", []) or [] if isinstance(a, dict)]
        gates = {a.get("gate") for a in approvals}
        evidence = [e for e in d.get("evidence", []) or [] if isinstance(e, dict)]

        # Las reglas de aquí abajo que usan `tell` llegaron después de la huella que guarda `aps approve`: lo que se aprobó
        # sin ella solo avisa, porque una tarea terminada ya no se puede corregir.
        closing, opening = done_approval(d) or {}, ready_approval(d)
        strict_rules = "evidence_sha256" in closing if status == "done" else not opening or "scope_sha256" in opening
        warn = rep.closed.append if status == "done" else rep.warn
        tell = rep.err if strict_rules else warn

        for who in dict.fromkeys(str(a.get("by")) for a in approvals):
            if not is_person(who, approval):
                tell(f"{name}: la aprueba «{who}», que no está en approval.approvers de ai-project.json. Si ya no aprueba, añádelo a approval.former_approvers")
        if status == "done" and "evidence_sha256" in closing and closing["evidence_sha256"] != evidence_sha256(d):
            rep.err(f"{name}: la evidencia no es la que había al cerrarla el {closing.get('at')}. Deshaz el cambio: si falta algo, crea una tarea nueva")

        # Evidencia: referencias locales existen y hashes cuadran
        for ev in evidence:
            ref = str(ev.get("ref", ""))
            if ev.get("type") == "ci_run" and not ref.startswith("https://"):
                rep.err(f"{name}: evidencia ci_run debe ser una URL https de la ejecución")
            elif ev.get("type") == "ci_run":
                repos = gitutil.github_repos(project.root) if repos is None else repos
                run = CI_RUN_RE.match(ref)
                if not repos:
                    warn(f"{name}: no se puede comprobar que {ref[:120]} sea una ejecución de este repositorio: no tiene ningún remoto en github.com")
                elif not run:
                    tell(f"{name}: la evidencia ci_run {ref[:120]} no es la URL de una ejecución de GitHub Actions (https://github.com/{repos[0]}/actions/runs/…). Si tu CI es otra, guarda su informe en evidence/ y regístralo como test_report")
                elif run[1].lower() not in repos:
                    # `aps approve` no la cierra con este error. Si después no coincide, lo normal es que el repositorio haya cambiado de nombre.
                    (warn if status == "done" else tell)(f"{name}: la evidencia ci_run es de {run[1]}, no de este repositorio ({', '.join(repos)})")
            if ref and ev.get("type") in FILE_EVIDENCE and not re.match(r"^[a-z]+://", ref):
                try:
                    local = (project.root / ref).resolve()
                    if project.root not in local.parents and local != project.root:
                        rep.err(f"{name}: evidencia fuera del repositorio: {ref}")
                    elif not local.exists():
                        rep.err(f"{name}: la evidencia {ref} no existe")
                    elif ev.get("sha256") and local.is_file() and _sha256(local) != ev["sha256"]:
                        rep.err(f"{name}: el sha256 de {ref} no coincide (evidencia alterada)")
                except (OSError, ValueError) as exc:
                    rep.err(f"{name}: no se puede leer la evidencia {ref[:80]}: {exc}")
            for ac in ev.get("ac_ids", []) or []:
                if ac not in ac_ids:
                    rep.err(f"{name}: la evidencia cita {ac}, que no existe en la tarea")

        if status in LOCKED_STATUSES:
            if "ready" not in gates:
                rep.err(f"{name}: estado {status} sin aprobación humana registrada (approvals gate=ready)")
            if d.get("type") in {"story", "task"} and not reqs:
                rep.err(f"{name}: una {d.get('type')} en {status} necesita requirement_ids")
            if isinstance(spec_id, str) and spec_id in spec_ids and spec_ids[spec_id].get("status") != "approved":
                rep.err(f"{name}: la spec {spec_id} no está aprobada")
            for r in reqs:
                req = registry.get(r)
                if req and req.status is not None and not req.is_approved:
                    rep.err(f"{name}: el requisito {r} está '{req.status}', no aprobado")

            if changed_since_approval(d):
                again = f"apruébala otra vez con `aps.py approve {tid}`"
                fix = {"ready": f" o, si es correcto, {again}", "done": ": si hace falta otro alcance, crea una tarea nueva"}
                rep.err(f"{name}: el alcance no es el que se aprobó el {ready_approval(d).get('at')}. "
                        f"Deshaz el cambio{fix.get(status, f' o, si es correcto, pásala a blocked, haz commit y {again}')}")
            elif "ready" in gates and status != "done" and not ready_approval(d).get("scope_sha256"):
                rep.warn(f"{name}: la aprobación no guarda la huella del alcance (es de la v2.2.0 o anterior): no se puede comprobar si ha cambiado")
        if status != "done":
            for pattern in locked_patterns(d):
                if files is None:
                    files = _project_files(project.root)
                if not any(match_glob(f, pattern) for f in files):
                    hint = " (no se admiten {} ni [])" if re.search(r"[{}\[\]]", pattern) else ""
                    rep.warn(f"{name}: locked_paths «{pattern}» no coincide con ningún fichero: no protege nada{hint}")

        if status == "ready":
            for dep in deps:
                if dep in index and index[dep].get("status") != "done":
                    rep.err(f"{name}: está ready pero su dependencia {dep} está en '{index[dep].get('status')}'")
        if status in ACTIVE_STATUSES:
            for dep in deps:
                if dep in index and index[dep].get("status") != "done":
                    rep.warn(f"{name}: en {status} con la dependencia {dep} sin terminar")
            if not d.get("branch"):
                rep.warn(f"{name}: en {status} sin branch registrada")
        if status == "blocked" and not d.get("notes"):
            rep.warn(f"{name}: bloqueada sin explicar el motivo en notes")

        if status == "done":
            if "done" not in gates:
                rep.err(f"{name}: done sin aprobación humana registrada (approvals gate=done)")
            covered = set()
            # Tareas de tests primero: la evidencia esperada es el rojo (FAIL por ausencia de comportamiento).
            ok_verdicts = {"PASS", "FAIL"} if d.get("type") == "test" else {"PASS"}
            for ev in evidence:
                if ev.get("type") in EVIDENCE_FOR_AC and ev.get("verdict") in ok_verdicts:
                    covered.update(ev.get("ac_ids", []) or [])
            missing = [a for a in ac_ids if a not in covered]
            if missing:
                rep.err(f"{name}: done sin evidencia PASS para {missing}")
            risk = d.get("risk", "medium")
            required = (risk_policy.get(risk) or {}).get("required_reviews", [])
            for reviewer in required:
                if reviewer == "human":
                    if not any(ev.get("type") == "manual_check" and is_person(ev.get("by"), approval) and ev.get("verdict") in REVIEW_PASS for ev in evidence):
                        tell(f"{name}: riesgo {risk} exige la comprobación de una persona. Al cerrarla, di qué has mirado: `aps.py approve {tid} --comprobado \"…\"`")
                    continue
                ok = any(ev.get("type") == "review" and ev.get("by") == reviewer and ev.get("verdict") in REVIEW_PASS for ev in evidence)
                if not ok:
                    rep.err(f"{name}: riesgo {risk} exige revisión '{reviewer}' con veredicto APPROVE/PASS en evidence")

    for t in tasks:
        try:
            check_task(t)
        except (AttributeError, KeyError, TypeError, ValueError):
            if t.rel not in malformed:
                raise
            # Un campo no es del tipo que dice el esquema: ese error ya está en la lista, y estas reglas no lo pueden interpretar.

    deps_of = {tid: index[tid].get("dependency_ids") for tid in index}
    graph = {tid: [x for x in deps if isinstance(x, str)] if isinstance(deps, list) else [] for tid, deps in deps_of.items()}
    cycle = find_cycle(graph)
    if cycle:
        rep.err("ciclo de dependencias: " + " → ".join(cycle))

    if strict:
        rep.errors.extend(f"[estricto] {w}" for w in rep.warnings)
        rep.warnings = []
    rep.warnings += rep.closed
    return rep
