"""Reglas semánticas del backlog, la documentación gobernada y la configuración."""
from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from . import gitutil, schema as schema_mod
from .board import connector_path
from .project import (
    ACTIVE_STATUSES,
    ConfigError,
    DEFAULT_CONFIG,
    EPICS_FILE,
    LOCKED_STATUSES,
    Project,
    Requirement,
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


def validate_config(project: Project, rep: Report) -> Project:
    """Devuelve el proyecto con el que seguir: con los valores por defecto donde la configuración está mal."""
    cfg_schema = _schema(project, "config.schema.json")
    if cfg_schema and not project.config_error and (project.root / "ai-project.json").exists():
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
        for problem in board_errors(project):
            rep.err(problem)
        if not project.cfg("approval").get("approvers"):
            rep.warn("ai-project.json: approval.approvers está vacío; el job approval-gate de CI no podrá verificar aprobaciones")
        if raw_cfg.get("project_id") == "PROJECT-KEY":
            rep.warn("ai-project.json: project_id sigue siendo PROJECT-KEY (ejecuta `python3 scripts/aps.py init`)")
    return project


def board_errors(project: Project) -> List[str]:
    """El tablero externo es opcional, pero a medias no funciona."""
    board = project.cfg("board")
    if not board["connector"]:
        return []
    out = []
    if not connector_path(project.root, board["connector"]).is_file():
        out.append(f"ai-project.json: board.connector: no existe scripts/connectors/{board['connector']}.py")
    if not board["url"].startswith("https://"):
        out.append("ai-project.json: board.url: pon la dirección del tablero, que empieza por https://")
    return out


def validate_epics(project: Project, rep: Report) -> Set[str]:
    epics_data, epics_err = project.load_epics()
    if epics_err:
        rep.err(epics_err)
        return set()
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
    return {e for e in seen if e}


def validate_specs(project: Project, rep: Report, epic_ids: Set[str]) -> Tuple[Dict[str, Requirement], Dict[str, dict]]:
    """Requisitos y specs. Devuelve los que hay, por ID."""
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
    return registry, spec_ids


def validate_docs(project: Project, rep: Report) -> None:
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


@dataclass
class _Known:
    """Lo que hace falta saber del resto del proyecto para comprobar una tarea."""
    project: Project
    rep: Report
    epic_ids: Set[str]
    registry: Dict[str, Requirement]
    spec_ids: Dict[str, dict]
    index: Dict[str, dict]
    seen_ids: Dict[str, str] = field(default_factory=dict)

    @cached_property
    def approval(self) -> dict:
        return self.project.cfg("approval")

    @cached_property
    def task_schema(self) -> Optional[dict]:
        return _schema(self.project, "task.schema.json")

    @cached_property
    def repos(self) -> List[str]:  # solo si alguna evidencia es una ejecución de CI
        return gitutil.github_repos(self.project.root)

    @cached_property
    def files(self) -> List[str]:  # solo si alguna tarea sin terminar tiene locked_paths
        return _project_files(self.project.root)


class _TaskCheck:
    """Las reglas de una tarea. El orden importa: cada paso usa lo que han leído los anteriores."""

    def __init__(self, task: TaskFile, known: _Known) -> None:
        self.file, self.name, self.known = task, task.rel, known
        self.d: dict = task.data or {}
        self.malformed = False  # no cumple el esquema

    def err(self, msg: str) -> None:
        self.known.rep.err(f"{self.name}: {msg}")

    def warn(self, msg: str) -> None:
        self.known.rep.warn(f"{self.name}: {msg}")

    def warn_closed(self, msg: str) -> None:
        self.known.rep.closed.append(f"{self.name}: {msg}")

    def run(self) -> None:
        if self.file.error:
            self.err(self.file.error)
            return
        try:
            for step in (self._identity, self._references, self._content, self._approvals, self._evidence,
                         self._approved_scope, self._locked_paths, self._progress, self._closing):
                step()
        except (AttributeError, KeyError, TypeError, ValueError):
            if not self.malformed:
                raise
            # Un campo no es del tipo que dice el esquema: ese error ya está en la lista, y estas reglas no lo pueden interpretar.

    def _identity(self) -> None:
        """Esquema, claves repetidas e ID."""
        schema = self.known.task_schema
        for e in schema_mod.validate(self.d, schema) if schema else []:
            self.err(e)
            self.malformed = True
        repeated = repeated_json_keys(self.file.path.read_text(encoding="utf-8"))
        if repeated:
            self.err(f"claves repetidas {repeated}: quien lee el fichero ve un valor y el sistema usa otro")
        self.tid = self.d.get("id") if isinstance(self.d.get("id"), str) else None
        if self.tid:
            if self.tid in self.known.seen_ids:
                self.known.rep.err(f"ID duplicado {self.tid} en {self.known.seen_ids[self.tid]} y {self.name}")
            self.known.seen_ids[self.tid] = self.name
            if self.file.path.stem != self.tid:
                self.err(f"el nombre del fichero debe ser {self.tid}.json")
        self.status = self.d.get("status") if isinstance(self.d.get("status"), str) else None

    def _references(self) -> None:
        """La épica, la spec y los requisitos existen."""
        if isinstance(self.d.get("epic_id"), str) and self.known.epic_ids and self.d["epic_id"] not in self.known.epic_ids:
            self.err(f"epic_id '{self.d['epic_id']}' no existe en {EPICS_FILE}")
        self.spec_id = self.d.get("spec_id")
        if isinstance(self.spec_id, str) and self.spec_id not in self.known.spec_ids:
            self.err(f"spec_id '{self.spec_id}' no existe en specs/")

        self.reqs = [r for r in self.d.get("requirement_ids", []) or [] if isinstance(r, str)]
        for r in self.reqs:
            if r not in self.known.registry:
                self.err(f"el requisito {r} no está definido en {', '.join(self.known.project.cfg('requirement_sources'))}")

    def _content(self) -> None:
        """Criterios, alcance, órdenes infiltradas y dependencias."""
        ex = self.d.get("execution") if isinstance(self.d.get("execution"), dict) else {}
        acs = [a for a in self.d.get("acceptance_criteria", []) or [] if isinstance(a, dict)]
        self.ac_ids = [a.get("id") for a in acs]
        if len(self.ac_ids) != len(set(self.ac_ids)):
            self.err("IDs de criterios de aceptación repetidos")

        scopes = [s for s in ex.get("allowed_scope", []) or [] if isinstance(s, str)]
        broad = [s for s in scopes if s.strip() in TOO_BROAD_SCOPES]
        if broad:
            msg = f"allowed_scope demasiado amplio {broad}; usa rutas o módulos concretos"
            (self.err if self.status in LOCKED_STATUSES else self.warn)(msg)

        lint = lint_task(self.d)
        for e in lint.errors:
            self.err(f"posible inyección de instrucciones en {e}")
        for w in lint.warnings:
            self.warn(f"{w}")

        self.deps = [x for x in self.d.get("dependency_ids", []) or [] if isinstance(x, str)]
        for dep in self.deps:
            if dep == self.tid:
                self.err("una tarea no puede depender de sí misma")
            elif dep not in self.known.index:
                self.err(f"dependencia inexistente '{dep}'")

    def _approvals(self) -> None:
        """Quién la aprueba, y si la evidencia sigue siendo la del cierre."""
        self.approvals = [a for a in self.d.get("approvals", []) or [] if isinstance(a, dict)]
        self.gates = {a.get("gate") for a in self.approvals}
        self.evidence = [e for e in self.d.get("evidence", []) or [] if isinstance(e, dict)]

        # Las reglas de aquí abajo que usan `tell` llegaron después de la huella que guarda `aps approve`: lo que se aprobó
        # sin ella solo avisa, porque una tarea terminada ya no se puede corregir.
        closing, opening = done_approval(self.d) or {}, ready_approval(self.d)
        strict_rules = "evidence_sha256" in closing if self.status == "done" else not opening or "scope_sha256" in opening
        self.soft = self.warn_closed if self.status == "done" else self.warn
        self.tell = self.err if strict_rules else self.soft

        for who in dict.fromkeys(str(a.get("by")) for a in self.approvals):
            if not is_person(who, self.known.approval):
                self.tell(f"la aprueba «{who}», que no está en approval.approvers de ai-project.json. Si ya no aprueba, añádelo a approval.former_approvers")
        if self.status == "done" and "evidence_sha256" in closing and closing["evidence_sha256"] != evidence_sha256(self.d):
            self.err(f"la evidencia no es la que había al cerrarla el {closing.get('at')}. Deshaz el cambio: si falta algo, crea una tarea nueva")

    def _evidence(self) -> None:
        """Las referencias locales existen y los hashes cuadran."""
        for ev in self.evidence:
            ref = str(ev.get("ref", ""))
            if ev.get("type") == "ci_run" and not ref.startswith("https://"):
                self.err("evidencia ci_run debe ser una URL https de la ejecución")
            elif ev.get("type") == "ci_run":
                self._check_ci_run(ref)
            if ref and ev.get("type") in FILE_EVIDENCE and not re.match(r"^[a-z]+://", ref):
                self._check_file(ref, ev.get("sha256"))
            for ac in ev.get("ac_ids", []) or []:
                if ac not in self.ac_ids:
                    self.err(f"la evidencia cita {ac}, que no existe en la tarea")

    def _check_ci_run(self, ref: str) -> None:
        """Es una ejecución de GitHub Actions de este repositorio."""
        run = CI_RUN_RE.match(ref)
        if not self.known.repos:
            self.soft(f"no se puede comprobar que {ref[:120]} sea una ejecución de este repositorio: no tiene ningún remoto en github.com")
        elif not run:
            self.tell(f"la evidencia ci_run {ref[:120]} no es la URL de una ejecución de GitHub Actions (https://github.com/{self.known.repos[0]}/actions/runs/…). Si tu CI es otra, guarda su informe en evidence/ y regístralo como test_report")
        elif run[1].lower() not in self.known.repos:
            # `aps approve` no la cierra con este error. Si después no coincide, lo normal es que el repositorio haya cambiado de nombre.
            (self.soft if self.status == "done" else self.tell)(f"la evidencia ci_run es de {run[1]}, no de este repositorio ({', '.join(self.known.repos)})")

    def _check_file(self, ref: str, sha256: Optional[str]) -> None:
        """El fichero está en el repositorio y no ha cambiado."""
        try:
            local = (self.known.project.root / ref).resolve()
            if self.known.project.root not in local.parents and local != self.known.project.root:
                self.err(f"evidencia fuera del repositorio: {ref}")
            elif not local.exists():
                self.err(f"la evidencia {ref} no existe")
            elif sha256 and local.is_file() and _sha256(local) != sha256:
                self.err(f"el sha256 de {ref} no coincide (evidencia alterada)")
        except (OSError, ValueError) as exc:
            self.err(f"no se puede leer la evidencia {ref[:80]}: {exc}")

    def _approved_scope(self) -> None:
        """Desde ready, el alcance es el que se aprobó."""
        if self.status not in LOCKED_STATUSES:
            return
        if "ready" not in self.gates:
            self.err(f"estado {self.status} sin aprobación humana registrada (approvals gate=ready)")
        if self.d.get("type") in {"story", "task"} and not self.reqs:
            self.err(f"una {self.d.get('type')} en {self.status} necesita requirement_ids")
        if isinstance(self.spec_id, str) and self.spec_id in self.known.spec_ids and self.known.spec_ids[self.spec_id].get("status") != "approved":
            self.err(f"la spec {self.spec_id} no está aprobada")
        for r in self.reqs:
            req = self.known.registry.get(r)
            if req and req.status is not None and not req.is_approved:
                self.err(f"el requisito {r} está '{req.status}', no aprobado")

        if changed_since_approval(self.d):
            again = f"apruébala otra vez con `aps.py approve {self.tid}`"
            fix = {"ready": f" o, si es correcto, {again}", "done": ": si hace falta otro alcance, crea una tarea nueva"}
            self.err(f"el alcance no es el que se aprobó el {ready_approval(self.d).get('at')}. "
                     f"Deshaz el cambio{fix.get(self.status, f' o, si es correcto, pásala a blocked, haz commit y {again}')}")
        elif "ready" in self.gates and self.status != "done" and not ready_approval(self.d).get("scope_sha256"):
            self.warn("la aprobación no guarda la huella del alcance (es de la v2.2.0 o anterior): no se puede comprobar si ha cambiado")

    def _locked_paths(self) -> None:
        """Cada patrón protege algún fichero."""
        if self.status == "done":
            return
        for pattern in locked_patterns(self.d):
            if not any(match_glob(f, pattern) for f in self.known.files):
                hint = " (no se admiten {} ni [])" if re.search(r"[{}\[\]]", pattern) else ""
                self.warn(f"locked_paths «{pattern}» no coincide con ningún fichero: no protege nada{hint}")

    def _progress(self) -> None:
        """Dependencias, rama y motivo del bloqueo."""
        if self.status == "ready":
            for dep in self.deps:
                if dep in self.known.index and self.known.index[dep].get("status") != "done":
                    self.err(f"está ready pero su dependencia {dep} está en '{self.known.index[dep].get('status')}'")
        if self.status in ACTIVE_STATUSES:
            for dep in self.deps:
                if dep in self.known.index and self.known.index[dep].get("status") != "done":
                    self.warn(f"en {self.status} con la dependencia {dep} sin terminar")
            if not self.d.get("branch"):
                self.warn(f"en {self.status} sin branch registrada")
        if self.status == "blocked" and not self.d.get("notes"):
            self.warn("bloqueada sin explicar el motivo en notes")

    def _closing(self) -> None:
        """Una tarea terminada tiene su aprobación, su evidencia y sus revisiones."""
        if self.status != "done":
            return
        if "done" not in self.gates:
            self.err("done sin aprobación humana registrada (approvals gate=done)")
        covered = set()
        # Tareas de tests primero: la evidencia esperada es el rojo (FAIL por ausencia de comportamiento).
        ok_verdicts = {"PASS", "FAIL"} if self.d.get("type") == "test" else {"PASS"}
        for ev in self.evidence:
            if ev.get("type") in EVIDENCE_FOR_AC and ev.get("verdict") in ok_verdicts:
                covered.update(ev.get("ac_ids", []) or [])
        missing = [a for a in self.ac_ids if a not in covered]
        if missing:
            self.err(f"done sin evidencia PASS para {missing}")
        risk = self.d.get("risk", "medium")
        required = (self.known.project.cfg("risk_policy").get(risk) or {}).get("required_reviews", [])
        for reviewer in required:
            if reviewer == "human":
                if not any(ev.get("type") == "manual_check" and is_person(ev.get("by"), self.known.approval) and ev.get("verdict") in REVIEW_PASS for ev in self.evidence):
                    self.tell(f"riesgo {risk} exige la comprobación de una persona. Al cerrarla, di qué has mirado: `aps.py approve {self.tid} --comprobado \"…\"`")
                continue
            ok = any(ev.get("type") == "review" and ev.get("by") == reviewer and ev.get("verdict") in REVIEW_PASS for ev in self.evidence)
            if not ok:
                self.err(f"riesgo {risk} exige revisión '{reviewer}' con veredicto APPROVE/PASS en evidence")


def validate_project(project: Project, strict: bool = False) -> Report:
    rep = Report()
    if project.config_error:
        rep.err(project.config_error)  # el resto se comprueba con la configuración por defecto
    project = validate_config(project, rep)
    epic_ids = validate_epics(project, rep)
    registry, spec_ids = validate_specs(project, rep, epic_ids)
    validate_docs(project, rep)

    tasks = project.load_tasks()
    for rel, why in sorted(project.unreadable.items()):
        rep.err(f"{rel}: {why}")
    index = task_index(tasks)
    known = _Known(project, rep, epic_ids, registry, spec_ids, index)
    for task in tasks:
        _TaskCheck(task, known).run()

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
