"""Lee un comando de shell: qué programas lanza y qué ficheros escribe, mueve o borra.

Es una lectura aproximada: no ejecuta nada, no conoce las variables y no abre los scripts. Ante la duda, cuenta de más.
Aquí no hay reglas: las aplica policy.py.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from fnmatch import fnmatchcase
from typing import Callable, Iterable, List, Optional, Tuple

SHELLS = {"sh", "bash", "zsh", "dash", "ksh", "fish"}
INTERPRETERS = re.compile(r"(python[\d.]*|node|ruby|perl|deno|bun|php)$")
DELETES = {"rm", "unlink", "shred", "rmdir"}
WRITES = {"touch", "tee", "truncate", "chmod", "chown", "chgrp"}
COPIES = {"cp", "install", "ln", "rsync", "scp"}

_OPERATOR = re.compile(r"&>>?|>\||>&|>>|<<<|<<-?|<&|<>|[<>]\(|[<>]|&&|\|\||\|&|;;|[;&|()\n]")
_BEFORE = {"then", "do", "else", "elif", "if", "while", "until", "!", "{", "exec", "sudo", "env", "command", "builtin", "time", "nice", "nohup", "timeout"}
_WITH_VALUE = {"-u", "-g", "-n", "-C", "-k", "-s"}  # opciones de esos programas que llevan otro argumento
_GIT_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"}


@dataclass
class Command:
    words: List[str]
    reads: List[str] = field(default_factory=list)  # < fichero
    writes: List[str] = field(default_factory=list)  # > fichero, 2>, >|, &>…
    script: str = ""  # el texto que recibe un intérprete por la entrada: python3 <<EOF

    @property
    def prog(self) -> str:
        return os.path.basename(self.words[0]).lower()  # en un Mac, RM también ejecuta rm


@dataclass
class Target:
    """Un fichero o carpeta que el comando cambia, tal como está escrito."""
    prog: str
    path: str
    how: str = "write"  # write | move | delete
    deep: bool = False  # también lo que cuelga de la carpeta
    sources: Tuple[str, ...] = ()  # lo que se copia dentro, si `path` es una carpeta
    only: Optional[Callable[[str], bool]] = None  # los filtros de find; recibe la ruta desde `path`


# ---------------------------------------------------------------------------
# Del texto a los comandos
# ---------------------------------------------------------------------------
def _closing_quote(text: str, start: int) -> int:
    quote, i = text[start], start + 1
    while i < len(text):
        if text[i] == "\\" and quote == '"':
            i += 1
        elif text[i] == quote:
            return i
        i += 1
    return -1


def _lex(text: str) -> List[Tuple[str, str]]:
    """Palabras («word»), operadores («op») y textos de <<EOF («body»), en orden y sin comillas."""
    items: List[Tuple[str, str]] = []
    word: Optional[str] = None
    heredocs: List[str] = []
    i = 0

    def close() -> None:
        nonlocal word
        if word is not None:
            if items and items[-1][0] == "op" and items[-1][1] in {"<<", "<<-"}:
                heredocs.append(word)
            items.append(("word", word))
            word = None

    while i < len(text):
        c = text[i]
        if c == "\\" and i + 1 < len(text):
            if text[i + 1] != "\n":
                word = (word or "") + text[i + 1]
            i += 2
            continue
        if c in "'\"":
            end = _closing_quote(text, i)
            if end > 0:  # sin cerrar, es una letra más
                inner = text[i + 1:end]
                word = (word or "") + (re.sub(r'\\([\\"$`])', r"\1", inner) if c == '"' else inner)
                i = end + 1
                continue
        if c == "#" and word is None:
            i = text.find("\n", i) if "\n" in text[i:] else len(text)
            continue
        m = _OPERATOR.match(text, i)
        if m:
            if word and word.isdigit() and m.group()[0] in "<>":
                word = None  # el 2 de «2> fichero»
            close()
            items.append(("op", m.group()))
            i = m.end()
            if m.group() == "\n":
                for end_word in heredocs:
                    end_line = re.compile(r"^\t*" + re.escape(end_word) + r"$", re.M).search(text, i)
                    if end_line:
                        items.append(("body", text[i:end_line.start()]))
                        i = end_line.end()
                heredocs = []
            continue
        if c in " \t\r":
            close()
        else:
            word = (word or "") + c
        i += 1
    close()
    return items


def _unwrap(words: List[str]) -> List[str]:
    """Sin lo que va delante del programa: VAR=x, sudo -u root, if, then…"""
    while words and (re.match(r"[A-Za-z_]\w*\+?=", words[0]) or words[0].lower() in _BEFORE):
        first, words = words[0].lower(), words[1:]
        while first in _BEFORE and words and words[0].startswith("-"):
            words = words[2:] if words[0] in _WITH_VALUE else words[1:]
        if first == "timeout":
            words = words[1:]
    return words


def commands(text: str, depth: int = 0) -> List[Command]:
    """Los comandos simples de un texto, incluidos los que van dentro de $(…), `bash -c "…"` o `eval`."""
    found: List[Command] = []
    texts: List[str] = []
    words: List[str] = []
    reads: List[str] = []
    writes: List[str] = []
    redirect = ""
    for kind, value in [*_lex(text), ("op", "\n")]:
        if kind == "body":
            texts.append(value)
        elif kind == "word" and redirect:
            if redirect == "<<<":
                texts.append(value)
            elif not redirect.startswith("<<") and not (redirect[-1] == "&" and re.match(r"[\d-]+$", value)):  # no 2>&1
                (writes if ">" in redirect else reads).append(value)
            redirect = ""
        elif kind == "word":
            words.append(value)
        elif value[0] in "<>" or value.startswith("&>"):
            redirect = value if not value.endswith("(") else ""
            if not value.endswith("("):
                continue
        if kind == "op":
            redirect = ""
            real = _unwrap(words)
            if real or reads or writes:
                found.append(Command(real or [":"], reads, writes))
            words, reads, writes = [], [], []
    if depth > 4:
        return found

    shells = [c for c in found if c.prog in SHELLS]
    inner: List[str] = []
    for c in found:
        if c.prog == "eval":
            inner.append(" ".join(c.words[1:]))
        for w in c.words:
            inner += [a or b for a, b in re.findall(r"\$\((.+)\)|`([^`]+)`", w, re.S)]
        if INTERPRETERS.match(c.prog):
            c.script = "\n".join(texts)
        if shells and c.prog in {"echo", "printf"}:
            inner.append(" ".join(c.words[1:]))  # echo "…" | bash
    for c in shells:
        inner += [c.words[i + 1] for i, w in enumerate(c.words[:-1]) if re.match(r"-[a-z]*c$", w)]
    if shells:
        inner += texts
    return found + [c for part in inner for c in commands(part, depth + 1)]


def git_args(words: List[str]) -> Tuple[List[str], List[str]]:
    """(carpetas de -C y --work-tree, el subcomando con sus argumentos): git -C x -c a=b push → ([x], [push])."""
    dirs, i = [], 1
    while i < len(words) and words[i].startswith("-"):
        name, eq, value = words[i].partition("=")
        if not eq and name in _GIT_WITH_VALUE:
            value = words[i + 1] if i + 1 < len(words) else ""
            i += 1
        if name in {"-C", "--work-tree"}:
            dirs.append(value)
        i += 1
    return dirs, words[i:]


def gh_args(words: List[str]) -> List[str]:
    """Los argumentos de gh sin el repositorio: gh pr -R o/r merge 12 → [pr, merge, 12]."""
    out, i = [], 1
    while i < len(words):
        if words[i] in {"-R", "--repo"}:
            i += 2
            continue
        if not words[i].startswith("--repo="):
            out.append(words[i])
        i += 1
    return out


def plain(found: Iterable[Command]) -> str:
    """Los comandos de git y gh, uno por línea y sin opciones delante del subcomando, para aplicarles los patrones."""
    lines = [" ".join(["git", *git_args(c.words)[1]] if c.prog == "git" else ["gh", *gh_args(c.words)]) for c in found if c.prog in {"git", "gh"}]
    return "\n".join(line.replace("\n", " ") for line in lines)


# ---------------------------------------------------------------------------
# De un comando a los ficheros que cambia
# ---------------------------------------------------------------------------
def _values(args: List[str], short: str = "", long: Tuple[str, ...] = ()) -> List[str]:
    """Los valores de una opción, en cualquiera de sus formas: -o X, -oX, -sSLo X, --output X, --output=X."""
    out = []
    for i, a in enumerate(args):
        following = args[i + 1] if i + 1 < len(args) else ""
        name, eq, value = a.partition("=")
        if name in long:
            out.append(value if eq else following)
        elif short and re.match(rf"-[a-zA-Z]*{short}", a):
            out.append(a.split(short, 1)[1] or following)
    return [v for v in out if v]


def _name_in_url(args: List[str]) -> List[str]:
    return [a.split("?")[0].rstrip("/").rsplit("/", 1)[-1] for a in args if "://" in a]


def _find_filter(tests: List[str], start: str) -> Optional[Callable[[str], bool]]:
    """Los -name y -path de find. Sin ellos, o con -o, cuenta todo lo que hay en la carpeta."""
    rules = []
    for i, t in enumerate(tests[:-1]):
        if t in {"-name", "-iname", "-path", "-ipath", "-wholename"}:
            rules.append((t, tests[i + 1], i > 0 and tests[i - 1] in {"!", "-not"}))
    if not rules or {"-o", "-or"} & set(tests):
        return None

    def matches(rel: str) -> bool:
        parts = rel.split("/")
        for option, pattern, negated in rules:
            paths = parts if option.endswith("name") and option != "-wholename" else ["/".join([start.rstrip("/"), *parts[:n + 1]]) for n in range(len(parts))]
            if option.startswith("-i"):
                paths, pattern = [p.lower() for p in paths], pattern.lower()
            if any(fnmatchcase(p, pattern) for p in paths) == negated:  # también si coincide una carpeta que lo contiene
                return False
        return True
    return matches


def _find_targets(args: List[str]) -> List[Target]:
    while args and args[0] in {"-L", "-H", "-P"}:
        args = args[1:]
    n = next((i for i, a in enumerate(args) if a.startswith("-") or a in {"(", "!"}), len(args))
    starts, tests = args[:n] or ["."], args[n:]
    out = [Target("find", v) for v in _values(tests, long=("-fprint", "-fprint0", "-fls", "-fprintf"))]
    how = "delete" if "-delete" in tests else ""
    for i, t in enumerate(tests[:-1]):
        if t in {"-exec", "-execdir", "-ok", "-okdir"}:
            run = Command(_unwrap(tests[i + 1:]) or [":"])
            if run.prog in DELETES:
                how = "delete"
            elif run.prog == "mv":
                how = how or "move"
            elif run.prog in SHELLS or INTERPRETERS.match(run.prog) or write_targets(run):
                how = how or "write"
    if not how or "-empty" in tests:
        return out
    return out + [Target("find", start, how, deep=True, only=_find_filter(tests, start)) for start in starts]


def write_targets(cmd: Command) -> List[Target]:
    prog, args = cmd.prog, cmd.words[1:]
    names = [a for a in args if not a.startswith("-")]
    flags = [a for a in args if a.startswith("-")]
    out = [Target(">", v) for v in cmd.writes]
    out += [Target(prog, v) for v in _values(args, long=("--output", "--output-document", "--output-file", "--outfile"))]

    if prog in DELETES:
        return out + [Target(prog, a, "delete", deep=prog != "rmdir") for a in names]
    if prog in WRITES:
        recursive = any(re.match(r"-[a-zA-Z]*R", f) or f == "--recursive" for f in flags)
        return out + [Target(prog, a, deep=recursive) for a in (names[1:] if prog.startswith("ch") else names)]
    if prog in COPIES | {"mv"}:
        into = _values(args, "t", ("--target-directory",)) if prog in {"cp", "mv", "install", "ln"} else []
        sources = [a for a in names if a not in into] if into else names[:-1]
        if not sources:
            return out
        moved = [Target(prog, a, "move", deep=True) for a in sources] if prog == "mv" else []
        return out + moved + [Target(prog, (into or names[-1:])[0], sources=tuple(sources))]
    if prog == "dd":
        return out + [Target(prog, a[3:]) for a in args if a.startswith("of=")]
    if prog in {"sed", "perl", "ruby"} and any(re.match(r"-[0-9nEprszulaw]*i|--in-place", f) for f in flags):
        return out + [Target(prog, a) for a in names]
    if prog in {"awk", "gawk"} and "inplace" in names:
        return out + [Target(prog, a) for a in names]
    if prog in {"curl", "wget"}:
        folder = (_values(args, long=("--output-dir",)) if prog == "curl" else _values(args, "P", ("--directory-prefix",))) or ["."]
        named = _values(args, "o" if prog == "curl" else "O", ("--output", "--output-document"))
        # Sin nombre, wget usa el de la URL; curl, solo con -O.
        if (not named) if prog == "wget" else any(re.match(r"-[a-zA-Z]*O|--remote-name", f) for f in flags):
            named = named + _name_in_url(args)
        return out + [Target(prog, v if v.startswith("/") else f"{folder[0]}/{v}") for v in named]
    if prog in {"sort", "pandoc"}:
        return out + [Target(prog, v) for v in _values(args, "o")]
    if prog == "tar" and (re.match(r"[a-zA-Z]*x", args[0] if args else "") or any(re.match(r"-[a-zA-Z]*x|--extract|--get", f) for f in flags)):
        return out + [Target(prog, f"{v}/_") for v in _values(args, "C", ("--directory",))]
    if prog == "unzip":
        return out + [Target(prog, f"{v}/_") for v in _values(args, "d")]
    if prog == "find":
        return out + _find_targets(args)
    if prog == "patch":
        return out + [Target(prog, a) for a in names]
    if prog == "git":
        return out + _git_targets(cmd)
    return out


def _git_targets(cmd: Command) -> List[Target]:
    _, args = git_args(cmd.words)
    sub, rest = (args[0] if args else ""), args[1:]
    names = [a for a in rest if not a.startswith("-")]
    if sub == "restore" and any(a in {"--staged", "-S"} for a in rest) and not any(a in {"--worktree", "-W", "-SW", "-WS"} for a in rest):
        return []  # solo cambia lo preparado para el commit, no el fichero
    if sub in {"checkout", "restore"}:
        return [Target(f"git {sub}", a) for a in names]
    if sub == "rm":
        return [Target("git rm", a, "delete", deep=True) for a in names]
    if sub == "mv":
        return [Target("git mv", a, "move", deep=True) for a in names[:-1]] + [Target("git mv", a, sources=tuple(names[:-1])) for a in names[-1:]]
    if sub in {"archive", "format-patch"}:
        return [Target(f"git {sub}", v) for v in _values(rest, "o", ("--output-directory",))]
    return []


def diff_files(cmd: Command) -> List[str]:
    """Los ficheros .diff que aplica un comando: los cambios están dentro."""
    if cmd.prog == "patch":
        return _values(cmd.words[1:], "i", ("--input",)) + cmd.reads
    if cmd.prog == "git":
        _, args = git_args(cmd.words)
        if args and args[0] in {"apply", "am"}:
            return [a for a in args[1:] if not a.startswith("-")] + cmd.reads
    return []


def paths_in_diff(text: str) -> List[str]:
    """Rutas que cambia un diff. Con tildes o espacios, git las escribe entre comillas y en octal."""
    out = []
    for line in text.splitlines():
        m = re.match(r"(?:\+\+\+|---|rename from|rename to|copy to) (.+)", line)
        if m:
            path = m.group(1).split("\t")[0].strip()
            if path.startswith('"') and path.endswith('"'):
                path = re.sub(r"\\([0-7]{3}|.)", lambda e: chr(int(e.group(1), 8)) if len(e.group(1)) == 3 else e.group(1), path[1:-1])
                path = path.encode("latin-1", "replace").decode("utf-8", "replace")
            out.append(re.sub(r"^[ab]/", "", path))
        elif line.startswith("diff --git "):
            out += re.findall(r" b/(\S+)$", line)  # un borrado o un cambio de permisos no lleva +++
    return [p for p in out if p != "/dev/null"]
