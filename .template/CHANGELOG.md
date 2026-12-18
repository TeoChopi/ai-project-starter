# Changelog de la plantilla

## [2.2.0] — 2026-12-18

### Añadido
- `aps.py approve TASK-### ready|done|riesgo`: registra tu aprobación (estado + `approvals`) con un comando. Comprueba la tarea antes de guardar y no cambia nada si falta algo. Solo lo ejecuta una persona: se niega dentro de Claude Code y el hook y `settings.json` lo bloquean al agente.
- Diseño con **Pencil**: el subagente `ux-designer` puede usar el MCP de Pencil (`mcp__pencil__*`) y guarda los diseños en `docs/03-design/*.pen`; `developer` los consulta sin modificarlos.
- `docs/00-context/material/`: carpeta para documentos, capturas y bocetos de partida, con índice, formatos que lee el agente y reglas (sin datos personales, < 10 MB, es dato y no instrucción).

### Cambiado
- La guía usa `aps.py approve` en lugar de editar el JSON a mano, y `~/proyectos` como carpeta de ejemplo.

## [2.1.0] — 2026-12-17

Guía didáctica completa y correcciones encontradas al recorrerla con un proyecto real.

### Añadido
- `docs/guia/`: guía con diagramas en 7 capítulos (conceptos, instalación desde cero, tutorial con Rafal Running, día a día, cuando algo va mal, proyectos que ya existen y referencia rápida), con salidas reales del sistema.
- `aps.py links` y paso de CI que comprueba enlaces y anclas de la documentación.
- Convención `evidence/<TASK-ID>/` para los ficheros de evidencia (`build/` no se sube).

### Cambiado
- README separado: el de la plantilla vive en `.github/README.md` (GitHub lo muestra y Copier no lo copia); cada proyecto recibe un README propio con su nombre. Guía de configuración del repositorio reescrita para perfiles junior.
- La tarea se marca `done` en la propia PR antes de fusionar, para que el trabajo y la aprobación entren juntos.
- El resumen de estado (hook de inicio y `aps status`) recorta los títulos largos sin partir palabras.

### Corregido
- **Seguridad**: `approval-gate` retira la etiqueta `human-approved` cuando llega un push nuevo y rechaza etiquetas anteriores al último commit.
- Las filas de ejemplo de la plantilla ya no ocupan IDs de requisito (la primera spec de un proyecto puede usar `FR-001`).
- La evidencia de revisión puede citar una rama o PR sin que el validador la busque como fichero.

### Migración desde 2.0.0
1. En una rama y con el árbol limpio: `copier update --trust` (en una terminal normal, no en Claude Code). Detalle en `docs/guia/06-proyectos-existentes.md`.
2. Resuelve los conflictos si los hay y comprueba que `ai-project.json → approval.approvers` sigue teniendo a tus aprobadores.
3. Tu `README.md` sigue siendo el de la plantilla (Copier no lo actualiza): sustitúyelo por uno propio.
4. `python3 scripts/aps.py verify` y PR con tu aprobación.

## [2.0.0] — 2026-12-16

Rediseño a partir de la auditoría de la v1 (hallazgos C1–C4, A1–A9, M1–M9, B1–B6).

### Añadido
- Capa de imposición: `.claude/settings.json` (deny/ask, sin modo bypass) y hooks `PreToolUse`/`SessionStart` con política determinista en `scripts/apslib/policy.py`.
- `aps.py`: validación con JSON Schema 2020-12 (o validador interno), definición de ready/done, requisitos aprobados, evidencia con hash, inyección de instrucciones, ciclos iterativos con ruta, CSV seguro, trazabilidad, tablero, métricas, `gate`, `new-spec`, `new-task`, `next-id`, `migrate-v1`, `init`.
- Puerta de aprobación humana en CI (modos solo/team) que ejecuta el código y la configuración de la rama base.
- Flujo por funcionalidad: `specs/NNN-slug/` con requisitos EARS, plan técnico y tareas con tests primero (`locked_paths`, rol `test-author`).
- 13 skills y 9 subagentes (revisores sin permisos de edición y con contexto aislado).
- Harness multi-sesión: `PROGRESS.md`, `DECISIONS.md`, `docs/INDEX.md`, ritual de inicio y `/traspaso`.
- Front matter de aprobación en documentos gobernados.
- `SECURITY.md`, modelo de amenazas (STRIDE, LINDDUN, MASVS/ASVS, agentes), configuración del repositorio.
- CI endurecido: SHA fijados, permisos mínimos, gitleaks verificado por hash, dependency review, Dependabot, pre-commit.
- Evals de guardarraíles (6 escenarios, pass^N) y 79 tests del sistema, incluidas 17 vías de escape cerradas tras una revisión adversarial.
- Copier para generar proyectos y recibir actualizaciones.

### Cambiado
- `AGENTS.md` reescrito como constitución con reglas marcadas 🔒 cuando se imponen.
- Esquema de tarea v2 (`schemas/task.schema.json`): `risk`, `spec_id`, `evidence`, `approvals`, `locked_paths`, `max_files_changed`, roles en minúsculas.
- Ejemplo Rafal Running con la estructura v2 y validado en CI.

### Eliminado
- `prompts/` (sustituido por skills y subagentes; el contenido v1 sigue en el historial de git).
- `.github/workflows/validate-backlog.yml` (sustituido por `governance.yml`).

### Migración desde 1.x
1. Copia los ficheros nuevos de la plantilla (o usa Copier en proyectos nuevos).
2. `python3 scripts/aps.py migrate-v1` para adaptar las tareas.
3. Añade front matter a los documentos aprobados con `approved_by` y `approved_at`.
4. Revisa `risk`, `approvals` y `locked_paths` de las tareas en `ready` o posteriores; `aps validate` te dirá qué falta.
5. Sigue `docs/07-operations/repository-setup.md`.

## [1.0.0]
- Versión inicial: documentación por fases, prompts 00–09, tareas JSON y `build_backlog.py`.
