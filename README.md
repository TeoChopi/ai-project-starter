# AI Project Starter v2

Plantilla para especificar, planificar y construir software con agentes de IA (Claude Code) sin perder el control: las reglas críticas no se piden, se **imponen**; la evidencia la comprueba una máquina; y ningún agente puede aprobarse a sí mismo.

Independiente del stack: apps móviles (Android, iOS, KMP), web, backend o automatizaciones.

## Cómo funciona

| Pieza | Qué hace | Dónde |
|---|---|---|
| Constitución | Reglas para cualquier agente: fuente de verdad, contenido no confiable, qué solo hace una persona, evidencia | `AGENTS.md` (Claude Code lo carga vía `CLAUDE.md`) |
| Flujo por funcionalidad | Proyecto ligero una vez; luego spec (EARS) → plan → tareas → implementación → revisión por funcionalidad | `docs/WORKFLOW.md`, `specs/` |
| Skills | `/iniciar`, `/producto`, `/diseno`, `/arquitectura`, `/especificar`, `/planificar`, `/desglosar`, `/refinar`, `/implementar`, `/revisar`, `/explorar`, `/traspaso`, `/preparar-release` | `.claude/skills/` |
| Subagentes | Analista, UX, arquitecto, planner, autor de tests, desarrollador y revisores independientes (QA, código, seguridad) sin permisos de edición | `.claude/agents/` |
| Imposición | Permisos, hooks deterministas (rutas protegidas, secretos, estados humanos, alcance bloqueado, tests, comandos peligrosos, dependencias) | `.claude/settings.json`, `.claude/hooks/` |
| Validador | Esquemas JSON, definición de ready/done, trazabilidad, inyección, ciclos, CSV seguro | `scripts/aps.py` |
| Continuidad | Estado inyectado al iniciar sesión, traspaso al cerrar, registro de decisiones | `PROGRESS.md`, `DECISIONS.md`, hook `SessionStart` |
| CI | Tests del sistema, validación, gitleaks y puerta de aprobación humana con código de la rama base | `.github/workflows/governance.yml` |
| Medición | Evals de guardarraíles (pass^N) y métricas de retrabajo y ciclo | `evals/`, `aps metrics` |

## Empezar

**Con Copier** (recomendado: permite recibir mejoras de la plantilla):

```bash
pipx install copier
copier copy --trust gh:<owner>/ai-project-starter mi-proyecto   # pregunta clave, modo de aprobación y aprobadores
cd mi-proyecto && git init && git add -A && git commit -m "chore: proyecto desde AI Project Starter"
```

**Copiando la carpeta**: copia todo salvo `.git/`, `.template/` y `copier.yml`, y ejecuta tú (no un agente):

```bash
python3 scripts/aps.py init --project-id MI-PROYECTO --approval solo --approver tu-login
```

Después, una vez por proyecto: `docs/07-operations/repository-setup.md` (protección de rama, etiqueta `human-approved`, pre-commit, sandbox). Sin la protección de rama, la puerta de aprobación es solo informativa.

## Día a día

```bash
claude                      # el hook de inicio muestra rama, tareas activas y PROGRESS › Ahora
/iniciar                    # una vez: contexto y preguntas bloqueantes
/especificar calendario     # spec EARS → la apruebas tú (front matter)
/planificar SPEC-001        # plan técnico → lo apruebas tú
/desglosar SPEC-001         # tareas en backlog; tú pasas a ready las que estén listas
/implementar TASK-003       # una tarea, en su rama, con evidencia
/revisar TASK-003           # revisores independientes según el riesgo
/traspaso                   # deja todo listo para la siguiente sesión
```

Tú: apruebas specs y planes, pasas tareas a `ready` (con `approvals`), revisas la PR, pones `human-approved` (modo solo) o apruebas la revisión (modo team) y marcas `done`.

## Comandos de `aps`

| Comando | Para qué |
|---|---|
| `validate [--strict]` | Esquemas y reglas (definición de ready/done, requisitos aprobados, inyección, ciclos) |
| `verify` | `validate` + build, lint y tests de `ai-project.json → verify.commands` |
| `status [--write]` | Resumen; con `--write` regenera el tablero de `PROGRESS.md` |
| `show TASK-###` | Tarea delimitada como datos, con estado de dependencias |
| `new-spec`, `new-task`, `next-id` | Crear specs y tareas con IDs correctos |
| `trace`, `export` | Matriz de trazabilidad; backlog JSON y CSV a prueba de fórmulas |
| `gate --base <ref>` | Cambios que exigen aprobación humana (lo usa CI) |
| `metrics` | Aceptación a la primera, retrabajo, días de ready a done |
| `migrate-v1` | Adapta tareas de la v1 |
| `init` | Configuración inicial (solo personas) |

Requisitos: Python 3.9+ sin paquetes externos (usa `jsonschema` si está instalado) y git. Los hooks necesitan `python3` en el PATH.

## Estructura

```text
.
├── AGENTS.md · CLAUDE.md · SECURITY.md · PROGRESS.md · DECISIONS.md · CHANGELOG.md
├── ai-project.json            # clave, aprobación, rutas protegidas, secretos, tests, riesgo, verify
├── .claude/                   # settings (permisos + hooks), hooks/, agents/, skills/
├── .github/                   # governance.yml, CODEOWNERS, plantillas, dependabot
├── docs/                      # contexto de proyecto 00–07, INDEX.md, WORKFLOW.md
├── specs/                     # una carpeta por funcionalidad (spec, plan, tareas) + _template
├── schemas/                   # task, epics, frontmatter, config
├── scripts/                   # aps.py, apslib/, ci/, tests/
├── evals/                     # escenarios dorados y runner
└── examples/rafal-running/    # ejemplo validado en CI
```

## Seguridad

Lee `SECURITY.md`: modelo de capas, qué no puede hacer un agente, contenido no confiable, sandbox recomendado, modo mantenimiento (`APS_MAINTENANCE=1 claude`) y limitaciones conocidas.

## Mantener la plantilla

Cambios a la plantilla en `.template/` (no se copian a los proyectos): `CHANGELOG.md`, `DECISIONS.md` y `MAINTAINING.md`. Antes de publicar una versión: tests del sistema, `evals/run_evals.py --selftest` y, si cambiaste reglas o skills, `--live`.
