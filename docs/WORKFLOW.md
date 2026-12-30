# Flujo de trabajo

Dos niveles. El **proyecto** se define una vez, de forma ligera, y fija el marco. Cada **funcionalidad** recorre su propio ciclo corto spec → plan → tareas → implementación → revisión. Así nunca hace falta especificar todo el producto antes de escribir código, y la spec se corrige cuando la implementación descubre algo.

```mermaid
flowchart TB
  subgraph Proyecto["Proyecto (una vez, ligero)"]
    direction LR
    A["/iniciar"] --> B["/producto"] --> C["/diseno"] --> D["/arquitectura"]
  end
  subgraph Definir["Por funcionalidad (repetible)"]
    direction LR
    E["/especificar"] --> F{{Spec<br/>aprobada}} --> G["/planificar"] --> H{{Plan<br/>aprobado}} --> I["/desglosar"]
  end
  subgraph Construir["Por tarea"]
    direction LR
    J{{Tarea<br/>a ready}} --> K["/implementar"] --> L[CI] --> M["/revisar"] --> N{{done}}
    K -. hallazgo .-> Z(["vuelve a /especificar"])
  end
  X["/explorar (spike)"] -. aprende .-> Definir
  Proyecto --> Definir --> Construir
```

Los hexágonos son puertas humanas. Ningún agente puede cruzarlas: lo impiden los hooks y la puerta de CI.

## Nivel proyecto

| Paso | Skill / subagente | Produce | Puerta humana |
|---|---|---|---|
| 0. Inicio | `/iniciar` | Resumen validable, preguntas bloqueantes, supuestos | Contexto y prioridades confirmados |
| 1. Producto | `/producto` → product-analyst | PRD, NFR, reglas de negocio, alcance del MVP, épicas | PRD `approved` |
| 2. Diseño base | `/diseno` → ux-designer | Design system, navegación global, accesibilidad | Documentos `approved` |
| 3. Arquitectura base | `/arquitectura` → architect | Arquitectura, módulos, datos, ADR, estrategia de pruebas, modelo de amenazas | Arquitectura `approved` |

Mantenlo corto: lo que sea de una sola funcionalidad va en su spec, no aquí.

## Ramas y PR

`main` está protegida: todo entra por PR. Cada fase trabaja en su rama:

| Trabajo | Rama | Qué lleva la PR | Quién la fusiona |
|---|---|---|---|
| `/iniciar` y `/producto` | `docs/producto` | Descubrimiento, PRD, NFR, reglas, épicas | Persona, tras aprobar con `aps approve` |
| `/diseno` | `docs/diseno` | Design system, pantallas, `.pen` | Persona |
| `/arquitectura` | `docs/arquitectura` | Arquitectura, ADR, pruebas, amenazas | Persona |
| `/especificar` → `/planificar` → `/desglosar` | `spec/NNN-slug` | Spec, plan y tareas (una sola PR) | Persona, tras aprobar spec, plan y tareas `ready` |
| `/implementar` → `/revisar` | `task/TASK-###` | Código, tests, evidencia y la tarea en `done` | Persona |
| `/explorar` | `spike/<slug>` | No se fusiona; el informe va a la spec | — |

Fusiona la PR de una fase antes de empezar la siguiente: las fases leen lo aprobado en `main`.

## Nivel funcionalidad

| Paso | Skill / subagente | Produce | Puerta humana |
|---|---|---|---|
| Especificar | `/especificar` → product-analyst | `specs/NNN-slug/spec.md`: requisitos EARS, criterios Dado/Cuando/Entonces, estados, preguntas | Spec `approved` |
| Planificar | `/planificar` → architect | `plan.md`: diseño, contratos, datos, pruebas por criterio, riesgos, ADR si aplica | Plan `approved` |
| Desglosar | `/desglosar` → planner | Tareas JSON en `backlog`/`needs_definition`, con tareas de tests de aceptación primero | Cada tarea a `ready` con `aps.py approve TASK-###` |
| Refinar | `/refinar TASK-###` | Lista de problemas y redacción propuesta | — |
| Implementar | `/implementar TASK-###` → developer | Código, tests, evidencia; tarea en `automated_validation` y PR en borrador | — |
| Validar | CI (`governance.yml` y `product.yml`), en esa PR | Validación, secretos, trazabilidad; compilación y tests del producto con `aps verify` | Checks verdes |
| Revisar | `/revisar TASK-###` → qa, code-reviewer, security-reviewer según riesgo | Veredictos en `evidence`; tarea en `human_review` y PR lista para revisar | Persona revisa la PR y marca `done` |

### Exploración (`/explorar`)

Para despejar una incógnita técnica o de producto. Tiempo acotado, en una rama `spike/…` o worktree, sin pasar por `ready`. Entrega un informe (`specs/NNN-slug/research.md` o `docs/01-discovery/`); el código del spike **no** se fusiona.

### Cuando la implementación descubre algo

El agente pasa la tarea a `blocked` y explica el hallazgo. La persona decide: corregir la spec (vuelve a `in_review`, se re-aprueba y se refinan las tareas afectadas) o aceptar el riesgo (`aps.py approve TASK-### --riesgo "condiciones"`). Si el alcance no cambia, la tarea vuelve a `in_progress`; si cambia, necesita otra aprobación. La spec nunca se queda desactualizada en silencio.

## Estados de una tarea

```text
backlog ─▶ needs_definition ─▶ ready* ─▶ in_progress ─▶ automated_validation ─▶ human_review ─▶ done*
   ▲              │                │           │                 │                   │
   └──────────────┴──── blocked ◀──┴───────────┴─────────────────┴───────────────────┘
```

`*` = solo una persona. Transiciones válidas en `scripts/apslib/transitions.py`. Cada cambio de estado va en su propio commit. Un agente no reabre una tarea `done`: propone un `bug` enlazado. Una persona puede reabrirla, y la PR lo muestra.

**Definición de ready** (la comprueba `aps validate`): requisitos existentes y aprobados, spec aprobada si la hay, dependencias en `done`, criterios verificables, plan de pruebas, `allowed_scope` concreto, sin inyección de instrucciones y `approvals` con `gate: ready`.

**Definición de done**: evidencia PASS para cada criterio (FAIL, si la tarea es de tests: el rojo es lo que entrega), revisiones del nivel de riesgo, documentación actualizada y `approvals` con `gate: done`.

## Riesgo y profundidad de revisión

| Riesgo | Cuándo | Revisiones obligatorias |
|---|---|---|
| low | Cambios locales sin datos personales ni contratos | code-reviewer |
| medium | Lógica de negocio, UI con estados, persistencia local | code-reviewer + qa |
| high | Datos personales, autenticación, permisos, pagos, migraciones, contratos públicos | + security-reviewer |
| critical | Seguridad o dinero en producción, borrado de datos | + revisión humana línea a línea, que se registra al cerrarla: `aps.py approve TASK-### --comprobado "…"` |

Configurable en `ai-project.json → risk_policy`. El riesgo lo propone el planner y lo confirma la persona al pasar la tarea a `ready`.

## Paralelismo

Solo en paralelo tareas sin dependencias entre sí y con `affected_components` disjuntos. Cada una en su worktree:

```bash
git worktree add ../$(basename "$PWD")-TASK-012 -b task/TASK-012
```

## Política de cambios

1. Cambia el documento aprobado (vuelve a `in_review`) y registra el motivo en `DECISIONS.md`.
2. Re-aprobación humana.
3. `aps trace` para ver tareas y pruebas afectadas; refínalas.
4. Revisa el impacto en arquitectura, datos, seguridad y entregas.

## Qué significa aprobar

Front matter de documentos: `status: approved`, `approved_by`, `approved_at` y, si existe, `approval_ref` (URL de la PR). Tareas: entrada en `approvals` con `gate`, `by`, `at` y `ref`, que escribe `python3 scripts/aps.py approve` (solo personas; comprueba la tarea antes de guardar). Al pasar a `ready` guarda también `scope_sha256`, la huella del alcance aprobado: si después cambia algo que no sea `status`, `evidence`, `branch`, `pr`, `notes` u `owner`, la tarea no avanza hasta que se aprueba otra vez. Si tiene `locked_paths`, guarda además `tests_sha256`: `approval-gate` avisa si esos tests no son los que había al aprobar. La prueba definitiva es la PR aprobada que contiene ese cambio (job `approval-gate`).
