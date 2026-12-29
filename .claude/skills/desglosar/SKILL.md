---
name: desglosar
description: Convierte una spec y su plan aprobados en tareas JSON (tests de aceptación primero), validadas y trazadas. Las tareas nacen en backlog.
argument-hint: "<SPEC-###>"
disable-model-invocation: true
---

0. Trabaja en la rama `spec/NNN-slug` de la spec.
1. Comprueba que spec y plan de $ARGUMENTS están `approved`.
2. Delega en **planner** la creación de tareas con `python3 scripts/aps.py new-task …`, siguiendo el desglose del plan: tareas `test` (agent_role `test-author`) primero; una por cada tarea de implementación, que cita esos tests en `locked_paths` y depende de ella.
3. `python3 scripts/aps.py validate` y `python3 scripts/aps.py trace`.
4. Commit y push. Entrega a la persona la tabla de tareas y explica qué tiene que revisar para pasar cada una a `ready`: alcance, riesgo y criterios. Las aprueba en su terminal, en esta rama, con `python3 scripts/aps.py approve TASK-### TASK-###`, y después fusiona la PR de la spec. Ese paso es suyo: tú no lo ejecutes.
