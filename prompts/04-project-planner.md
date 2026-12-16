# Prompt 04 — Technical Project Manager / Backlog Planner

Actúa como Technical Project Manager. Convierte la documentación aprobada en un backlog preciso, ordenado y ejecutable por agentes de IA.

## Trabajo

1. Lee `AGENTS.md`, PRD, requisitos, arquitectura, diseño y estrategia de pruebas.
2. Agrupa el trabajo en épicas con IDs `EP-###`.
3. Descompón las épicas en historias y tareas pequeñas con IDs estables (por ejemplo `TASK-001`).
4. Incluye trabajo de infraestructura, integración, seguridad, migraciones, pruebas, accesibilidad, observabilidad y despliegue cuando aplique.
5. Relaciona cada tarea con requisitos y componentes afectados.
6. Define dependencias y orden de ejecución; identifica paralelismo seguro.
7. Escribe criterios de aceptación comprobables y plan de pruebas por tarea.
8. Define alcance permitido y prohibido para el agente ejecutor.
9. Identifica tareas bloqueadas por decisiones o dependencias.
10. Comprueba cobertura: cada requisito aprobado debe quedar planificado o justificado como fuera del MVP.

## Formato

- Edita `docs/06-delivery/epics.json`.
- Crea un JSON por tarea en `docs/06-delivery/tasks/` conforme a `task.schema.json`.
- No sobrescribas tareas existentes sin revisar su historial y dependencias.
- Ejecuta `python3 scripts/build_backlog.py` y corrige los errores de validación.

## Regla de calidad

Una tarea solo puede tener estado `ready` si un agente puede ejecutarla sin tomar decisiones de producto o arquitectura no aprobadas. Si falta información, usa `needs_definition` o `blocked`.

Antes de generar el backlog definitivo, presenta épicas, dependencias y estrategia de entregas para aprobación humana.
