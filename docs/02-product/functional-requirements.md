---
status: draft
version: 0.1
owner: ""
approved_by: ""
approved_at: ""
approval_ref: ""
---
# Requisitos funcionales

Requisitos **de producto o transversales**. Los de una funcionalidad concreta van en su `specs/NNN-slug/spec.md`. Los IDs son globales: `python3 scripts/aps.py next-id FR`.

Cada requisito es atómico, verificable y trazable, y se redacta con un patrón EARS:

- **Ubicuo**: El `<sistema>` deberá `<respuesta>`.
- **Evento**: Cuando `<disparador>`, el `<sistema>` deberá `<respuesta>`.
- **Estado**: Mientras `<estado>`, el `<sistema>` deberá `<respuesta>`.
- **No deseado**: Si `<condición>`, entonces el `<sistema>` deberá `<respuesta>`.
- **Opcional**: Donde `<característica>`, el `<sistema>` deberá `<respuesta>`.

La columna **Estado** (Propuesto → Aprobado) la cambia una persona; las tareas `ready` solo pueden citar requisitos aprobados.

| ID | Épica | Requisito | Justificación | Prioridad | Fuente | Estado |
|---|---|---|---|---|---|---|
| FR-001 | EP-001 | Cuando [...], el sistema deberá [...] | [...] | Must | [...] | Propuesto |

## Detalle de requisitos complejos

### FR-001 — [Título]

- Descripción:
- Actor:
- Disparador:
- Precondiciones:
- Flujo principal:
- Flujos alternativos:
- Errores:
- Datos implicados:
- Permisos:
- Criterios de aceptación:
- Dependencias:
- Estado: propuesto / aprobado / retirado
