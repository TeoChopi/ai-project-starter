# 7. Referencia rápida

[⬅ Proyectos que ya existen](06-proyectos-existentes.md) · [Índice](README.md) · [Siguiente: Ver las tareas en Trello ➡](08-tablero.md)

Todo lo que necesitas consultar a menudo, en tablas. Si algo de aquí no lo entiendes, el capítulo que lo explica está enlazado.

---

## 7.1 Los comandos del agente (skills)

```mermaid
flowchart TD
    subgraph P["Una vez, al empezar el proyecto"]
        direction LR
        i["/iniciar"] --> pr["/producto"] --> di["/diseno"] --> ar["/arquitectura"]
    end
    subgraph F["Por cada funcionalidad"]
        direction LR
        es["/especificar"] --> pl["/planificar"] --> de["/desglosar"] --> re["/refinar"] --> im["/implementar"] --> rv["/revisar"]
    end
    subgraph C["Cuando haga falta"]
        direction LR
        ex["/explorar"] ~~~ tr["/traspaso"] ~~~ pp["/preparar-release"]
    end
    P --> F
    F ~~~ C

    classDef cmd fill:#dcfce7,stroke:#15803d,color:#0f172a
    class i,pr,di,ar,es,pl,de,re,im,rv,ex,tr,pp cmd
```

| Comando | Cuándo usarlo | Qué produce | 🚦 Tu puerta después |
|---|---|---|---|
| `/iniciar` | Al empezar, o si el contexto cambia mucho | Resumen del proyecto, preguntas y supuestos | Confirmas el contexto |
| `/producto` | Tras `/iniciar` | PRD, requisitos no funcionales, reglas de negocio, épicas | Apruebas el PRD y las épicas |
| `/diseno` | Si hay interfaz | Design system, navegación, accesibilidad; pantallas en un `.pen` si usas Pencil | Apruebas los documentos |
| `/arquitectura` | Antes de la primera funcionalidad | Arquitectura, módulos, datos, ADR, estrategia de pruebas, amenazas | Apruebas la arquitectura |
| `/especificar <funcionalidad>` | Al empezar cada funcionalidad | `specs/NNN-slug/spec.md` con requisitos y criterios | Apruebas la spec y sus requisitos |
| `/planificar` | Con la spec aprobada | `plan.md`: diseño técnico y pruebas por criterio | Apruebas el plan |
| `/desglosar` | Con el plan aprobado | Tareas JSON en `backlog`, tests primero | Pasas cada tarea a `ready` |
| `/refinar TASK-###` | Antes de pasar una tarea a `ready` | Lista de problemas y redacción mejorada | Decides si pasa a `ready` |
| `/implementar TASK-###` | Con la tarea en `ready` | Código, tests y evidencia; tarea en `automated_validation` y PR en borrador | — |
| `/revisar TASK-###` | Tras implementar | Veredictos de los revisores; tarea en `human_review` y PR lista para revisar | Revisas la PR, marcas `done` y fusionas |
| `/explorar <pregunta>` | Ante una duda técnica o de producto | Informe en una rama `spike/…` (su código no se fusiona) | Decides qué hacer con la recomendación |
| `/traspaso` | **Siempre** antes de cerrar | `PROGRESS.md` y `DECISIONS.md` al día, commit | Compruebas **Ahora** |
| `/preparar-release <versión> <entorno>` | Antes de publicar | Veredicto `READY` / `NOT_READY` y notas de versión | Publicas tú |

Más detalle: [tutorial](03-tutorial.md) y [día a día](04-dia-a-dia.md).

---

## 7.2 Los comandos `aps`

Se ejecutan en la terminal, desde la carpeta del proyecto: `python3 scripts/aps.py <comando>`.

| Comando | Para qué | Ejemplo |
|---|---|---|
| `validate` | Comprobar tareas, specs y documentos | `aps.py validate` · `--strict` (los avisos cuentan como errores) |
| `verify` | `validate` + tus comandos de build y tests. Es lo que ejecuta el check `product` | `aps.py verify` |
| `status` | Resumen de tareas; `--write` actualiza el tablero de `PROGRESS.md` | `aps.py status --write` |
| `board` | En qué columna del tablero externo sale cada tarea ([capítulo 8](08-tablero.md)). No envía nada | `aps.py board` |
| `show` | Ver una tarea entera | `aps.py show TASK-002` |
| `next-id` | El siguiente ID libre | `aps.py next-id TASK` → `TASK-003` |
| `new-spec` | Crear la carpeta de una spec (el número lo pone solo) | `aps.py new-spec detalle --title "Detalle de actividad" --epic EP-001` → `specs/002-detalle/` |
| `new-task` | Crear una tarea en `backlog` | `aps.py new-task --epic EP-001 --spec SPEC-002 --title "…"` |
| `trace` | Tabla requisito → tareas → evidencia (`build/traceability.md`) | `aps.py trace` |
| `export` | Backlog en JSON y CSV (`build/`) | `aps.py export` |
| `gate` | Qué cambios de una rama necesitan aprobación humana | `aps.py gate --base main` |
| `metrics` | Tareas terminadas, aceptación a la primera, retrabajo | `aps.py metrics` |
| `links` | Enlaces rotos en la documentación | `aps.py links` |
| `doctor` | Revisar herramientas, proyecto y protección en GitHub | `aps.py doctor` |
| `approve` | 🧑 Solo personas: aprobar tareas, specs, documentos, requisitos o épicas; hace commit y push | `aps.py approve TASK-002` · `aps.py approve SPEC-001` |
| `approvers` | 🧑 Solo personas: añadir o quitar aprobadores, o cambiar el modo | `aps.py approvers add luis` · `aps.py approvers mode team` |
| `github` | 🧑 Solo personas: crear la etiqueta, proteger la rama principal y, si usas tablero, el sitio de su token | `aps.py github` (muestra el plan) · `--apply` |
| `init` | 🧑 Solo personas: configura el proyecto (lo lanza Copier) | — |
| `migrate-v1` | Adaptar tareas de la versión 1 de la plantilla | `aps.py migrate-v1` |

---

## 7.3 Los estados de una tarea

| Estado | Significa | Lo pone | Puede pasar a |
|---|---|---|---|
| `backlog` | Existe, pero no está lista | 🤖 / 🧑 | `needs_definition`, `ready`, `blocked` |
| `needs_definition` | Le falta información | 🤖 / 🧑 | `backlog`, `ready`, `blocked` |
| `ready` | Lista para programar | 🧑 **solo tú** | `in_progress`, `needs_definition`, `backlog`, `blocked` |
| `in_progress` | El agente está trabajando | 🤖 | `automated_validation`, `ready`, `needs_definition`, `blocked` |
| `automated_validation` | Hecha; pasando comprobaciones | 🤖 | `human_review`, `in_progress`, `blocked` |
| `human_review` | Revisada por agentes; esperando tu PR | 🤖 | `done`, `in_progress`, `blocked` |
| `done` | Terminada y aprobada | 🧑 **solo tú** | `in_progress`, solo tú; lo habitual es crear una tarea `bug` enlazada |
| `blocked` | Necesita una decisión | 🤖 / 🧑 | `backlog`, `needs_definition`, `ready`, `in_progress` |

Cada cambio de estado va en su propio commit: `approval-gate` los lee uno a uno. Si falta un estado de trabajo, te pide la etiqueta. Si el salto evita tu aprobación (`ready` o `done`), la PR no se puede aprobar (capítulo 5, apartado 5.3).

El diagrama, en el [capítulo 1](01-conceptos.md#15-la-vida-de-una-tarea).

---

## 7.4 Quién puede hacer qué

| Acción | 🤖 Agente | 🧑 Tú |
|---|:---:|:---:|
| Leer, analizar y proponer | ✅ | ✅ |
| Escribir specs, planes, código y tests | ✅ (en su tarea) | ✅ |
| Aprobar tareas, specs y documentos (`aps.py approve`) | ❌ | ✅ |
| Cambiar aprobadores o la protección de GitHub (`aps.py approvers`, `aps.py github`) | ❌ | ✅ |
| Cambiar el alcance de una tarea aprobada | ❌ | ✅ |
| Cambiar tests de aceptación bloqueados | ❌ | ✅ |
| Editar guardarraíles (`AGENTS.md`, `CLAUDE.md`, `.claude/`, `scripts/`, `ai-project.json`…) | ❌ (salvo modo mantenimiento) | ✅ |
| Subir a una rama de tarea | Con tu permiso | ✅ |
| Subir a `main`, forzar un push | ❌ | ❌ (lo impide el ruleset: todo entra por PR) |
| Añadir una dependencia | Propone; instala con tu permiso | ✅ |
| Leer secretos (`.env`, claves) | ❌ | ✅ |
| Aprobar o fusionar PR, poner etiquetas | ❌ | ✅ |
| Publicar o desplegar | ❌ | ✅ |

---

## 7.5 Cómo se aprueba cada cosa

Todo se aprueba con `python3 scripts/aps.py approve`, en tu terminal y **en la rama de la PR**. El comando escribe la aprobación, valida, hace commit y lo sube. Después pones la etiqueta (o pides la revisión) y fusionas.

| Qué | Comando | Qué cambia |
|---|---|---|
| Un documento | `aps.py approve docs/02-product/prd.md` | Cabecera: `status: approved`, `approved_by`, `approved_at`, `approval_ref` |
| Una spec y sus requisitos | `aps.py approve SPEC-001` | La cabecera de `spec.md` y los requisitos `Propuesto` → `Aprobado` |
| Un requisito suelto | `aps.py approve FR-003` | Su fila: Estado → `Aprobado` |
| Una épica | `aps.py approve EP-001` | `epics.json`: `"status": "approved"` |
| Una tarea lista | `aps.py approve TASK-001` (en `backlog`, `needs_definition` o `blocked`) | `ready` + `approvals` con `gate: ready` y la huella del alcance (`scope_sha256`) |
| Una tarea terminada | `aps.py approve TASK-001` (en `human_review`) | `done` + `approvals` con `gate: done`, la PR y la huella de la evidencia (`evidence_sha256`) |
| Una tarea terminada de riesgo `critical` | `aps.py approve TASK-001 --comprobado "qué has mirado"` | Lo anterior + una evidencia `manual_check` con tu nombre |
| Un riesgo aceptado | `aps.py approve TASK-001 --riesgo "condiciones"` | `approvals` con `gate: risk_accepted` |
| La PR (modo solo) | Etiqueta `human-approved` en GitHub | Después del último commit |
| La PR (modo equipo) | **Review changes → Approve** de otra persona | Sobre el último commit |

Puedes aprobar varias cosas a la vez: `aps.py approve SPEC-001 specs/001-calendario/plan.md TASK-001`.

---

## 7.6 Ramas

| Trabajo | Rama | Se fusiona cuando |
|---|---|---|
| `/iniciar`, `/producto` | `docs/producto` | Apruebas el PRD y las épicas |
| `/diseno` | `docs/diseno` | Apruebas el diseño |
| `/arquitectura` | `docs/arquitectura` | Apruebas la arquitectura |
| `/especificar` → `/planificar` → `/desglosar` | `spec/NNN-slug` | Apruebas spec, plan y tareas `ready` |
| `/implementar` → `/revisar` | `task/TASK-###` | Apruebas la tarea (`done`) |
| `/explorar` | `spike/<slug>` | Nunca: el informe pasa a la spec |

Fusiona cada fase antes de empezar la siguiente.

---

## 7.7 Riesgo y revisiones

| Riesgo | Ejemplos | Revisores que lanza `/revisar` |
|---|---|---|
| `low` | Cambios locales, sin datos personales ni contratos | code-reviewer |
| `medium` | Lógica de negocio, pantallas con estados, datos guardados en el dispositivo | code-reviewer + qa |
| `high` | Datos personales, login, permisos, pagos, migraciones, APIs públicas | code-reviewer + qa + security-reviewer |
| `critical` | Seguridad o dinero en producción, borrado de datos | Los tres + tu revisión línea a línea: al cerrarla escribes qué has mirado (`--comprobado`) |

Se configura en `ai-project.json → risk_policy`.

---

## 7.8 Tipos de evidencia

| `type` | Qué es | `ref` |
|---|---|---|
| `test_report` | Informe de tests | Fichero en `evidence/TASK-###/` |
| `coverage` | Informe de cobertura | Fichero en `evidence/TASK-###/` |
| `screenshot` | Captura de pantalla | Fichero en `evidence/TASK-###/` |
| `ci_run` | Ejecución de CI | URL de la ejecución en tu repositorio: `https://github.com/…/actions/runs/…` |
| `review` | Veredicto de un revisor | Rama o PR revisada |
| `manual_check` | Comprobación a mano | Pasos y resultado, en `summary` |
| `other` | Cualquier otra cosa | Lo que corresponda |

Campos obligatorios: `type`, `ref` y `summary`. Para que cuente para un criterio: `ac_ids` (por ejemplo, `["AC-001"]`) y `verdict` (`PASS`, `FAIL`, `APPROVE`, `REQUEST_CHANGES`…).

⚠️ **Los veredictos los escribe el agente**, también los de los revisores. El sistema comprueba que la evidencia existe y es de tu repositorio, no que diga la verdad: abre la que te importe antes de cerrar la tarea. Una vez cerrada, su evidencia ya no se cambia.

---

## 7.9 Dónde está cada cosa

```mermaid
flowchart TD
    subgraph W["📝 El trabajo · lo hacéis el agente y tú"]
        direction LR
        d["docs/<br/>el proyecto"] ~~~ s["specs/<br/>las funcionalidades"] ~~~ e["evidence/<br/>las pruebas"] ~~~ m["PROGRESS.md<br/>DECISIONS.md<br/>la memoria"]
    end
    subgraph K["🔒 Las reglas · solo las cambias tú"]
        direction LR
        a["AGENTS.md<br/>CLAUDE.md<br/>reglas del agente"] ~~~ c["ai-project.json<br/>configuración"] ~~~ h[".claude/ · scripts/<br/>hooks y validador"]
    end
    W ~~~ K

    classDef f fill:#f1f5f9,stroke:#64748b,color:#0f172a
    classDef lock fill:#fee2e2,stroke:#b91c1c,color:#0f172a
    class d,s,e,m f
    class a,c,h lock
```

| Busco… | Está en |
|---|---|
| Qué se está haciendo ahora | `PROGRESS.md` → **Ahora** y **Tablero** |
| Por qué se decidió algo | `DECISIONS.md` |
| Qué documento leer para cada cosa | `docs/INDEX.md` |
| El flujo completo, versión técnica | `docs/WORKFLOW.md` |
| La spec, el plan y las tareas de una funcionalidad | `specs/NNN-slug/` |
| Tareas que no son de ninguna funcionalidad | `docs/06-delivery/tasks/` |
| Las pruebas de una tarea | `evidence/TASK-###/` |
| Documentos, capturas y bocetos de partida | `docs/00-context/material/` |
| Los diseños de Pencil | `docs/03-design/*.pen` |
| Preguntas sin responder | `docs/01-discovery/open-questions.md` |
| Cómo se compila y se prueba, quién aprueba | `ai-project.json` |
| Qué protege el sistema y sus límites | `SECURITY.md` |
| Cómo configurar GitHub | `docs/07-operations/repository-setup.md` |
| Informes generados (trazabilidad, CSV) | `build/` (no se sube a GitHub) |

---

## 7.10 Vocabulario

Los términos básicos (spec, requisito EARS, criterio de aceptación, tarea, evidencia, puerta…) están en el [capítulo 1](01-conceptos.md#14-vocabulario-básico). Algunos más que aparecen en el día a día:

| Término | Significa |
|---|---|
| Guardarraíl | Una regla que el sistema **impone** (con hooks, permisos o CI), no solo pide |
| Hook | Un pequeño programa que Claude Code ejecuta antes de cada acción del agente y que puede bloquearla |
| Ruleset | La protección de la rama `main` en GitHub: nada entra sin PR y checks en verde |
| `locked_paths` | Tests de aceptación que el agente no puede tocar mientras implementa |
| `allowed_scope` | Las carpetas que el agente puede cambiar en una tarea |
| Spike | Un experimento acotado para resolver una duda; su código no se fusiona |
| Traspaso | Lo que deja escrito una sesión para que la siguiente sepa dónde seguir |
| Slopsquatting | Registrar paquetes con nombres que los modelos de IA se inventan, para colar código malicioso |

---

[⬅ Proyectos que ya existen](06-proyectos-existentes.md) · [Índice](README.md) · [Siguiente: Ver las tareas en Trello ➡](08-tablero.md)
