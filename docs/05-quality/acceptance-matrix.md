# Matriz de trazabilidad y aceptación

No se escribe a mano. Se genera a partir de los requisitos y las tareas:

```bash
python3 scripts/aps.py trace
```

El resultado, `build/traceability.md`, muestra cada requisito con sus tareas, criterios y evidencia, y avisa de los requisitos aprobados que no tienen ninguna tarea. Si uno no se va a cubrir en el MVP, explica por qué en `docs/02-product/scope-and-release-plan.md`.
