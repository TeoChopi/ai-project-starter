# Flujo de trabajo del proyecto

Este flujo define qué produce cada fase, quién lo revisa y qué condición permite avanzar.

| Fase | Responsable IA principal | Entradas | Salidas | Puerta de aprobación |
|---|---|---|---|---|
| 0. Inicio | Facilitador / Product Analyst | Brief, objetivos, restricciones | Preguntas y mapa inicial | Responsable confirma contexto y prioridades. |
| 1. Descubrimiento | Product Analyst | Contexto y respuestas | Personas, journeys, riesgos, preguntas | Se validan usuarios y problemas. |
| 2. Producto | Product Analyst | Descubrimiento | PRD, requisitos, reglas, MVP | Se aprueba alcance y criterios. |
| 3. Diseño | UX/UI Designer | PRD aprobado | Flujos, inventario de pantallas, wireframes | Se valida experiencia y estados. |
| 4. Arquitectura | Software Architect | Producto y diseño aprobados | Arquitectura, datos, API, ADR, pruebas | Se aprueban decisiones técnicas. |
| 5. Planificación | Technical Project Manager | Documentación aprobada | Épicas, tareas, dependencias, roadmap | Se revisa y valida el backlog. |
| 6. Ejecución | Developer Agent | Una tarea `ready` | Código, pruebas, informe | Revisión técnica/humana. |
| 7. QA | QA Agent | Build y criterios | Evidencia y defectos | Se acepta o devuelve la tarea. |
| 8. Entrega | Release Agent / equipo | Tareas aceptadas | Release notes, despliegue, runbook | Aprobación de publicación. |

## Reglas de transición

- No se empieza la arquitectura definitiva mientras el alcance del MVP siga sin aprobar.
- No se genera un backlog ejecutable desde requisitos ambiguos sin marcarlos como pendientes.
- Una tarea solo pasa a `ready` cuando tiene alcance, dependencias resueltas, criterios verificables y un plan de validación.
- No se ejecutan en paralelo tareas que escriban sobre los mismos componentes o contratos incompatibles sin coordinación explícita.
- La persona responsable conserva la autoridad sobre decisiones de producto, presupuesto, seguridad y publicación.

## Qué significa aprobar

Una aprobación debe registrar quién o qué rol la dio, la fecha, la versión o commit revisado y cualquier condición. Se puede anotar en el propio documento bajo `Estado: aprobado` o en el historial de decisiones.

## Ciclo de una tarea

`backlog → needs_definition → ready → in_progress → automated_validation → human_review → done`

Una tarea puede pasar a `blocked` desde cualquier estado activo. Tras resolver el bloqueo, vuelve al estado que corresponda; no se marca como terminada por el mero hecho de desbloquearla.

## Política de cambios

Cuando un requisito cambia:

1. Actualizar el documento de producto afectado.
2. Registrar el motivo y la aprobación.
3. Identificar tareas y pruebas afectadas.
4. Actualizar el backlog.
5. Revisar impacto en arquitectura, datos, seguridad y entregas.
