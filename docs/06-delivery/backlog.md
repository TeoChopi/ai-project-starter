# Backlog

Los archivos JSON de `tasks/` son el registro individual de tareas. `epics.json` contiene las épicas. No mantengas una segunda copia manual de las tareas en este Markdown.

## Épicas

Edita `epics.json` para crear o actualizar épicas.

## Tareas

Crea un archivo JSON por tarea en `tasks/`, siguiendo `task.schema.json` y `tasks/TASK-000-template.json`.

## Validación y exportación

Desde la raíz del repositorio:

```bash
python3 scripts/build_backlog.py
```

El script verifica campos básicos, IDs únicos, referencias a épicas, dependencias existentes y ciclos. Después genera `build/backlog.json` y `build/backlog.csv`.

## Condición de entrada a `ready`

Una tarea solo puede estar `ready` si:

- el objetivo y el alcance están claros;
- los requisitos relacionados existen;
- las dependencias están resueltas o no existen;
- los criterios de aceptación son verificables;
- hay un plan de pruebas;
- no requiere una decisión pendiente que la bloquee.
