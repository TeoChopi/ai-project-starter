# Backlog

Las tareas JSON son la única fuente del backlog; no mantengas copias manuales en Markdown.

- Épicas: `docs/06-delivery/epics.json` (esquema `schemas/epics.schema.json`).
- Tareas transversales (infraestructura, chores): `docs/06-delivery/tasks/`.
- Tareas de una funcionalidad: `specs/NNN-slug/tasks/`.
- Esquema de tarea: `schemas/task.schema.json`. Plantilla: `tasks/TASK-000-template.json`.

## Comandos

```bash
python3 scripts/aps.py new-task --epic EP-001 --title "…" [--spec SPEC-001]   # nace en backlog
python3 scripts/aps.py validate          # esquemas, reglas, definición de ready/done, inyección
python3 scripts/aps.py status --write    # tablero en PROGRESS.md
python3 scripts/aps.py trace             # build/traceability.md (requisito → tarea → evidencia)
python3 scripts/aps.py export            # build/backlog.json y build/backlog.csv (CSV a prueba de fórmulas)
```

## Quién escribe qué

| Campo | Agente | Persona |
|---|---|---|
| Crear tarea en `backlog`/`needs_definition` | Sí (planner) | Sí |
| Pasar a `ready` y a `done`, `approvals` | No 🔒 | Sí |
| Alcance de una tarea aprobada (criterios, pruebas, `allowed_scope`, `locked_paths`) | No 🔒 | Sí |
| `status` entre estados de trabajo, `evidence`, `branch`, `pr`, `notes` | Sí | Sí |

La definición de ready y de done está en `docs/WORKFLOW.md` y la comprueba `aps validate`.
