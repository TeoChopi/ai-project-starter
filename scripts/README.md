# Scripts

## Validar y exportar el backlog

Desde la raíz del repositorio:

```bash
python3 scripts/build_backlog.py
```

Valida estructura básica, IDs, épicas, dependencias y ciclos. Genera `build/backlog.json` y `build/backlog.csv`.

El script no sustituye a un validador completo de JSON Schema ni comprueba la verdad funcional de los criterios. Para una integración real con un gestor de tareas, añade un adaptador específico y gestiona tokens fuera del repositorio.
