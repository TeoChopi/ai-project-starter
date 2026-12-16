# Specs por funcionalidad

Cada funcionalidad vive en su carpeta `specs/NNN-slug/`:

```text
specs/001-calendario/
├── spec.md       # qué y por qué: requisitos EARS, criterios, estados, preguntas (lo aprueba una persona)
├── plan.md       # cómo: diseño, contratos, datos, pruebas por criterio, riesgos (lo aprueba una persona)
├── research.md   # opcional: resultados de /explorar
└── tasks/        # TASK-###.json de esta funcionalidad
```

Crear una: `python3 scripts/aps.py new-spec calendario --title "Calendario de actividades" --epic EP-001` y después `/especificar`.

Reglas:

- El número de carpeta y el `id` del front matter coinciden (`001` ↔ `SPEC-001`).
- Los IDs de requisito son globales del proyecto: pide el siguiente libre con `python3 scripts/aps.py next-id FR`.
- Una spec aprobada no se edita sin volver antes a `status: in_review` (lo impone el hook).
- `specs/_template/` es la plantilla; las carpetas que empiezan por `_` no se validan.
