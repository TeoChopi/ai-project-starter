"""Lee un comando de shell: qué programas lanza y qué ficheros escribe, mueve o borra.

Es una lectura aproximada: no ejecuta nada, no abre los scripts y solo conoce las variables que se definen ahí mismo.
Aquí no hay reglas: las aplica policy.py.
"""
from __future__ import annotations

import itertools
import os
import re
from dataclasses import dataclass, field
from fnmatch import fnmatchcase
from typing import Callable, Dict, Iterable, List, Optional, Set, Tuple

SHELLS = {"sh", "bash", "zsh", "dash", "ksh", "fish", "su"}
INTERPRETERS = re.compile(r"(python[\d.]*|node|ruby|perl|deno|bun|php|tsx|ts-node|uv)$")
DELETES = {"rm", "unlink", "shred", "rmdir", "rimraf", "trash", "grm"}
WRITES = {"touch", "tee", "truncate", "chmod", "chown", "chgrp", "sponge"}
MOVES = {"mv", "gmv"}
COPIES = {"cp", "install", "ln", "rsync", "scp", "gcp"}
# Señales de que un script en línea escribe. `open('x')` solo lee; `texto.replace(a, b)` y `lista.remove(x)` no tocan ficheros.
SCRIPT_DELETES = re.compile(r"os\.remove|(?<![\w.])remove\(|removeSync|unlink|rmtree|rm(dir)?Sync|FileUtils\.rm")
SCRIPT_WRITES = re.compile(r"open(Sync)?\([^\n;]{0,200}?,\s*(mode\s*=\s*)?(['\"][rbtU]*[wax+][rbt+]*['\"]|['\"]\s*\+?>)|\.open\(\s*(mode\s*=\s*)?['\"][rbt]*[wax+]|inplace\s*="
                           r"|(?<!stdout\.)(?<!stderr\.)[wW]rite|rename|truncate|shutil\.copy|copyFile|cpSync|(?<![\w.])copy\w*\(|(?<!re)move\(|os\.replace"
                           r"|\.replace\([^,()]*\)|\.touch\(|FileUtils|" + SCRIPT_DELETES.pattern)
# Escrituras en las que se ve el fichero: open('x', 'w'), Path('x').write_text(…), writeFileSync('x', …)
_WRITES_TO = re.compile(r"""(?:open\(\s*(['"])(?P<a>[^'"\n]+)\1\s*,\s*(?:mode\s*=\s*)?['"][rbtU]*[wax+][rbt+]*['"]|Path\(\s*(['"])(?P<b>[^'"\n]+)\3\s*\)\.(?:write_text|write_bytes|touch|unlink)\("""
                        r"""|writeFile(?:Sync)?\(\s*(['"`])(?P<c>[^'"`\n]+)\5)""")
_SCRIPT_LAUNCHES = re.compile(r"\bexec\w*\(|system|subprocess|popen|spawn")

_OPERATOR = re.compile(r"&>>?|>\||>&|>>|<<<|<<-?|<&|<>|[<>]|&&|\|\||\|&|;;|[;&|()\n]")
_HEREDOC = re.compile(r"<<-?\s*(['\"\\]?)([\w.-]+)")  # con comillas en el nombre, el texto no se expande
# Lo que puede ir delante de un programa, con sus opciones que llevan otro argumento.
_BEFORE = {**dict.fromkeys(("then", "do", "else", "elif", "if", "while", "until", "!", "{", "command", "builtin", "nohup", "bunx", "busybox", "stdbuf"), ()),
           "exec": ("-a",), "sudo": ("-u", "-g", "-h", "-p", "-C", "-D", "-r", "-t", "-U"), "env": ("-u", "-C", "-S"), "nice": ("-n",),
           "timeout": ("-k", "-s"), "time": ("-f", "-o"), "npx": ("-p", "--package")}
_BLOCKS = {"if", "for", "while", "until", "case", "select", "function"}
_XARGS_WITH_VALUE = {"-I", "-n", "-P", "-L", "-d", "-s", "-E", "-a"}
_GIT_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"}
_CURL_WITH_VALUE = "XHudAebFTmwrCEKPQYyzxUcDt"
# Los `cd` que afectan a un comando, en orden, y qué se sabe de cada uno:
#   sure   ha funcionado: `cd x && …`
#   tried  ha funcionado si la carpeta existe: `cd x; …`
#   maybe  puede no haberse ejecutado: `[ -d x ] && cd x; …`, `cd x || …`
Dirs = Tuple[Tuple[str, str], ...]


@dataclass
class Command:
    words: List[str]
    reads: List[str] = field(default_factory=list)  # < fichero
    writes: List[str] = field(default_factory=list)  # > fichero, 2>, >|, &>…
    dirs: Dirs = ()
    stdin: str = ""  # el texto que recibe por la entrada, si está en el propio comando: <<EOF, echo … |
    code: str = ""  # el script en línea que ejecuta: python3 -c, node -e, python3 <<EOF
    sets: List[str] = field(default_factory=list)  # las variables que define: F=x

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
def _heredoc_end(text: str, name: str, start: int) -> "Optional[re.Match[str]]":
    return re.compile(r"^\t*" + re.escape(name) + r"$", re.M).search(text, start)


@dataclass
class _Item:
    kind: str  # word | op | body (el texto de un <<EOF)
    text: str
    inner: List[str] = field(default_factory=list)  # los comandos que lleva dentro: $(…), `…`, <(…)


class _Lexer:
    """Separa palabras y operadores como lo hace la shell, con sus comillas."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.ends: Dict[Tuple[int, str], int] = {}
        self.unclosed = 0

    def end(self, start: int, kind: str, depth: int = 0) -> int:
        """Dónde se cierra lo que se abre en `start`: ' " ` ( o $' («$»). -1 si no se cierra."""
        if (start, kind) not in self.ends:
            if depth > 20 or self.unclosed > 50:  # texto preparado para que esto no acabe nunca
                return -1
            found = self._find_end(start, kind, depth)
            self.unclosed += found < 0
            self.ends[start, kind] = found
        return self.ends[start, kind]

    def _find_end(self, start: int, kind: str, depth: int) -> int:
        text, i = self.text, start + 1
        if kind == "'":
            return text.find("'", i)
        closing = {"$": "'", "(": ")"}.get(kind, kind)
        while i < len(text):
            c = text[i]
            if c == "\\":
                i += 2
                continue
            if c == closing:
                return i
            nested = -1
            if kind == "(" and c in "'\"":
                nested = self.end(i, c, depth + 1)
            elif kind in "(\"" and c == "`":
                nested = self.end(i, c, depth + 1)
            elif (kind == "(" and c == "(") or (kind in "(\"" and text.startswith("$(", i)):
                nested = self.end(i + (c == "$"), "(", depth + 1)
            elif kind == "(" and c == "<":
                m = _HEREDOC.match(text, i)
                last = _heredoc_end(text, m.group(2), m.end()) if m else None
                nested = last.end() - 1 if last else -1
            i = max(i, nested) + 1
        return -1

    def inner(self, start: int, stop: int) -> List[str]:
        """Los $(…) y `…` de un trozo de texto entre comillas dobles."""
        found, i = [], start
        while i < stop:
            if self.text[i] == "\\":
                i += 2
                continue
            opened = i + 1 if self.text.startswith("$(", i) else i if self.text[i] == "`" else -1
            end = self.end(opened, self.text[opened]) if opened >= 0 else -1
            if 0 < end < stop:
                found.append(self.text[opened + 1:end])
                i = end
            i += 1
        return found

    def items(self) -> List[_Item]:
        text, items, word, waiting, i, braces = self.text, [], None, [], 0, False

        def add(more: str, inner: Iterable[str] = ()) -> None:
            nonlocal word
            word = word or _Item("word", "")
            word.text += more
            word.inner += inner

        def close() -> None:
            nonlocal word, braces
            if word is not None:
                items.extend([_Item("word", part, word.inner) for part in _expand_braces(word.text)] if braces else [word])
                word, braces = None, False

        while i < len(text):
            c = text[i]
            if c == "\\" and i + 1 < len(text):
                if text[i + 1] != "\n":
                    add(text[i + 1])
                i += 2
                continue
            quote = "$" if text.startswith("$'", i) else c if c in "'\"" else ""
            end = self.end(i + (quote == "$"), quote) if quote else -1
            if end > 0:  # sin cerrar, es una letra más
                body = text[i + 1 + (quote == "$"):end]
                if quote == "$":
                    add(re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t"}.get(m.group(1), m.group(1)), body, flags=re.S))
                elif quote == '"':
                    add(re.sub(r'\\([\\"$`])', r"\1", body), self.inner(i + 1, end))
                else:
                    add(body)
                i = end + 1
                continue
            opened = i + 1 if text[i:i + 2] in ("$(", "<(", ">(") else i if c == "`" else -1
            end = self.end(opened, text[opened]) if opened >= 0 else -1
            if end > 0:
                add(text[i:end + 1], [text[opened + 1:end]])
                i = end + 1
                continue
            if c == "#" and word is None:
                i = text.find("\n", i) if "\n" in text[i:] else len(text)
                continue
            m = _OPERATOR.match(text, i)
            if m:
                if word and word.text.isdigit() and c in "<>":
                    word = None  # el 2 de «2> fichero»
                close()
                items.append(_Item("op", m.group()))
                heredoc = _HEREDOC.match(text, i) if m.group() in {"<<", "<<-"} else None
                if heredoc:
                    waiting.append((heredoc.group(2), not heredoc.group(1)))
                i = m.end()
                if m.group() == "\n":
                    for name, expands in waiting:
                        last = _heredoc_end(text, name, i)
                        if last:
                            body = text[i:last.start()]
                            items.append(_Item("body", body, _Lexer(body).inner(0, len(body)) if expands else []))
                            i = last.end()
                    waiting = []
                continue
            if c in " \t\r":
                close()
            else:
                braces = braces or c == "{"
                add(c)
            i += 1
        close()
        return items


def _expand_braces(word: str) -> List[str]:
    """{a,b}.md → a.md, b.md"""
    done, pending = [], [word]
    while pending and len(done) + len(pending) < 200:
        word = pending.pop()
        m = re.search(r"(?<!\$)\{([^{}]*,[^{}]*)\}", word)
        if m:
            pending += [word[:m.start()] + part + word[m.end():] for part in reversed(m.group(1).split(","))]
        else:
            done.append(word)
    return done + pending


def _unwrap(words: List[str]) -> List[str]:
    """Sin lo que va delante del programa: VAR=x, sudo -u root, if, then…"""
    while words:
        first = words[0].lower()
        if first == "function":
            words = words[2:]
        elif re.match(r"[A-Za-z_]\w*\+?=", words[0]):
            words = words[1:]
        elif first in _BEFORE:
            words = words[1:]
            while words and words[0].startswith("-"):
                words = words[2:] if words[0] in _BEFORE[first] else words[1:]
            if first == "timeout":
                words = words[1:]
        else:
            break
    return words


def _run_by(cmd: Command, written: Dict[str, str]) -> Tuple[str, str]:
    """(texto para una shell, texto para otro intérprete) que ejecuta: bash -c "…", uv run python - <<EOF, docker … sh -c "…".

    `written`: los ficheros que ha creado antes el propio comando, con su contenido.
    """
    if cmd.prog in {"echo", "printf", "grep", "rg", "which", "type", "git", "gh"}:
        return "", ""
    for i, w in enumerate(cmd.words):
        name, rest = os.path.basename(w).lower(), cmd.words[i + 1:]
        shell = name in SHELLS
        if not shell and not INTERPRETERS.match(name):
            continue
        option = re.compile(r"-[a-z]*c$" if shell else r"-[a-zA-Z0-9]*[cep]$|--eval$|--print$")
        at = next((n for n, a in enumerate(rest[:-1]) if option.match(a)), None)
        if at is not None:
            text = rest[at + 1]
        elif {"-", "-s"} & set(rest) or all(a.startswith("-") for a in rest):
            text = cmd.stdin
        else:
            script = next((a for a in rest if not a.startswith("-")), "")
            text = written.get(script, "") if "-m" not in rest else ""  # python3 -m pytest x.py no ejecuta x.py como script
        if text and not (shell and "-n" in rest):  # bash -n solo comprueba la sintaxis
            return (text, "") if shell else ("", text)
    return written.get(cmd.words[0], ""), ""


def commands(text: str, known: Optional[Dict[str, List[str]]] = None, depth: int = 0, dirs: Dirs = ()) -> List[Command]:
    """Los comandos simples de un texto, incluidos los que van dentro de $(…), `bash -c "…"` o `eval`.

    `known`: las variables que ya se conocen, con sus valores posibles.
    """
    known = dict(known or {})
    found: List[Command] = []
    inside: List[Tuple[str, Dirs]] = []  # textos que también se ejecutan, con su carpeta
    pipes: List[Tuple[Command, Command]] = []
    waiting: List[Command] = []  # los que esperan su <<EOF
    here, outer = dirs, []  # un `cd` entre paréntesis no afecta a lo de fuera
    settled: Dirs = ()  # cómo queda `here` cuando acaba la cadena de && en la que está el último `cd`
    cmd, piped, redirect, before = Command([]), None, "", ""
    blocks = 0  # if, for, case y funciones abiertos: lo que hay dentro puede no ejecutarse
    for item in [*_Lexer(text).items(), _Item("op", "\n")]:
        inside += [(part, here) for part in item.inner]
        if item.kind == "body":
            if waiting:
                waiting.pop(0).stdin += item.text
        elif item.kind == "word" and redirect:
            if redirect == "<<<":
                cmd.stdin += item.text
            elif not redirect.startswith("<<") and not (redirect[-1] == "&" and re.match(r"[\d-]+$", item.text)):  # no 2>&1
                (cmd.writes if ">" in redirect else cmd.reads).append(item.text)
            redirect = ""
        elif item.kind == "word":
            cmd.words.append(item.text)
        elif item.text[0] in "<>" or item.text.startswith("&>"):
            redirect = item.text
            if redirect in {"<<", "<<-"}:
                waiting.append(cmd)
        else:
            redirect, op = "", item.text
            blocks += sum(w in _BLOCKS or (w == "{" and before == ")") for w in itertools.takewhile(lambda w: w in _BLOCKS or w in _BEFORE, cmd.words))
            conditional = before in {"&&", "||", "|", "|&"} or blocks > 0
            if cmd.words[:1] and cmd.words[0] in {"fi", "done", "esac", "}"}:
                blocks = max(0, blocks - 1)
            cmd.sets = [w for w in cmd.words if re.match(r"[A-Za-z_]\w*=", w)]
            cmd.words, cmd.dirs = _unwrap(cmd.words), here
            if cmd.words or cmd.reads or cmd.writes or cmd.sets:
                cmd.words = cmd.words or [":"]
                found.append(cmd)
                pipes += [(piped, cmd)] if piped else []
                piped = cmd if op in {"|", "|&"} else None
                if cmd.prog in {"cd", "pushd", "popd"} and op not in {"|", "|&", "&"}:  # ahí va en un subshell
                    names = [w for w in cmd.words[1:] if w == "-" or not w.startswith("-")]
                    folder = "-" if cmd.prog == "popd" else names[0] if names else "~"
                    settled = (*(settled or here), (folder, "maybe" if conditional else "tried"))
                    here = (*here, (folder, "sure"))
                elif cmd.prog in {"exit", "return"} and before == "||":
                    here = settled = tuple((folder, "sure") for folder, _ in here)  # cd x || exit 1
                before = op
            elif op != "\n":
                piped, before = None, op
            if op == "||":
                here = settled = tuple((folder, "maybe" if how == "sure" else how) for folder, how in here)
            elif op not in {"&&", "|", "|&"} and settled and before == op:
                here, settled = settled, ()
            if op == "(":
                outer.append(here)
            elif op == ")" and outer:
                here, settled = outer.pop(), ()
            cmd = Command([])
    _replace_variables(found, known)
    inside += _run_later(found, pipes)
    if depth < 8:
        found += [c for part, where in inside for c in commands(part, known, depth + 1, where)]
    return found


def _run_later(found: List[Command], pipes: List[Tuple[Command, Command]]) -> List[Tuple[str, Dirs]]:
    """Los textos que estos comandos ejecutan: por una tubería, un script que se acaba de escribir, eval o trap."""
    for source, reader in pipes:
        reader.reads += source.words[1:] if source.prog == "cat" else []
        if not reader.stdin:
            reader.stdin = " ".join(source.words[1:]) if source.prog in {"echo", "printf"} else source.stdin if source.prog in {"cat", "tee"} else ""
    later: List[Tuple[str, Dirs]] = []
    written: Dict[str, str] = {}
    for c in found:
        if c.prog == "xargs":
            c.words += c.stdin.split()[:200]
        script, c.code = _run_by(c, written)
        written.update({path: c.stdin for path in [*c.writes, *(c.words[1:] if c.prog == "tee" else [])] if c.stdin})
        quoted = " ".join(c.words[1:]) if c.prog == "eval" else c.words[1] if c.prog == "trap" and len(c.words) > 1 else ""
        # Los textos con espacios de un script que lanza comandos: os.system("rm x"), subprocess.run("…", shell=True)
        launched = [t for t in texts_in(c.code) if " " in t] if _SCRIPT_LAUNCHES.search(c.code) else []
        later += [(part, c.dirs) for part in (script, quoted, *launched) if part]
    return later


def _replace_variables(found: List[Command], known: Dict[str, List[str]]) -> None:
    """Cambia $f por su valor cuando está a la vista: F=x; for f in a b; do …"""

    def value(word: str) -> List[str]:
        done, pending = [], [word]
        while pending and len(done) + len(pending) < 200:
            word = pending.pop(0)
            m = next((m for m in re.finditer(r"\$(?:(\w+)|\{(\w+)(?::?[-?=][^}]*)?\})", word) if (m.group(1) or m.group(2)) in known), None)
            if m:
                pending = [word[:m.start()] + v.replace("$", "\0") + word[m.end():] for v in known[m.group(1) or m.group(2)]] + pending
            else:
                done.append(word)
        return [w.replace("\0", "$") for w in done + pending]

    for c in found:
        for m in filter(None, (re.match(r"([A-Za-z_]\w*)=(.+)", w, re.S) for w in c.sets)):
            known[m.group(1)] = value(m.group(2))[:1]
        if c.words[0] == "for" and len(c.words) > 3 and c.words[2] == "in":
            known[c.words[1]] = c.words[3:203]
        elif known:
            c.words, c.reads, c.writes = ([new for w in part for new in value(w)] for part in (c.words, c.reads, c.writes))
        c.dirs = tuple((value(folder)[0] if len(value(folder)) == 1 else folder, how) for folder, how in c.dirs)


def texts_in(code: str) -> List[str]:
    """Los textos entre comillas de un script."""
    return [text for _, text in re.findall(r"""(['"`])((?:\\.|(?!\1)[^\\\n])*)\1""", code)]


def runs_git_commit(cmd: Command) -> bool:
    """También detrás de otro programa: poetry run git commit."""
    if cmd.prog in {"echo", "printf", "grep", "rg"}:
        return False
    return any(os.path.basename(w).lower() == "git" and git_args(cmd.words[i:])[1][:1] == ["commit"] for i, w in enumerate(cmd.words))


def script_paths(code: str, args: List[str]) -> List[str]:
    """Los ficheros que puede cambiar un script. Si no se ve cuáles son (`open(p, 'w')`), todos los que nombra."""
    seen = [m.group("a") or m.group("b") or m.group("c") for m in _WRITES_TO.finditer(code)]
    if seen and not SCRIPT_WRITES.search(re.sub(r"\.write(lines)?\(", "", _WRITES_TO.sub("", code))):
        return seen
    return [path for path in (text.strip().lstrip("<>+ ") for text in [*texts_in(code), *args]) if path and not re.search(r"\s", path)]  # en Perl, '>fichero'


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


SEARCHES = {"grep", "egrep", "fgrep", "rg"}
# Comandos que ni ejecutan un texto ni lanzan otro programa. Es una lista corta a propósito: con cualquier otro en la
# misma línea, `echo "…" > x.sh; sh x.sh` y sus muchas variantes serían una forma de esconder un comando.
_HARMLESS = {":", "cat", "cd", "date", "echo", "egrep", "fgrep", "grep", "head", "ls", "mkdir", "printf", "pwd", "rg", "tail", "tee", "true", "wc"}
_HARMLESS_GIT = {"add", "branch", "checkout", "commit", "diff", "fetch", "grep", "log", "merge", "pull", "push", "restore", "rev-parse", "show", "status", "switch", "tag"}
_HARMLESS_GH = {"pr", "issue", "release", "run"}
_HARMLESS_APS = {"board", "doctor", "export", "gate", "links", "metrics", "new-spec", "new-task", "next-id", "show", "status", "trace", "validate"}
_GIT_WITH_TEXT = {"commit", "grep", "log", "merge", "tag"}


def only_harmless(found: List[Command]) -> bool:
    """¿Se sabe lo que hace cada comando de la línea? Entonces, un texto entre comillas no se ejecuta."""
    return all(map(_is_harmless, found))


def _is_harmless(cmd: Command) -> bool:
    if any(re.search(r"(^|/)(\.[^./]|etc/)|hook|\$", path) for path in [*cmd.writes, *(cmd.words[1:] if cmd.prog == "tee" else [])]):  # .husky/pre-commit, ~/.bashrc: otro programa los ejecuta
        return False
    if cmd.code or "/" in cmd.words[0] or (cmd.sets and cmd.prog != ":"):  # GIT_PAGER='…' git log ejecuta ese texto
        return False
    if cmd.prog == "git":
        args = cmd.words[1:]  # con -c o --config-env, git puede ejecutar lo que se le diga
        return args[:1] != [] and args[0] in _HARMLESS_GIT and not any(a.startswith(("-O", "--open-files", "--upload-pack", "--receive-pack", "--exec")) for a in args)
    if cmd.prog == "gh":
        return cmd.words[1:2] != [] and cmd.words[1] in _HARMLESS_GH
    if INTERPRETERS.match(cmd.prog):
        return os.path.basename("".join(cmd.words[1:2])) == "aps.py" and aps_command(cmd) in _HARMLESS_APS
    return cmd.prog in _HARMLESS and not (cmd.prog == "rg" and any(w.startswith(("--pre", "--hostname-bin")) for w in cmd.words))


def quoted_texts(cmd: Command) -> List[str]:
    """Los textos que lleva: el mensaje de un commit, lo que busca grep, lo que escribe echo. Sin el nombre de la opción.

    Solo tiene sentido si `only_harmless`.
    """
    if not (cmd.prog in SEARCHES | {"echo", "printf", "gh"} or (cmd.prog == "git" and cmd.words[1] in _GIT_WITH_TEXT)):
        return []
    values = (w.partition("=")[2] if w.startswith("--") else w[2:] if w.startswith("-") else w for w in cmd.words[1:])
    return [v for v in values if re.search(r"\s", v)]


def without_quotes(text: str, found: List[Command]) -> str:
    """El comando sin los textos que solo cita, para buscar en él comandos prohibidos.

    Por cada cita se quita una aparición: si además se ejecuta, sigue habiendo otra. Ante la duda, el texto se queda.
    """
    if not only_harmless(found):
        return text
    quotes = [quote for cmd in found for quote in quoted_texts(cmd)]
    typed = {quote.strip() for quote in quotes}
    # Lo que llega por la entrada: un <<EOF. Si viene de otro comando por una tubería, es el mismo texto y ya está contado.
    quotes += dict.fromkeys(cmd.stdin.strip("\n") for cmd in found if cmd.stdin.strip() and cmd.stdin.strip() not in typed)
    for quote in quotes:
        start = text.find(quote)
        before = text[:start]
        literal = before.endswith("'") or re.search(r"<<-?\s*['\"\\][^\n]*\n+\Z", before)  # ahí la shell no sustituye nada
        if start >= 0 and (literal or not re.search(r"\$\(|`", quote)):
            text = before + "_" + text[start + len(quote):]
    return text


def aps_command(cmd: Command) -> str:
    """El subcomando de aps.py que ejecuta: python3 scripts/aps.py --root . approve X → approve."""
    if cmd.prog in SEARCHES | {"echo", "printf"}:
        return ""
    at = next((i for i, w in enumerate(cmd.words) if os.path.basename(w).lower() == "aps.py"), None)
    rest = cmd.words[at + 1:] if at is not None else []
    while rest and rest[0].startswith("-"):
        rest = rest[2 if re.fullmatch(r"--r(o(ot?)?)?", rest[0]) else 1:]  # argparse admite --roo
    return rest[0].lower() if rest else ""


def plain(found: Iterable[Command]) -> str:
    """Los comandos de git y gh, uno por línea y sin opciones delante del subcomando, para aplicarles los patrones.

    Un argumento con espacios es un texto, como el mensaje de un commit: lo que diga no son opciones.
    """
    lines = [["git", *git_args(c.words)[1]] if c.prog == "git" else ["gh", *gh_args(c.words)] for c in found if c.prog in {"git", "gh"}]
    return "\n".join(" ".join("_" if re.search(r"\s", w) else w for w in line) for line in lines)


# ---------------------------------------------------------------------------
# De un comando a los ficheros que cambia
# ---------------------------------------------------------------------------
def _values(args: List[str], short: str = "", long: Tuple[str, ...] = (), with_value: str = "") -> List[str]:
    """Los valores de una opción, en cualquiera de sus formas: -o X, -oX, -sSLo X, --output X, --output=X.

    `with_value`: otras opciones cortas que llevan valor. En -XPOST, la O es del valor de -X.
    """
    out = []
    before = re.compile(rf"-[^\W{with_value}]*?{short}") if short else None
    for i, a in enumerate(args):
        following = args[i + 1] if i + 1 < len(args) else ""
        name, eq, value = a.partition("=")
        m = before.match(a) if before and not a.startswith("--") else None
        if name in long:
            out.append(value if eq else following)
        elif m:
            out.append(a[m.end():] or following)
    return [v for v in out if v]


def _names_in_urls(args: List[str]) -> List[str]:
    return [a.split("?")[0].rstrip("/").rsplit("/", 1)[-1] for a in args if "://" in a]


def _find_filter(tests: List[str], start: str) -> Optional[Callable[[str], bool]]:
    """Los -name y -path de find, con sus -o. Sin ellos cuenta todo lo que hay en la carpeta."""
    while True:  # un grupo negado, ! ( … ), solo quita ficheros: sin él se cuenta de más
        start_of = next((i for i, (a, b) in enumerate(zip(tests, tests[1:])) if a in {"!", "-not"} and b == "("), None)
        if start_of is None:
            break
        stop = tests.index(")", start_of) if ")" in tests[start_of:] else len(tests)
        tests = tests[:start_of] + tests[stop + 1:]
    branches: List[List[Tuple[str, str, bool]]] = [[]]
    pruned = False
    for i, t in enumerate(tests):
        if t in {"-o", "-or"}:
            branches = branches[:-1] if pruned else branches  # lo que -prune deja fuera
            branches.append([])
            pruned = False
        elif t == "-prune":
            pruned = True
        elif t in {"-name", "-iname", "-path", "-ipath", "-wholename", "-regex", "-iregex"} and i + 1 < len(tests):
            branches[-1].append((t, tests[i + 1], i > 0 and tests[i - 1] in {"!", "-not"}))

    def fits(parts: List[str], option: str, pattern: str, negated: bool) -> bool:
        paths = parts if option in {"-name", "-iname"} else ["/".join([start.rstrip("/"), *parts[:n + 1]]) for n in range(len(parts))]
        if option.startswith("-i"):
            paths, pattern = [p.lower() for p in paths], pattern.lower()
        if option.endswith("regex"):
            try:
                test = re.compile(re.sub(r"\\([(|)])", r"\1", pattern)).fullmatch  # en find, \( \| \) agrupan
            except re.error:
                return True
        else:
            def test(path: str) -> bool:
                return fnmatchcase(path, pattern)
        return any(map(test, paths)) != negated  # también si coincide una carpeta que lo contiene

    return lambda rel: any(all(fits(rel.split("/"), *rule) for rule in branch) for branch in branches)


def _applied_to_files(words: List[str], marks: Tuple[str, ...]) -> Tuple[Set[str], List[Target]]:
    """Qué hace un comando con los ficheros que le dan find o xargs (`marks` los representa), y qué más cambia."""
    run = Command(_unwrap(words) or [":"])
    script, code = _run_by(run, {})
    changes = {"write"} if SCRIPT_WRITES.search(code) else set()
    others = []
    for target in [t for c in [run, *commands(script)] for t in write_targets(c)]:
        if any(mark in target.path for mark in (*marks, "$")):  # sh -c 'rm "$1"' _ {}
            changes.add(target.how)
        else:
            others.append(target)
    return changes, others


def _run_by_xargs(cmd: Command) -> Tuple[Set[str], List[Target]]:
    args = cmd.words[1:]
    while args and args[0].startswith("-"):
        args = args[2:] if args[0] in _XARGS_WITH_VALUE else args[1:]
    mark = next(iter(_values(cmd.words[1:], "I", ("--replace",))), "")
    return _applied_to_files(args if mark else [*args, "<fichero>"], (mark or "<fichero>",))


def xargs_changes_files(cmd: Command) -> bool:
    """¿Cambia los ficheros que recibe por la entrada? No se ven en el comando."""
    return cmd.prog == "xargs" and bool(_run_by_xargs(cmd)[0])


def _find_targets(args: List[str]) -> List[Target]:
    while args and args[0] in {"-L", "-H", "-P"}:
        args = args[1:]
    n = next((i for i, a in enumerate(args) if a.startswith("-") or a in {"(", "!"}), len(args))
    starts, tests = args[:n] or ["."], args[n:]
    out = [Target("find", v) for v in _values(tests, long=("-fprint", "-fprint0", "-fls", "-fprintf"))]
    changes = {"delete"} if "-delete" in tests else set()
    for i, t in enumerate(tests):
        if t in {"-exec", "-execdir", "-ok", "-okdir"}:
            stop = next((n for n in range(i, len(tests)) if tests[n] in {";", "+"}), len(tests))
            found, others = _applied_to_files(tests[i + 1:stop], ("{}",))
            changes |= found
            out += others
    if not changes or "-empty" in tests:
        return out
    how = next(h for h in ("delete", "move", "write") if h in changes)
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
    if prog in COPIES | MOVES:
        into = _values(args, "t", ("--target-directory",)) if prog not in {"rsync", "scp"} else []
        sources = [a for a in names if a not in into] if into else names[:-1]
        if not sources:
            return out
        moved = [Target(prog, a, "move", deep=True) for a in sources] if prog in MOVES else []
        moved += [Target(prog, names[-1], "delete", deep=True)] if prog == "rsync" and any(f.startswith("--del") for f in flags) else []
        return out + moved + [Target(prog, (into or names[-1:])[0], sources=tuple(sources))]
    if prog == "dd":
        return out + [Target(prog, a[3:]) for a in args if a.startswith("of=")]
    in_place = prog in {"sed", "gsed", "perl", "ruby", "yq"} and any(re.match(r"-[0-9nEprszulaw]*i|--in-?place", f) for f in flags)
    if prog == "sd":
        return out + [Target(prog, a) for a in names[2:]]
    if in_place or (prog in {"prettier", "eslint", "stylelint", "biome"} and {"--write", "--fix"} & set(flags)):
        return out + [Target(prog, a) for a in names]
    if prog in {"awk", "gawk"}:  # awk también escribe con `print > "fichero"`
        inside = [m for a in names for m in re.findall(r">\s*\"([^\"\n]+)\"", a)]
        return out + [Target(prog, a) for a in (names if "inplace" in names else inside)]
    if prog in {"curl", "wget"}:
        curl = prog == "curl"
        folder = (_values(args, long=("--output-dir",)) if curl else _values(args, "P", ("--directory-prefix",))) or ["."]
        named = _values(args, "o" if curl else "O", ("--output", "--output-document"), _CURL_WITH_VALUE if curl else "")
        # Sin nombre, wget usa el de la URL; curl, solo con -O.
        if any(re.match(rf"-[^\W{_CURL_WITH_VALUE}o]*O|--remote-name", f) for f in flags) if curl else not named and "--spider" not in flags:
            named = named + _names_in_urls(args)
        return out + [Target(prog, v if v.startswith("/") else f"{folder[0]}/{v}") for v in named]
    if prog in {"sort", "pandoc"}:
        return out + [Target(prog, v) for v in _values(args, "o")]
    if prog == "tar" and (re.match(r"[a-zA-Z]*x", args[0] if args else "") or any(re.match(r"-[a-zA-Z]*x|--extract|--get", f) for f in flags)):
        return out + [Target(prog, f"{v}/{name}") for v in _values(args, "C", ("--directory",)) for name in ("_", "_.md")]  # no se sabe qué trae
    if prog == "unzip":
        return out + [Target(prog, f"{v}/{name}") for v in _values(args, "d") for name in ("_", "_.md")]
    if prog == "find":
        return out + _find_targets(args)
    if prog == "xargs":
        return out + _run_by_xargs(cmd)[1]
    if prog == "patch":
        return out + [Target(prog, a) for a in [*names, *paths_in_diff(cmd.stdin)]]
    if prog == "git":
        return out + _git_targets(cmd)
    return out


def _git_targets(cmd: Command) -> List[Target]:
    _, args = git_args(cmd.words)
    sub, rest = (args[0] if args else ""), args[1:]
    names = [a for a in rest if not a.startswith("-")]
    if sub == "restore":
        if any(a in {"--staged", "-S"} for a in rest) and not any(a in {"--worktree", "-W", "-SW", "-WS"} for a in rest):
            return []  # solo cambia lo preparado para el commit, no el fichero
        # Sin origen, una carpeta vuelve a como estaba: no se pierde nada aprobado.
        source = _values(rest, "s", ("--source",))
        return [Target("git restore", a, deep=bool(source)) for a in names if a not in source]
    if sub == "checkout":
        if any(re.match(r"-[bB]|--orphan", a) for a in rest):
            return []
        cut = rest.index("--") if "--" in rest else -1
        other = cut > 0 or (cut < 0 and len(names) > 1)  # git checkout main -- docs: trae lo de otra rama
        return [Target("git checkout", a, deep=other) for a in (rest[cut + 1:] if cut >= 0 else names[1:] if other else names)]
    if sub == "rm":
        return [Target("git rm", a, "delete", deep="--cached" not in rest) for a in names]
    if sub == "mv":
        return [Target("git mv", a, "move", deep=True) for a in names[:-1]] + [Target("git mv", a, sources=tuple(names[:-1])) for a in names[-1:]]
    if sub in {"archive", "format-patch"}:
        return [Target(f"git {sub}", v) for v in _values(rest, "o", ("--output-directory",))]
    if sub in {"apply", "am"}:
        return [Target(f"git {sub}", a) for a in paths_in_diff(cmd.stdin)]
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
