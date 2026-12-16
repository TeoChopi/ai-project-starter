# Changelog de la plantilla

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

### Añadido (guía)
- `docs/guia/`: guía didáctica con diagramas (conceptos, instalación desde cero y tutorial completo con Rafal Running) y salidas reales.
- `aps.py links` y paso de CI que comprueba enlaces y anclas de la documentación.
- Convención `evidence/<TASK-ID>/` para los ficheros de evidencia.

### Corregido (guía)
- Las filas de ejemplo de la plantilla ya no ocupan IDs de requisito (la primera spec de un proyecto puede usar `FR-001`).
- La evidencia de revisión puede citar una rama o PR sin que el validador la busque como fichero.

### Cambiado
- README separado: el de la plantilla vive en `.github/README.md` (GitHub lo muestra y Copier no lo copia); cada proyecto recibe un README propio con su nombre, explicado paso a paso. Guía de configuración del repositorio reescrita para perfiles junior.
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
