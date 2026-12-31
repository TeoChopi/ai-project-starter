"""Carga del proyecto: configuración, tareas, épicas, documentos, requisitos y specs."""
from __future__ import annotations

import json
import os
import re
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache, partial
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Set, Tuple

CONFIG_FILE = "ai-project.json"
EPICS_FILE = "docs/06-delivery/epics.json"

# Núcleo siempre protegido: la configuración puede ampliar la lista, nunca reducirla.
# Evita que un agente se desproteja editando ai-project.json por una vía no vigilada.
CORE_PROTECTED = [
    "AGENTS.md", "CLAUDE.md", "CLAUDE.local.md", CONFIG_FILE,
    "**/.claude/**",  # a cualquier profundidad: Claude Code también carga las de las subcarpetas
    ".github/**", ".git/**", "schemas/**", "scripts/**",
    ".mcp.json",               # servidores MCP del proyecto: un agente no se añade herramientas
    ".gitleaks.toml", ".gitleaksignore",  # un agente no se pone excepciones de secretos
    ".pre-commit-config.yaml",
    ".gitattributes", ".gitmodules",  # pueden hacer que git esconda cambios o entregue otro contenido
]

STATUSES = ["backlog", "needs_definition", "ready", "in_progress", "automated_validation", "human_review", "done", "blocked"]
HUMAN_ONLY_STATUSES = {"ready", "done"}
LOCKED_STATUSES = {"ready", "in_progress", "automated_validation", "human_review", "done"}
ACTIVE_STATUSES = {"in_progress", "automated_validation", "human_review"}
AGENT_WRITABLE_FIELDS_WHEN_LOCKED = {"status", "evidence", "branch", "pr", "notes", "owner"}
REQ_ID_RE = re.compile(r"^(FR|NFR|BR)-[0-9]{3,}$")
PLACEHOLDER_RE = re.compile(r"\[\.\.\.\]|\[pendiente\]|\.\.\.$")

DEFAULT_CONFIG = {
    "template_version": "2.5.0",
    "project_id": "PROJECT-KEY",
    "approval": {"mode": "solo", "approvers": [], "label": "human-approved", "min_approvals": 1},
    "protected_paths": ["AGENTS.md", "CLAUDE.md", "ai-project.json", ".claude/**", ".github/**", "schemas/**", "scripts/**"],
    "secret_globs": [
        ".env", ".env.*", "*.pem", "*.key", "*.p8", "*.p12", "*.pfx", "*.jks", "*.keystore", "*.mobileprovision",
        "local.properties", "keystore.properties", "secrets.properties", "service-account*.json", "*credentials*.json",
        "*.tfstate", "*.tfstate.*", "id_rsa*", "id_ed25519*", ".netrc", ".npmrc", ".pypirc",
    ],
    "test_globs": ["**/test/**", "**/tests/**", "**/*.test.*", "**/*.spec.*", "**/test_*.py"],
    "skip_markers": ["@Ignore", "@Disabled", ".skip(", "xit(", "@pytest.mark.skip"],
    "task_dirs": ["docs/06-delivery/tasks", "specs/*/tasks"],
    "requirement_sources": ["docs/02-product/*.md", "specs/*/spec.md"],
    "governed_docs": ["docs/**/*.md", "specs/**/*.md"],
    "dependency_files": [
        "**/*.versions.toml", "**/*.gradle", "**/*.gradle.kts", "**/buildSrc/**", "**/pom.xml", "**/package.json", "**/pnpm-workspace.yaml", "**/requirements*.txt", "**/requirements*.in", "**/requirements/*.txt",
        "**/pyproject.toml", "**/setup.py", "**/Pipfile", "**/Package.swift", "**/Package.resolved", "**/Podfile", "**/Cargo.toml", "**/go.mod", "**/Gemfile", "**/composer.json", "**/pubspec.yaml",
    ],
    "design_files": ["**/*.pen"],
    "verify": {"commands": [], "timeout_seconds": 900},
    "board": {
        "connector": "", "url": "",
        "columns": {
            "backlog": "Backlog", "needs_definition": "Por definir", "ready": "Lista para empezar", "in_progress": "En curso",
            "automated_validation": "Validación automática", "human_review": "Revisión humana", "done": "Hecho", "blocked": "Bloqueado",
        },
    },
    "risk_policy": {
        "low": {"required_reviews": ["code-reviewer"]},
        "medium": {"required_reviews": ["code-reviewer", "qa"]},
        "high": {"required_reviews": ["code-reviewer", "qa", "security-reviewer"]},
        "critical": {"required_reviews": ["code-reviewer", "qa", "security-reviewer", "human"]},
    },
}


# ---------------------------------------------------------------------------
# Globs con semántica tipo gitignore
# ---------------------------------------------------------------------------
@lru_cache(maxsize=1024)
def _glob_regex(pattern: str) -> "re.Pattern[str]":
    pat = pattern.strip()
    anchored = "/" in pat.rstrip("/")
    if pat.startswith("./"):
        pat = pat[2:]
    pat = pat.strip("/")  # «e2e/» es la carpeta e2e, como en .gitignore
    out = []
    i = 0
    while i < len(pat):
        if pat.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif pat.startswith("/**", i) and i + 3 == len(pat):
            out.append("(?:/.*)?")
            i += 3
        elif pat.startswith("**", i):
            out.append(".*")
            i += 2
        elif pat[i] == "*":
            out.append("[^/]*")
            i += 1
        elif pat[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(pat[i]))
            i += 1
    body = "".join(out)
    if anchored:
        regex = f"^{body}(?:/.*)?$"
    else:
        regex = f"^(?:.*/)?{body}(?:/.*)?$"
    return re.compile(regex, re.S)  # con re.S, un salto de línea en el nombre no saca la ruta del patrón


def _literal_folder(pattern: str) -> str:
    """Lo que va antes del primer comodín: docs/**/*.md → docs. Vacío si empieza por uno."""
    pat = pattern.strip()
    pat = (pat[2:] if pat.startswith("./") else pat).strip("/")
    return re.split(r"/?[^/]*[*?]", pat, maxsplit=1)[0]


@lru_cache(maxsize=8192)
def fold(path: str) -> str:
    """El nombre tal como lo comparan macOS y Windows: AGENTS.md y agents.md son el mismo fichero."""
    return unicodedata.normalize("NFD", unicodedata.normalize("NFD", path).casefold())


def match_glob(rel_path: str, pattern: str, ignore_case: bool = False) -> bool:
    # «ó» se puede guardar como una letra o como «o» más tilde: es el mismo nombre.
    same = fold if ignore_case else partial(unicodedata.normalize, "NFC")
    rel_path, pattern = same(rel_path), same(pattern)
    # «\» separa carpetas en Windows, pero en Linux y macOS es un carácter más del nombre: vale cualquiera de las dos lecturas.
    regex = _glob_regex(pattern)
    for rel in {rel_path, rel_path.replace("\\", "/")}:
        while rel.startswith("./"):
            rel = rel[2:]
        if regex.match(rel):
            return True
    return False


def match_any(rel_path: str, patterns: Iterable[str], ignore_case: bool = False) -> bool:
    return any(match_glob(rel_path, p, ignore_case) for p in patterns)


def glob_filter(patterns: Iterable[str]) -> Callable[[str], bool]:
    """¿Coincide con alguno, sin distinguir mayúsculas? Para descartar deprisa en listas largas: puede dar de más."""
    union = re.compile("|".join(_glob_regex(fold(p)).pattern for p in patterns) or r"(?!)", re.S)
    return lambda rel: "\\" in rel or bool(union.match(fold(rel)))


def is_secret_path(rel_path: str, secret_globs: Iterable[str]) -> bool:
    name = fold(rel_path).replace("\\", "/").rsplit("/", 1)[-1]
    if name.endswith((".example", ".sample", ".template")) or ".example." in name:
        return False
    return match_any(rel_path, secret_globs, ignore_case=True)


def _exists(path) -> bool:
    return os.path.lexists(path)


def _same_file(a, b) -> bool:
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


# ---------------------------------------------------------------------------
# Front matter (subconjunto YAML clave: valor)
# ---------------------------------------------------------------------------
FRONT_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*(?:\n|\Z)", re.S)


def parse_front_matter(text: str) -> Optional[Dict[str, str]]:
    m = FRONT_RE.match(text)
    if not m:
        return None
    data: Dict[str, str] = {}
    for raw in m.group(1).splitlines():
        line = raw.rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        value = value.strip()
        if " #" in value and not (value.startswith('"') or value.startswith("'")):
            value = value.split(" #", 1)[0].rstrip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        data[key.strip()] = value
    return data


# ---------------------------------------------------------------------------
# Modelo
# ---------------------------------------------------------------------------
@dataclass
class Requirement:
    id: str
    file: str
    line: int
    text: str
    status: Optional[str]
    header: Tuple[str, ...] = ()  # nombres de las columnas: sin ellos, el texto de la fila no dice qué es cada celda

    @property
    def is_placeholder(self) -> bool:
        return bool(PLACEHOLDER_RE.search(self.text))

    @property
    def is_approved(self) -> bool:
        return (self.status or "").strip().lower() in {"aprobado", "aprobada", "approved", "confirmado"}


class ConfigError(ValueError):
    """La configuración no permite saber qué hay en el proyecto."""


def is_relative_pattern(pattern: str) -> bool:
    """Se comprueba aquí porque depende de la versión de Python: con un carácter imposible, unas fallan y otras no encuentran nada."""
    try:
        os.fsencode(pattern)
    except UnicodeEncodeError:
        return False
    return bool(pattern) and "\0" not in pattern and not Path(pattern).is_absolute()


def read_document(path: Path) -> Tuple[Optional[str], str]:
    """(texto, "") o (None, motivo). Un documento que no se puede leer se informa: no puede tumbar la validación."""
    try:
        return path.read_text(encoding="utf-8"), ""
    except UnicodeDecodeError:
        return None, "no está guardado en UTF-8: ábrelo en tu editor y guárdalo con esa codificación"
    except OSError as exc:
        return None, f"no se puede leer: {exc.strerror}"


def read_requirements(text: str, rel: str = "") -> List[Requirement]:
    """Requisitos de un texto: filas de tabla Markdown cuya 1.ª celda es FR/NFR/BR-###, en orden y con repetidos."""
    found: List[Requirement] = []
    header: Optional[List[str]] = None
    in_code = False
    for number, line in enumerate(text.splitlines(), start=1):
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        if not line.lstrip().startswith("|"):
            header = None
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue
        if header is None:
            header = [c.lower() for c in cells]
            continue
        if not cells or not REQ_ID_RE.match(cells[0]):
            continue
        status = None
        for name in ("estado", "status"):
            if name in header:
                pos = header.index(name)
                status = cells[pos] if pos < len(cells) else None
        found.append(Requirement(cells[0], rel, number, " | ".join(cells[1:]), status, tuple(header)))
    return found


@dataclass
class TaskFile:
    path: Path
    rel: str
    data: Optional[dict]
    error: Optional[str] = None


@dataclass
class Spec:
    dir_rel: str
    spec_rel: str
    number: str
    front: Optional[Dict[str, str]]


@dataclass
class Project:
    root: Path
    config: dict = field(default_factory=dict)
    config_error: Optional[str] = None
    unreadable: Dict[str, str] = field(default_factory=dict)  # documentos que no se pudieron leer, con el motivo
    placeholder_requirements: List["Requirement"] = field(default_factory=list)
    _listings: Dict[Path, Set[str]] = field(default_factory=dict, repr=False)

    # -- carga -------------------------------------------------------------
    @classmethod
    def load(cls, root: Path) -> "Project":
        root = Path(root).resolve()
        proj = cls(root=root)
        cfg_path = root / CONFIG_FILE
        if cfg_path.exists():
            try:
                proj.config = json.loads(cfg_path.read_text(encoding="utf-8"))
                if not isinstance(proj.config, dict):
                    raise ValueError("el contenido debe ser un objeto JSON")
            except Exception as exc:
                proj.config_error = f"{CONFIG_FILE}: JSON inválido: {exc}"
                proj.config = dict(DEFAULT_CONFIG)
        else:
            proj.config = dict(DEFAULT_CONFIG)
        for key, value in DEFAULT_CONFIG.items():
            proj.config.setdefault(key, value)
        return proj

    @staticmethod
    def find_root(start: Path) -> Path:
        cur = Path(start).resolve()
        for candidate in [cur, *cur.parents]:
            if (candidate / CONFIG_FILE).exists():
                return candidate
        return cur

    def rel(self, path: Path) -> str:
        try:
            return Path(path).resolve().relative_to(self.root).as_posix()
        except ValueError:
            return Path(path).as_posix()

    def _name_on_disk(self, folder: Path, name: str) -> str:
        """El nombre real de una entrada que existe. Si el disco no distingue mayúsculas, puede no salir así en el listado."""
        if folder not in self._listings:  # un comando puede citar cientos de rutas de la misma carpeta
            try:
                self._listings[folder] = set(os.listdir(folder))
            except OSError:
                self._listings[folder] = set()
        names = self._listings[folder]
        return name if name in names else next((n for n in names if fold(n) == fold(name)), name)

    def on_disk(self, rel_path: str) -> str:
        """La misma ruta con el nombre que tiene en el disco.

        En macOS y Windows, agents.md abre AGENTS.md. Sin esto, las reglas mirarían un nombre y el agente escribiría en otro fichero.
        """
        parts = rel_path.split("/")
        if ".." in parts:
            return rel_path
        cur = self.root
        for i, part in enumerate(parts):
            if not _exists(cur / part):
                break  # lo que cuelga de algo que no existe tampoco existe
            parts[i] = self._name_on_disk(cur, part)
            cur = cur / parts[i]
        return "/".join(parts)

    def locate(self, path: Path) -> Optional[str]:
        """Ruta relativa al proyecto, con su nombre en el disco. None si está fuera."""
        p = Path(path).resolve()
        # La misma carpeta puede escribirse con otras mayúsculas o, en un Mac, por /System/Volumes/Data.
        root = self.root if self.root in (p, *p.parents) else next((parent for parent in (p, *p.parents) if _same_file(parent, self.root)), None)
        return self.on_disk(p.relative_to(root).as_posix()) if root else None

    def cfg(self, key: str):
        return self.config.get(key, DEFAULT_CONFIG.get(key))

    # -- rutas ---------------------------------------------------------------
    def _expand(self, patterns: Iterable[str], suffix: str = "") -> List[Path]:
        found: Dict[str, Path] = {}
        for pattern in patterns:
            if not is_relative_pattern(pattern):
                # No se sigue sin esa carpeta: el hook creería que no hay tareas ni tests bloqueados.
                raise ConfigError(f"{CONFIG_FILE}: «{pattern}» no sirve como ruta: tiene que ser relativa a la raíz del proyecto")
            matches = sorted(self.root.glob(pattern + suffix))
            for p in matches:
                # Donde está, sin seguir enlaces: `rel` da una ruta absoluta si el enlace está roto, y con ella contarían
                # también las carpetas de fuera del proyecto.
                inside = p.relative_to(self.root).parts
                if any(part.startswith("_") or part in {".git", "node_modules", "build"} for part in inside):
                    continue  # specs/_template y similares
                found[self.rel(p)] = p
        return [found[k] for k in sorted(found)]

    def task_paths(self) -> List[Path]:
        paths = self._expand(self.cfg("task_dirs"), "/*.json")
        return [p for p in paths if "template" not in p.name.lower()]

    # Con ignore_case=False responden si el sistema lo encuentra con ese nombre exacto, como en Linux.
    def is_task_path(self, rel_path: str, ignore_case: bool = True) -> bool:
        rel_path = fold(rel_path) if ignore_case else rel_path
        if not rel_path.endswith(".json") or "template" in rel_path.rsplit("/", 1)[-1].lower():
            return False
        parent = rel_path.rsplit("/", 1)[0] if "/" in rel_path else ""
        if any(part.startswith("_") for part in rel_path.split("/")):
            return False
        return any(match_glob(parent, d, ignore_case) and parent.count("/") == d.count("/") for d in self.cfg("task_dirs"))

    def is_governed_doc(self, rel_path: str, ignore_case: bool = True) -> bool:
        return (fold(rel_path) if ignore_case else rel_path).endswith(".md") and match_any(rel_path, self.cfg("governed_docs"), ignore_case)

    def is_requirement_source(self, rel_path: str, ignore_case: bool = True) -> bool:
        return match_any(rel_path, self.cfg("requirement_sources"), ignore_case) and not any(part.startswith("_") for part in rel_path.split("/"))

    def is_governed(self, rel_path: str) -> bool:
        """Tareas, épicas, documentos y requisitos: un agente solo los cambia con las herramientas de edición."""
        return (self.is_task_path(rel_path) or fold(rel_path) == fold(EPICS_FILE) or self.is_governed_doc(rel_path)
                or self.is_requirement_source(rel_path))

    def is_lost_by_case(self, rel_path: str) -> bool:
        """Es una tarea, un documento o un requisito, pero en Linux el sistema no lo encuentra por las mayúsculas de su nombre."""
        if fold(rel_path) == fold(EPICS_FILE):
            return rel_path != EPICS_FILE
        return any(rule(rel_path) and not rule(rel_path, ignore_case=False) for rule in (self.is_task_path, self.is_governed_doc, self.is_requirement_source))

    def is_read_by_system(self, rel_path: str) -> bool:
        """La ruta, o algo que cuelga de ella, está donde el sistema lee tareas, documentos y requisitos o es una ruta protegida."""
        content = [EPICS_FILE, "specs/**", *self.cfg("governed_docs"), *self.cfg("task_dirs"), *self.cfg("requirement_sources")]
        folders = {_literal_folder(p) for p in [*CORE_PROTECTED, *(self.cfg("protected_paths") or [])]} - {""}
        folders |= {_literal_folder(p) for p in content}  # aquí "" cuenta: puede haber documentos en cualquier carpeta
        rel_path, folders = fold(rel_path), {fold(f) for f in folders}
        return any(not f or f"{rel_path}/".startswith(f"{f}/") or f"{f}/".startswith(f"{rel_path}/") for f in folders)

    def is_dependency_file(self, rel_path: str) -> bool:
        """Declara librerías: en Gradle, Swift o Python se añaden editando este fichero, sin ningún comando de instalación."""
        return match_any(rel_path, self.dependency_globs(), ignore_case=True) and not match_glob(rel_path, "docs/00-context/material/**")

    def dependency_globs(self) -> List[str]:
        globs = self.cfg("dependency_files")
        return DEFAULT_CONFIG["dependency_files"] if globs is None else globs

    def is_test_path(self, rel_path: str) -> bool:
        # Distingue mayúsculas: si no, «*Test.kt» coincidiría con Latest.kt.
        return match_any(rel_path, self.cfg("test_globs"))

    def is_protected(self, rel_path: str) -> bool:
        return match_any(rel_path, self.protected_globs(), ignore_case=True)

    def protected_globs(self) -> List[str]:
        return [*CORE_PROTECTED, *(self.cfg("protected_paths") or [])]

    def governed_globs(self) -> List[str]:
        return [EPICS_FILE, *self.cfg("task_dirs"), *self.cfg("governed_docs"), *self.cfg("requirement_sources")]

    def is_secret(self, rel_path: str) -> bool:
        return is_secret_path(rel_path, self.cfg("secret_globs"))

    # -- datos -----------------------------------------------------------------
    def load_tasks(self) -> List[TaskFile]:
        out = []
        for p in self.task_paths():
            rel = self.rel(p)
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                if not isinstance(data, dict):
                    out.append(TaskFile(p, rel, None, "el contenido debe ser un objeto JSON"))
                    continue
                out.append(TaskFile(p, rel, data))
            except Exception as exc:
                out.append(TaskFile(p, rel, None, f"JSON inválido: {exc}"))
        return out

    def load_epics(self) -> Tuple[Optional[dict], Optional[str]]:
        p = self.root / EPICS_FILE
        if not p.exists():
            return None, f"no existe {EPICS_FILE}"
        try:
            return json.loads(p.read_text(encoding="utf-8")), None
        except Exception as exc:
            return None, f"{EPICS_FILE}: JSON inválido: {exc}"

    def read(self, path: Path) -> Optional[str]:
        """Texto de un documento. Si no se puede leer, None, y queda anotado en `unreadable`."""
        text, why = read_document(path)
        if text is None:
            self.unreadable[self.rel(path)] = why
        return text

    def governed_docs(self) -> List[Path]:
        return self._expand(self.cfg("governed_docs"))

    def specs(self) -> List[Spec]:
        out = []
        specs_dir = self.root / "specs"
        if not specs_dir.is_dir():
            return out
        for d in sorted(specs_dir.iterdir()):
            if not d.is_dir() or d.name.startswith((".", "_")):
                continue
            m = re.match(r"^([0-9]{3,})-[a-z0-9][a-z0-9-]*$", d.name)
            spec_file = d / "spec.md"
            front = parse_front_matter(self.read(spec_file) or "") if spec_file.exists() else None
            out.append(Spec(self.rel(d), self.rel(spec_file), m.group(1) if m else "", front))
        return out

    def requirements(self) -> Tuple[Dict[str, Requirement], List[str]]:
        """Registro de requisitos: filas de tabla Markdown cuya 1.ª celda es FR/NFR/BR-###."""
        registry: Dict[str, Requirement] = {}
        duplicates: List[str] = []
        self.placeholder_requirements = []
        for p in self._expand(self.cfg("requirement_sources")):
            for req in read_requirements(self.read(p) or "", self.rel(p)):
                if req.is_placeholder:
                    # Filas de ejemplo de la plantilla: avisan, pero no ocupan el ID.
                    self.placeholder_requirements.append(req)
                elif req.id in registry:
                    first = registry[req.id]
                    duplicates.append(f"{req.id} definido en {first.file}:{first.line} y en {req.file}:{req.line}")
                else:
                    registry[req.id] = req
        return registry, duplicates


def task_index(tasks: List[TaskFile]) -> Dict[str, dict]:
    return {t.data["id"]: t.data for t in tasks if t.data and isinstance(t.data.get("id"), str)}


def repeated_json_keys(text: str) -> List[str]:
    """Claves repetidas en algún objeto. Python se queda con la última; quien lee el fichero puede fijarse en otra."""
    repeated = set()

    def check(pairs):
        keys = [k for k, _ in pairs]
        repeated.update(k for k in keys if keys.count(k) > 1)
        return dict(pairs)

    json.loads(text, object_pairs_hook=check)
    return sorted(repeated)


def repeated_front_matter_keys(text: str) -> List[str]:
    m = FRONT_RE.match(text)
    lines = m.group(1).splitlines() if m else []
    keys = [l.split(":", 1)[0].strip() for l in lines if ":" in l and not l.lstrip().startswith("#")]
    return sorted({k for k in keys if keys.count(k) > 1})
