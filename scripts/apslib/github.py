"""Diagnóstico (`aps doctor`) y configuración de GitHub (`aps github`).

Todo pasa por la CLI `gh`, con la sesión de la persona. `doctor` solo lee; `github --apply`
crea la etiqueta de aprobación y el ruleset de la rama principal.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from . import gitutil, rules
from .board import ENVIRONMENT, SECRETS, WORKFLOWS
from .project import Project

RULESET_NAME = "proteger-main"
MERGE_METHODS = ["merge", "squash"]  # con «rebase», main no tiene por qué quedar como la analizó approval-gate
REQUIRED_CHECKS = ["validate", "secrets", "approval-gate", "dependency-review"]
PRODUCT_CHECK, PRODUCT_WORKFLOW = "product", ".github/workflows/product.yml"
PRO_MESSAGE = "Upgrade to GitHub Pro"
# App de GitHub Actions en github.com: así solo cuentan los checks que publica Actions, no un estado con el
# mismo nombre creado por otra app o con un token personal. Otro workflow del repositorio sí podría publicarlo.
ACTIONS_APP_ID = 15368


@dataclass
class Check:
    level: str   # ok | warn | fail
    text: str
    fix: str = ""


Runner = Callable[[List[str], Optional[str]], Tuple[int, str, str]]


def run_gh(args: List[str], stdin: Optional[str] = None, cwd: Optional[Path] = None) -> Tuple[int, str, str]:
    if not shutil.which("gh"):
        return 127, "", "gh no está instalado"
    try:
        proc = subprocess.run(["gh", *args], input=stdin, capture_output=True, text=True, timeout=30, cwd=cwd)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, "", str(exc)
    return proc.returncode, proc.stdout, proc.stderr + proc.stdout if proc.returncode else proc.stderr


def repo_slug(root: Path) -> Optional[str]:
    """owner/repo a partir del remoto origin de GitHub."""
    url = gitutil.git(root, "remote", "get-url", "origin", check=False).strip()
    m = re.search(r"github\.com[:/]([^/]+)/([^/]+?)(?:\.git)?/?$", url)
    return f"{m.group(1)}/{m.group(2)}" if m else None


# ---------------------------------------------------------------------------
# Ruleset
# ---------------------------------------------------------------------------
def required_checks(product: bool = True) -> List[str]:
    """`product` solo si su workflow está en la rama principal: exigir un check que nadie publica deja las PR esperando para siempre."""
    return REQUIRED_CHECKS + ([PRODUCT_CHECK] if product else [])


def product_on_main(slug: str, runner: Runner) -> Tuple[Optional[bool], str]:
    """(si el workflow está en la rama principal, error). None si GitHub no contesta: no es lo mismo que «no está»."""
    code, _, err = runner(["api", f"repos/{slug}/contents/{PRODUCT_WORKFLOW}"])  # sin ref, GitHub mira la rama principal
    if code == 0:
        return True, ""
    return (False, "") if "HTTP 404" in err else (None, err.strip()[:120])


def ruleset_payload(mode: str, min_approvals: int = 1, product: bool = True) -> dict:
    team = mode == "team"
    return {
        "name": RULESET_NAME,
        "target": "branch",
        "enforcement": "active",
        "bypass_actors": [],
        "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
        "rules": [
            {"type": "deletion"},
            {"type": "non_fast_forward"},
            {"type": "pull_request", "parameters": {
                "allowed_merge_methods": MERGE_METHODS,
                "required_approving_review_count": max(1, min_approvals) if team else 0,
                "dismiss_stale_reviews_on_push": True,
                "require_code_owner_review": team,
                "require_last_push_approval": False,
                "required_review_thread_resolution": False,
            }},
            {"type": "required_status_checks", "parameters": {
                "strict_required_status_checks_policy": team,  # trabajando solo no compensa actualizar cada rama antes de fusionar
                "required_status_checks": [{"context": c, "integration_id": ACTIONS_APP_ID} for c in required_checks(product)],
            }},
        ],
    }


def evaluate_branch_rules(active: List[dict], mode: str, repo_allows_rebase: bool = True, product: bool = True) -> List[Check]:
    """Compara las reglas activas de la rama principal con lo que necesita el sistema."""
    by_type = {}
    for r in active:
        by_type.setdefault(r.get("type"), []).append(r.get("parameters") or {})
    out: List[Check] = []
    fix = "python3 scripts/aps.py github --apply (o capítulo 2, paso 5 de la guía)"
    if not active:
        return [Check("fail", "La rama principal no tiene reglas activas: se puede fusionar sin aprobación.", fix)]
    for kind, label in (("deletion", "no se puede borrar"), ("non_fast_forward", "sin push forzado")):
        out.append(Check("ok", f"Rama principal: {label}") if kind in by_type else Check("fail", f"Rama principal: falta la regla «{label}»", fix))
    prs = by_type.get("pull_request", [])
    if not prs:
        out.append(Check("fail", "Rama principal: no exige PR para fusionar", fix))
    elif mode == "team":
        p = prs[0]
        good = p.get("required_approving_review_count", 0) >= 1 and p.get("require_code_owner_review")
        out.append(Check("ok", "Rama principal: PR con revisión de code owners") if good
                   else Check("fail", "Modo equipo: la PR no exige revisión ≥ 1 de code owners", fix))
    else:
        out.append(Check("ok", "Rama principal: exige PR"))
    # Sin el campo, GitHub los permite todos. Con varios rulesets, solo lo que permiten todos.
    if prs and repo_allows_rebase and all("rebase" in (p.get("allowed_merge_methods") or ["rebase"]) for p in prs):
        out.append(Check("warn", "Rama principal: permite «Rebase and merge», que puede dejar main distinta de como la analizó approval-gate", fix))
    if mode == "team" and by_type.get("required_status_checks") and not any(p.get("strict_required_status_checks_policy") for p in by_type["required_status_checks"]):
        out.append(Check("warn", "Modo equipo: no exige que la rama esté al día antes de fusionar, y dos PR a la vez pueden usar el mismo ID", fix))
    contexts = {c.get("context") for p in by_type.get("required_status_checks", []) for c in p.get("required_status_checks", [])}
    missing = [c for c in required_checks(product) if c not in contexts]
    out.append(Check("ok", "Rama principal: exige los checks del sistema") if not missing
               else Check("fail", f"Rama principal: faltan checks obligatorios {missing}", fix))
    if not product:
        get_it = "copier update --trust, fusiónalo y después aps.py github --apply (capítulo 6 de la guía)"
        out.append(Check("fail", f"Exige el check {PRODUCT_CHECK}, pero {PRODUCT_WORKFLOW} no está en la rama principal: las PR se quedarán esperando", get_it)
                   if PRODUCT_CHECK in contexts else
                   Check("warn", f"CI no compila ni prueba el producto: falta {PRODUCT_WORKFLOW} en la rama principal", get_it))
    return out


# ---------------------------------------------------------------------------
# doctor
# ---------------------------------------------------------------------------
def _which(cmd: str) -> bool:
    return shutil.which(cmd) is not None


def git_check() -> Check:
    found = gitutil.version()
    if found >= gitutil.MERGE_TREE_VERSION:
        return Check("ok", f"git {found[0]}.{found[1]}")
    return Check("warn", f"git {found[0]}.{found[1]}: `aps gate` necesita la 2.38 para analizar ramas que no están al día (en CI ya la hay)", "brew install git")


CLAUDE_VERSION = (2, 1, 295)  # la primera con `"onFailure": "block"` en los hooks: https://code.claude.com/docs/en/hooks


def _claude_version_text() -> Optional[str]:
    try:
        return subprocess.run(["claude", "--version"], capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError, UnicodeDecodeError):
        return None


def claude_check() -> Check:
    found = re.search(r"(\d+)\.(\d+)\.(\d+)", _claude_version_text() or "")
    if not found:
        return Check("ok", "Claude Code instalado (no se ha podido leer su versión)")
    if tuple(map(int, found.groups())) >= CLAUDE_VERSION:
        return Check("ok", f"Claude Code {found[0]}")
    return Check("warn", f"Claude Code {found[0]}: hace falta la {'.'.join(map(str, CLAUDE_VERSION))}. En las anteriores, si un hook falla o tarda demasiado, la acción sigue adelante", "claude update")


def readable_secrets(project: Project) -> List[str]:
    """Patrones de secret_globs que Claude Code deja leer: su herramienta de lectura no pasa por hooks, solo por permisos."""
    try:
        deny = json.loads((project.root / ".claude" / "settings.json").read_text(encoding="utf-8"))["permissions"]["deny"] or []
    except (OSError, ValueError, KeyError, TypeError):
        deny = []
    return [g for g in project.cfg("secret_globs") if f"Read({g})" not in deny]


def local_checks(project: Project) -> List[Check]:
    out: List[Check] = []
    root = project.root
    py = sys.version_info
    out.append(Check("ok", f"Python {py.major}.{py.minor}") if py >= (3, 9)
               else Check("fail", f"Python {py.major}.{py.minor}: hace falta 3.9 o superior", "brew install python"))
    out.append(git_check() if _which("git") else Check("fail", "git no está instalado", "xcode-select --install"))
    out.append(claude_check() if _which("claude") else Check("warn", "No encuentro el comando claude", "Instala Claude Code"))
    out.append(Check("ok", "pre-commit instalado") if _which("pre-commit")
               else Check("warn", "pre-commit no está instalado: no se buscan secretos antes de cada commit", "pipx install pre-commit && pre-commit install"))
    hook = root / ".git" / "hooks" / "pre-commit"
    if _which("pre-commit") and gitutil.is_repo(root):
        out.append(Check("ok", "pre-commit activo en este repositorio") if hook.exists() and "pre-commit" in hook.read_text(errors="ignore")
                   else Check("warn", "pre-commit no está activado en este repositorio", "pre-commit install"))

    cfg = project.config
    is_template = (root / "copier.yml").exists() and cfg.get("project_id") in (None, "", "PROJECT-KEY")
    if is_template:
        out.append(Check("ok", "Repositorio de la plantilla: sin inicializar a propósito"))
    elif cfg.get("project_id") in (None, "", "PROJECT-KEY"):
        out.append(Check("fail", "El proyecto no está inicializado (project_id = PROJECT-KEY)", "copier copy … o python3 scripts/aps.py init"))
    approval = cfg.get("approval") or {}
    if approval.get("mode") == "solo" and not approval.get("approvers"):
        out.append(Check("fail", "Modo solo sin aprobadores: approval-gate no puede saber quién aprueba", "añade tu usuario en ai-project.json → approval.approvers"))
    else:
        out.append(Check("ok", f"Aprobación: modo {approval.get('mode')} · aprobadores {approval.get('approvers') or 'cualquier persona del equipo'}"))
    owners = root / ".github" / "CODEOWNERS"
    if owners.exists() and "@OWNER" in owners.read_text(encoding="utf-8") and not is_template:
        out.append(Check("fail", ".github/CODEOWNERS aún tiene @OWNER", "python3 scripts/aps.py init (o sustitúyelo por tu usuario)"))
    if not (cfg.get("verify") or {}).get("commands"):
        out.append(Check("warn", "verify.commands está vacío: aps verify no compila ni pasa tests", "capítulo 2, paso 7 de la guía"))
    leftovers = [p for p in (".template", "copier.yml") if (root / p).exists()] if cfg.get("project_id") not in (None, "", "PROJECT-KEY") else []
    if leftovers:
        out.append(Check("warn", f"Quedan ficheros de la plantilla: {leftovers}", "bórralos en una PR"))
    readable = readable_secrets(project)
    if readable:
        out.append(Check("warn", f"El agente puede leer ficheros que ai-project.json considera secretos: {readable}",
                         "añade " + ", ".join(f'"Read({g})"' for g in readable) + " a permissions.deny en .claude/settings.json, antes de las reglas con !"))
    rep = rules.validate_project(project)
    out.append(Check("ok", f"aps validate: sin errores ({len(rep.warnings)} aviso(s))") if not rep.errors
               else Check("fail", f"aps validate: {len(rep.errors)} error(es)", "python3 scripts/aps.py validate"))
    if gitutil.is_repo(root):
        branch = gitutil.current_branch(root)
        dirty = gitutil.git(root, "status", "--porcelain", check=False).strip()
        out.append(Check("ok" if not dirty else "warn", f"Rama {branch}" + (" · cambios sin commit" if dirty else " · sin cambios pendientes")))
    return out


def github_checks(project: Project, runner: Runner = None) -> List[Check]:
    if runner is None and not _which("gh"):
        return [Check("warn", "gh no está instalado: no puedo comprobar GitHub", "brew install gh && gh auth login")]
    runner = runner or (lambda a, s=None: run_gh(a, s, project.root))
    out: List[Check] = []
    slug = repo_slug(project.root) if gitutil.is_repo(project.root) else None
    if not slug:
        return [Check("warn", "El repositorio no tiene un remoto origin de GitHub", "capítulo 2, paso 4 de la guía")]
    code, out_s, err = runner(["api", f"repos/{slug}"])
    if code != 0:
        return [Check("warn", f"No puedo leer {slug} en GitHub ({err.strip()[:120]})", "gh auth login")]
    repo = json.loads(out_s)
    default = repo.get("default_branch", "main")
    private = repo.get("private")
    out.append(Check("ok", f"GitHub: {slug} ({'privado' if private else 'público'}, rama principal {default})"))

    mode = (project.config.get("approval") or {}).get("mode", "solo")
    label = (project.config.get("approval") or {}).get("label", "human-approved")
    if mode == "solo":
        code, _, _ = runner(["api", f"repos/{slug}/labels/{label}"])
        out.append(Check("ok", f"Existe la etiqueta {label}") if code == 0
                   else Check("fail", f"Falta la etiqueta {label}", "python3 scripts/aps.py github --apply"))

    out.extend(board_checks(project, slug, default, runner))
    code, out_s, err = runner(["api", f"repos/{slug}/rules/branches/{default}"])
    if code != 0 and PRO_MESSAGE in err:
        out.append(Check("fail", "Repositorio privado con GitHub Free: GitHub no permite rulesets ni proteger ramas. "
                                 "Los checks avisan, pero NO impiden fusionar.",
                         "hazlo público, usa GitHub Pro/Team, o acepta que la puerta solo avise"))
        return out
    if code != 0:
        out.append(Check("warn", f"No puedo leer las reglas de {default} ({err.strip()[:120]})"))
        return out
    product, err = product_on_main(slug, runner)
    if product is None:
        out.append(Check("warn", f"No puedo comprobar si {PRODUCT_WORKFLOW} está en la rama principal ({err})"))
    out.extend(evaluate_branch_rules(json.loads(out_s or "[]"), mode, repo.get("allow_rebase_merge", True), product is not False))
    return out


def _who_can_use_it(slug: str, runner: Runner) -> Tuple[Optional[List[Tuple[str, str]]], str]:
    """([(nombre, tipo)] de las ramas y tags que pueden usar los secretos del tablero, error). None: cualquiera, o no hay entorno."""
    code, out, err = runner(["api", f"repos/{slug}/environments/{ENVIRONMENT}"])
    if code != 0:
        return None, "no existe" if "HTTP 404" in err else err.strip()[:120]
    if not (json.loads(out).get("deployment_branch_policy") or {}).get("custom_branch_policies"):
        return None, ""
    code, out, err = runner(["api", f"repos/{slug}/environments/{ENVIRONMENT}/deployment-branch-policies?per_page=100"])
    return ([(p.get("name"), p.get("type") or "branch") for p in json.loads(out).get("branch_policies", [])], "") if code == 0 else (None, err.strip()[:120])


def _secret_names(path: str, runner: Runner) -> Tuple[Optional[set], str]:
    """(nombres de los secretos, error). None si no se pueden ver todos: entonces no se puede decir que falte ninguno."""
    code, out, err = runner(["api", f"{path}?per_page=100"])
    if code != 0:
        return None, err.strip()[:120]
    data = json.loads(out)
    names = {s.get("name") for s in data.get("secrets", [])}
    return (names, "") if data.get("total_count", 0) <= len(names) else (None, "hay más de 100")


def board_checks(project: Project, slug: str, default: str, runner: Runner) -> List[Check]:
    """El token del tablero suele abrir toda la cuenta de una persona: solo lo puede usar la rama principal."""
    if not project.cfg("board")["connector"]:
        return []
    missing = [w for w in WORKFLOWS if not (project.root / w).exists()]
    if missing:
        return [Check("fail", f"Tablero: falta {', '.join(missing)}, así que no se actualiza", "copier update --trust, y elige el tablero cuando pregunte (capítulo 8 de la guía)")]
    allowed, err = _who_can_use_it(slug, runner)
    if err == "no existe":
        return [Check("fail", f"Tablero: falta el entorno «{ENVIRONMENT}» en GitHub", "python3 scripts/aps.py github --apply")]
    if err:
        return [Check("warn", f"Tablero: no puedo comprobar quién puede usar su token ({err})")]
    out: List[Check] = []
    others = sorted(f"{kind} {name}" for name, kind in allowed or [] if (name, kind) != (default, "branch"))
    if allowed is None:
        out.append(Check("fail", "Tablero: cualquier rama puede usar su token", "python3 scripts/aps.py github --apply"))
    elif others:
        out.append(Check("fail", f"Tablero: también pueden usar su token {others}", f"GitHub → Settings → Environments → {ENVIRONMENT}: deja solo la rama {default}"))
    elif not allowed:
        out.append(Check("fail", "Tablero: ninguna rama puede usar su token, así que no se actualiza", "python3 scripts/aps.py github --apply"))
    for path, where in (("actions/secrets", "del repositorio"), ("actions/organization-secrets", "de la organización")):
        names, err = _secret_names(f"repos/{slug}/{path}", runner)
        if names is None:
            out.append(Check("warn", f"Tablero: no puedo comprobar si su token está también en los secretos {where} ({err})"))
        elif names & set(SECRETS):
            out.append(Check("fail", f"Tablero: {sorted(names & set(SECRETS))} está en los secretos {where}, donde lo puede leer cualquier rama",
                             f"bórralo de Settings → Secrets and variables → Actions, y déjalo solo en el entorno «{ENVIRONMENT}»"))
    if not out:
        out.append(Check("ok", f"Tablero: solo {default} puede usar su token"))
    names, err = _secret_names(f"repos/{slug}/environments/{ENVIRONMENT}/secrets", runner)
    if names is None:
        out.append(Check("warn", f"Tablero: no puedo comprobar si están sus secretos ({err})"))
    elif not names >= set(SECRETS):
        out.append(Check("fail", f"Tablero: faltan secretos en el entorno: {sorted(set(SECRETS) - names)}", "capítulo 8 de la guía"))
    return out


def board_steps(project: Project, slug: str, default: str, runner: Runner) -> List[Tuple[str, List[str], Optional[str]]]:
    """Lo que falta para que solo la rama principal pueda usar los secretos del tablero."""
    if not project.cfg("board")["connector"]:
        return []
    allowed, _ = _who_can_use_it(slug, runner)
    path, steps = f"repos/{slug}/environments/{ENVIRONMENT}", []
    if allowed is None:
        policy = {"deployment_branch_policy": {"protected_branches": False, "custom_branch_policies": True}}
        steps.append((f"Crear el entorno «{ENVIRONMENT}» para el token del tablero", ["api", "-X", "PUT", path, "--input", "-"], json.dumps(policy)))
    if (default, "branch") not in (allowed or []):
        steps.append((f"Dejar que solo {default} use ese entorno", ["api", "-X", "POST", f"{path}/deployment-branch-policies", "--input", "-"], json.dumps({"name": default, "type": "branch"})))
    return steps


def print_checks(title: str, checks: List[Check]) -> None:
    icon = {"ok": "✅", "warn": "⚠️ ", "fail": "❌"}
    print(f"\n{title}")
    for c in checks:
        print(f"  {icon[c.level]} {c.text}")
        if c.fix and c.level != "ok":
            print(f"      → {c.fix}")


# ---------------------------------------------------------------------------
# github --apply
# ---------------------------------------------------------------------------
def apply_github(project: Project, apply: bool, runner: Runner = None) -> int:
    runner = runner or (lambda a, s=None: run_gh(a, s, project.root))
    slug = repo_slug(project.root)
    if not slug:
        print("El repositorio no tiene un remoto origin de GitHub.", file=sys.stderr)
        return 1
    approval = project.config.get("approval") or {}
    mode, label = approval.get("mode", "solo"), approval.get("label", "human-approved")
    product, err = product_on_main(slug, runner)
    if product is None:
        print(f"❌ No puedo comprobar si {PRODUCT_WORKFLOW} está en la rama principal ({err}). No cambio nada: repite el comando.", file=sys.stderr)
        return 1
    if not product:
        print(f"⚠️  {PRODUCT_WORKFLOW} no está en la rama principal: no exijo todavía el check {PRODUCT_CHECK}. Fusiónalo y repite este comando.")
    payload = ruleset_payload(mode, int(approval.get("min_approvals") or 1), product)
    steps: List[Tuple[str, List[str], Optional[str]]] = []

    if mode == "solo":
        code, _, _ = runner(["api", f"repos/{slug}/labels/{label}"])
        if code == 0:
            print(f"✅ La etiqueta {label} ya existe")
        else:
            steps.append((f"Crear la etiqueta {label}",
                          ["api", "-X", "POST", f"repos/{slug}/labels", "-f", f"name={label}", "-f", "color=0E8A16",
                           "-f", "description=Revisado y aprobado por una persona"], None))

    code, out_s, err = runner(["api", f"repos/{slug}/rulesets"])
    if code != 0 and PRO_MESSAGE in err:
        print("❌ Repositorio privado con GitHub Free: GitHub no permite rulesets. Hazlo público o usa un plan de pago.", file=sys.stderr)
        return 1
    existing = next((r for r in json.loads(out_s or "[]") if r.get("name") == RULESET_NAME), None) if code == 0 else None
    body = json.dumps(payload, ensure_ascii=False)
    if existing:
        steps.append((f"Actualizar el ruleset {RULESET_NAME} (modo {mode})",
                      ["api", "-X", "PUT", f"repos/{slug}/rulesets/{existing['id']}", "--input", "-"], body))
    else:
        steps.append((f"Crear el ruleset {RULESET_NAME} (modo {mode})",
                      ["api", "-X", "POST", f"repos/{slug}/rulesets", "--input", "-"], body))

    if project.cfg("board")["connector"]:
        code, out_s, err = runner(["api", f"repos/{slug}"])
        if code != 0:
            print(f"❌ No puedo leer {slug} en GitHub ({err.strip()[:120]})", file=sys.stderr)
            return 1
        steps += board_steps(project, slug, json.loads(out_s).get("default_branch", "main"), runner)

    print(f"Repositorio: {slug} · modo {mode}")
    for title, _, _ in steps:
        print(f"• {title}")
    print("\nRuleset que se aplicará:")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    if not apply:
        print("\nNo se ha cambiado nada. Para aplicarlo: python3 scripts/aps.py github --apply")
        return 0
    for title, args, stdin in steps:
        code, _, err = runner(args, stdin)
        if code != 0:
            print(f"❌ {title}: {err.strip()[:300]}", file=sys.stderr)
            return 1
        print(f"✅ {title}")
    print("\nHecho. Comprueba el resultado con: python3 scripts/aps.py doctor")
    return 0
