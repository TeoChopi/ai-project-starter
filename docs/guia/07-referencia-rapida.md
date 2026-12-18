# 7. Referencia rápida

[⬅ Proyectos que ya existen](06-proyectos-existentes.md) · [Índice](README.md)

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
| `/implementar TASK-###` | Con la tarea en `ready` | Código, tests y evidencia; tarea en `automated_validation` | — |
| `/revisar TASK-###` | Tras implementar | Veredictos de los revisores; tarea en `human_review` y PR | Revisas la PR, marcas `done` y fusionas |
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
| `verify` | `validate` + tus comandos de build y tests | `aps.py verify` |
| `status` | Resumen de tareas; `--write` actualiza el tablero de `PROGRESS.md` | `aps.py status --write` |
| `show` | Ver una tarea entera | `aps.py show TASK-002` |
| `next-id` | El siguiente ID libre | `aps.py next-id TASK` → `TASK-003` |
| `new-spec` | Crear la carpeta de una spec (el número lo pone solo) | `aps.py new-spec detalle --title "Detalle de actividad" --epic EP-001` → `specs/002-detalle/` |
| `new-task` | Crear una tarea en `backlog` | `aps.py new-task --epic EP-001 --spec SPEC-002 --title "…"` |
| `trace` | Tabla requisito → tareas → evidencia (`build/traceability.md`) | `aps.py trace` |
| `export` | Backlog en JSON y CSV (`build/`) | `aps.py export` |
| `gate` | Qué cambios de una rama necesitan aprobación humana | `aps.py gate --base main` |
| `metrics` | Tareas terminadas, aceptación a la primera, retrabajo | `aps.py metrics` |
| `links` | Enlaces rotos en la documentación | `aps.py links` |
| `approve` | 🧑 Solo personas: aprobar una tarea (`ready`, `done` o `riesgo`) | `aps.py approve TASK-002 done --pr <URL>` |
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

El diagrama, en el [capítulo 1](01-conceptos.md#15-la-vida-de-una-tarea).

---

## 7.4 Quién puede hacer qué

| Acción | 🤖 Agente | 🧑 Tú |
|---|:---:|:---:|
| Leer, analizar y proponer | ✅ | ✅ |
| Escribir specs, planes, código y tests | ✅ (en su tarea) | ✅ |
| Pasar una tarea a `ready` o `done` (`aps.py approve`) | ❌ | ✅ |
| Aprobar documentos (`status: approved`) | ❌ | ✅ |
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

| Qué | Dónde | Cómo |
|---|---|---|
| Documento | Cabecera del `.md` | `status: approved`, `approved_by: "mi-usuario"`, `approved_at: "2026-12-16"` |
| Requisito | Tabla de la spec o de `docs/02-product/` | Columna **Estado** → `Aprobado` |
| Épica | `docs/06-delivery/epics.json` | `"status": "approved"` |
| Tarea lista | Terminal | `aps.py approve TASK-### ready` |
| Tarea terminada | Terminal, en la rama de la PR | `aps.py approve TASK-### done --pr <URL de la PR>` |
| Riesgo aceptado | Terminal | `aps.py approve TASK-### riesgo --conditions "…"` |
| PR (modo solo) | GitHub | Etiqueta `human-approved`, puesta después del último commit |
| PR (modo equipo) | GitHub | **Review changes → Approve** de otra persona, sobre el último commit |

---

## 7.6 Riesgo y revisiones

| Riesgo | Ejemplos | Revisores que lanza `/revisar` |
|---|---|---|
| `low` | Cambios locales, sin datos personales ni contratos | code-reviewer |
| `medium` | Lógica de negocio, pantallas con estados, datos guardados en el dispositivo | code-reviewer + qa |
| `high` | Datos personales, login, permisos, pagos, migraciones, APIs públicas | code-reviewer + qa + security-reviewer |
| `critical` | Seguridad o dinero en producción, borrado de datos | Los tres + tu revisión línea a línea |

Se configura en `ai-project.json → risk_policy`.

---

## 7.7 Tipos de evidencia

| `type` | Qué es | `ref` |
|---|---|---|
| `test_report` | Informe de tests | Fichero en `evidence/TASK-###/` |
| `coverage` | Informe de cobertura | Fichero en `evidence/TASK-###/` |
| `screenshot` | Captura de pantalla | Fichero en `evidence/TASK-###/` |
| `ci_run` | Ejecución de CI | URL `https://…` de la ejecución |
| `review` | Veredicto de un revisor | Rama o PR revisada |
| `manual_check` | Comprobación a mano | Pasos y resultado, en `summary` |
| `other` | Cualquier otra cosa | Lo que corresponda |

Campos obligatorios: `type`, `ref` y `summary`. Para que cuente para un criterio: `ac_ids` (por ejemplo, `["AC-001"]`) y `verdict` (`PASS`, `FAIL`, `APPROVE`, `REQUEST_CHANGES`…).

---

## 7.8 Dónde está cada cosa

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

## 7.9 Vocabulario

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

[⬅ Proyectos que ya existen](06-proyectos-existentes.md) · [Índice](README.md)
