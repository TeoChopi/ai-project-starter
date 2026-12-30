# {{PROJECT_ID}}

> Proyecto creado con la plantilla AI Project Starter (versión en `ai-project.json → template_version`). Este README es tuyo: cámbialo cuando el proyecto tome forma.

## Qué es este proyecto

_Describe en 2 o 3 frases qué problema resuelve, para quién y en qué plataformas. Mientras no lo tengas claro, `docs/00-context/project-brief.md` es el sitio para pensarlo._

---

> 📘 ¿Primera vez con este sistema? Empieza por la [guía paso a paso](docs/guia/README.md): conceptos, instalación y un tutorial completo.

## Antes de empezar: configuración pendiente

`python3 scripts/aps.py doctor` revisa todo esto y te dice qué falta. Los detalles están en el capítulo 2 de la guía.

- [ ] El proyecto está subido a GitHub y la ejecución **governance** de la pestaña **Actions** está en verde.
- [ ] La rama `main` está protegida y existe la etiqueta `human-approved`: `python3 scripts/aps.py github --apply` (el repositorio debe ser público o de un plan de pago).
- [ ] El grafo de dependencias está activado (**Settings → Advanced Security**).
- [ ] `ai-project.json → verify.commands` tiene los comandos reales del proyecto (compilar, lint, tests), y `.github/workflows/product.yml` instala lo que necesitan.

---

## Cómo se trabaja

Trabajas con Claude Code dentro de esta carpeta. El reparto es siempre el mismo: **el agente prepara, tú decides**.

```bash
claude
```

Al abrir la sesión, Claude Code te muestra en qué punto se quedó el trabajo: rama, tareas en curso y siguiente paso.

### 1. Una sola vez, al principio

| Escribe | Qué hace el agente | Qué haces tú |
|---|---|---|
| `/iniciar` | Resume la idea del proyecto y te hace las preguntas importantes. | Responder y corregir lo que no sea cierto. |
| `/producto` | Redacta qué hace el producto, qué entra en la primera versión y qué no. | Revisarlo y aprobarlo. |
| `/arquitectura` | Propone cómo construirlo y explica las alternativas descartadas. | Revisarla y aprobarla. |

### 2. Por cada funcionalidad nueva

| Escribe | Qué hace el agente | Qué haces tú |
|---|---|---|
| `/especificar calendario` | Escribe la spec: qué debe pasar exactamente y cómo se comprueba. | Aprobar la spec. |
| `/planificar SPEC-001` | Escribe el plan técnico. | Aprobar el plan. |
| `/desglosar SPEC-001` | Divide el plan en tareas pequeñas, con los tests primero. | Pasar a `ready` las tareas que estén listas. |
| `/implementar TASK-003` | Programa esa tarea, y solo esa, en su propia rama. | — |
| `/revisar TASK-003` | Otros agentes, que no han visto cómo se hizo, revisan el código, los tests y la seguridad. | Revisar la PR y aprobarla. |
| `/traspaso` | Deja apuntado dónde se quedó todo para la próxima sesión. | — |

### Cómo apruebas algo

Cada fase trabaja en su rama (`docs/producto`, `spec/001-calendario`, `task/TASK-003`…) y llega a `main` por PR. Tú apruebas **en esa rama**, desde tu terminal, con un comando que escribe la aprobación, valida, hace commit y lo sube:

- **Un documento:** `python3 scripts/aps.py approve docs/02-product/prd.md`
- **Una spec y sus requisitos:** `python3 scripts/aps.py approve SPEC-001`
- **Una tarea:** `python3 scripts/aps.py approve TASK-003`. Si está en `backlog`, pasa a `ready`; si está en revisión, a `done`.
- **Una PR:** revisa los cambios en GitHub. Si trabajas solo, ponle la etiqueta `human-approved`; si es un equipo, apruébala con una review. Si llega otro commit a la PR, la etiqueta se quita sola y hay que volver a revisar.

Estas aprobaciones solo las puede hacer una persona. Si se lo pides a un agente, te explicará que no puede.

---

## Comandos útiles

Se ejecutan desde la carpeta del proyecto, en una terminal normal o dentro de Claude Code.

| Comando | Para qué sirve |
|---|---|
| `python3 scripts/aps.py doctor` | Revisar que tu ordenador, el proyecto y GitHub están bien configurados. |
| `python3 scripts/aps.py status` | Ver cuántas tareas hay en cada estado y cuáles están en curso o bloqueadas. |
| `python3 scripts/aps.py validate` | Comprobar que tareas, requisitos y aprobaciones están bien escritos. |
| `python3 scripts/aps.py verify` | Lo anterior más compilar, lint y tests del proyecto. |
| `python3 scripts/aps.py show TASK-003` | Ver una tarea y el estado de sus dependencias. |
| `python3 scripts/aps.py trace` | Ver qué requisito cubre cada tarea y qué evidencia la respalda (en `build/traceability.md`). |

## Dónde está cada cosa

| Necesitas… | Mira en |
|---|---|
| Saber en qué punto está el trabajo | `PROGRESS.md` |
| Saber por qué se decidió algo | `DECISIONS.md` y `docs/04-architecture/adr/` |
| La descripción del producto | `docs/02-product/prd.md` |
| Una funcionalidad concreta | `specs/NNN-nombre/` (spec, plan y tareas) |
| Las reglas que siguen los agentes | `AGENTS.md` |
| Qué documento leer en cada momento | `docs/INDEX.md` |
| El flujo completo explicado | `docs/WORKFLOW.md` |
| Seguridad del proceso | `SECURITY.md` |

## Si un agente te dice que algo está bloqueado

Es el sistema funcionando. Los mensajes más habituales:

| Mensaje | Qué significa | Qué hacer |
|---|---|---|
| «es una aprobación humana» | El agente ha intentado aprobar algo. | Si estás de acuerdo, apruébalo tú. |
| «es una ruta protegida» | El agente ha intentado cambiar las reglas del sistema. | Si de verdad hay que cambiarlas, hazlo tú o lanza `APS_MAINTENANCE=1 claude`. |
| «está bloqueado por TASK-…» | El agente ha intentado modificar un test que ya aprobaste. | Si el test está mal, corrígelo tú y apruébalo de nuevo. |
| «Puerta de dependencias» | El agente quiere añadir una librería. | Comprueba que existe y es fiable antes de aceptar. |

## Recibir mejoras de la plantilla

```bash
git status            # debe estar limpio
copier update --trust
git diff              # revisa los cambios antes de hacer commit
```

Tu trabajo (documentos, tareas, `PROGRESS.md`, `DECISIONS.md` y este README) no se sobrescribe.

## Licencia

Este proyecto se creó con [AI Project Starter](https://github.com/TeoChopi/ai-project-starter), que solo se puede usar con fines **no comerciales**. Los ficheros de la plantilla siguen bajo [`LICENSE.ai-project-starter`](LICENSE.ai-project-starter): no lo borres. Si vas a vender lo que construyas, pide antes permiso a su autor.

Para tu propio código, elige la licencia que quieras y añádela en un fichero `LICENSE`.

<!-- Prueba de las Actions (30-dic-2026). No fusionar. -->
