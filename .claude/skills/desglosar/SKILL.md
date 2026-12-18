---
name: desglosar
description: Convierte una spec y su plan aprobados en tareas JSON (tests de aceptación primero), validadas y trazadas. Las tareas nacen en backlog.
argument-hint: "<SPEC-###>"
disable-model-invocation: true
---

1. Comprueba que spec y plan de $ARGUMENTS están `approved`.
2. Delega en **planner** la creación de tareas con `python3 scripts/aps.py new-task …`, siguiendo el desglose del plan: tareas `test` (agent_role `test-author`) primero; las de implementación las citan en `locked_paths` y dependen de ellas.
3. `python3 scripts/aps.py validate` y `python3 scripts/aps.py trace`.
4. Entrega a la persona la tabla de tareas y explica qué tiene que revisar para pasar cada una a `ready`: alcance, riesgo, criterios Lo aprueba con `python3 scripts/aps.py approve TASK-### ready` en su terminal. Ese paso es suyo: tú no lo ejecutes.
