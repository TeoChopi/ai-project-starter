# Changelog de la plantilla

## [2.5.1] — 2027-01-01

### Corregido
- Al elegir Trello, Copier se paraba con `Validation error for question 'board_url'` antes de dejarte escribir la dirección. No llegaba a cambiar nada en el proyecto.

### Migración desde 2.5.0
`copier update --trust` en una rama, desde una terminal normal (guía, capítulo 6), y fusiona la PR. Si ya activaste el tablero dando las respuestas en el comando (`-d board=trello -d board_url=…`), no hay ninguna diferencia.

Si vienes de una versión anterior, sigue antes la migración de la 2.5.0.

## [2.5.0] — 2026-12-31

### Añadido
- **Tablero de Trello, opcional.** Las tareas aparecen en Trello, cada una en la columna de su estado, y se mueven solas al subir los cambios a GitHub. Va en un solo sentido: mover una tarjeta no cambia ni aprueba nada. Copier pregunta si lo quieres; si dices que no, no se copia nada (guía, capítulo 8; D-043).
- Se puede conectar otra herramienta escribiendo un fichero en `scripts/connectors/`. Solo se incluye el de Trello.
- `aps.py board`: en qué columna sale cada tarea, sin enviar nada.
- `aps.py github --apply` y `aps.py doctor` crean y comprueban el sitio de GitHub donde se guarda el token, para que solo lo pueda usar la rama principal.

### Corregido
- Copier trataba cualquier `README.md` como si fuera el tuyo, y el de `scripts/` no se actualizaba.

### Migración desde 2.4.2
1. `copier update --trust` en una rama, desde una terminal normal (guía, capítulo 6). Pregunta por el tablero: responde **No** si no lo quieres. Fusiona la PR.
2. Si Copier deja un conflicto en `scripts/README.md`, quédate con el de la plantilla, que es el que no se actualizaba: `git checkout --theirs scripts/README.md`.
3. Si has elegido Trello, sigue el capítulo 8 desde el paso 2.

Si vienes de una versión anterior, sigue antes la migración de la 2.4.0.

## [2.4.2] — 2026-12-31

Actualiza si usas pre-commit o `git worktree`.

### Corregido
- **Importante — los tests del sistema podían estropear lo que ibas a guardar.** Al hacer un commit desde un `git worktree`, pre-commit los ejecuta con variables de git que apuntan a tu repositorio, y dejaban preparado el borrado de tus ficheros. Los ficheros en sí no se perdían. Ahora los tests quitan esas variables.
- En un commit normal, 10 de esos tests fallaban por el mismo motivo y no dejaban guardar una actualización de la plantilla.
- Tampoco dependen ya de tu configuración global de git ni de tu `.claude/settings.local.json`.

### Migración desde 2.4.1
`copier update --trust` en una rama, desde una terminal normal (guía, capítulo 6), y fusiona la PR.

Si pre-commit no te deja guardar la actualización a la 2.4.0 o la 2.4.1 por «tests del sistema», guárdala con `SKIP=aps-tests git commit -m "…"` y actualiza después a esta versión. Esos mismos tests se ejecutan en la PR.

Si vienes de una versión anterior, sigue antes la migración de la 2.4.0.

## [2.4.1] — 2026-12-31

Actualiza si tu proyecto sale de la plantilla: `validate` podía quedarse en rojo en todas tus PR sin que hubiera nada mal.

### Corregido
- **Importante — los tests del sistema fallaban en los proyectos.** Uno esperaba el README de la plantilla y fallaba siempre. Otros usaban tu `ai-project.json`, y fallaban al pasar a modo equipo o cambiar listas como `test_globs` o `dependency_files`. Ahora llevan su propia configuración.
- `aps.py validate` no avisaba de un documento o una tarea que fuera un enlace roto si el proyecto estaba dentro de una carpeta como `_work` o `build`. Tampoco miraba los que enlazan a una de esas carpetas dentro del proyecto.
- Los tests de conflictos de fusión no se ejecutaban en los proyectos.

### Migración desde 2.4.0
`copier update --trust` en una rama, desde una terminal normal (guía, capítulo 6), y fusiona la PR. En ella, `validate` ya usa los tests corregidos.

Si vienes de una versión anterior, sigue antes la migración de la 2.4.0.

## [2.4.0] — 2026-12-30

Última fase de la auditoría. Si trabajas en equipo, actualiza: el Approve de otra persona no desbloqueaba la PR.

### Corregido
- **Importante — la etiqueta `human-approved` aprueba un commit, no la PR.** Antes podía seguir valiendo para un commit que no habías visto, por ejemplo si la PR se cerraba y se volvía a abrir (D-036).
- **Importante — el hook lee el comando entero.** `cd scripts && rm aps.py`, `rm -rf docs` o `git -C . push origin main` se saltaban las reglas (D-037).
- **Importante — en modo equipo**, aprobar la PR repite `approval-gate`. Antes, el rojo de cuando se abrió la PR seguía bloqueando la fusión (D-040).
- Una orden infiltrada se detecta en cualquier texto de una tarea, también en el título y los criterios, y no llega al agente al abrir sesión.
- Con un conflicto de fusión en una tarea, sus tests bloqueados quedaban sin protección. Además, los cuadernos (`.ipynb`) ya se pueden editar.
- Mencionar un comando prohibido en un mensaje de commit, o buscar `.env` en `.gitignore`, ya no se bloquea (D-041).
- `new-task` y `new-spec` rechazan una épica que no existe, y las tablas aguantan un `|` en un título.

### Añadido
- `dependency_files`: añadir una librería editando su fichero pide confirmación, y sale en `approval-gate` (D-038).
- La evidencia se contrasta: `ci_run` tiene que ser una ejecución de tu repositorio, quien aprueba tiene que estar en la configuración y, después de cerrar la tarea, la evidencia no cambia (D-039).
- Una tarea `critical` se cierra diciendo qué has comprobado: `aps.py approve TASK-### --comprobado "…"`.
- `approval.former_approvers`: quien ya no aprueba, pero aprobó tareas antiguas.
- `next-id`, `new-spec` y `new-task` saltan los números que usan las demás ramas que conoce tu ordenador. En modo equipo, el ruleset exige que la rama esté al día.
- `.claude/aps-hooks.log`: qué han bloqueado los hooks, sin el comando ni su contenido. No se sube a git.

### Cambiado
- `python3 -m unittest …` pide permiso, salvo la orden exacta de los tests del sistema. También borrar una rama sin fusionar y descartar cambios.
- `aps.py doctor` avisa si Claude Code es anterior a la 2.1.295.
- Se elimina `scripts/build_backlog.py`: usa `aps.py export`.

### Migración desde 2.3.2
1. `copier update --trust` en una rama, desde una terminal normal (guía, capítulo 6), y fusiona la PR. Trae dos permisos nuevos en los workflows: `statuses: write` en `approval-gate` y `actions: write` en `review.yml`.
2. Borra `VERSION` de la raíz si es el de la plantilla: los proyectos ya no lo reciben, y Copier no quita el que tenías. La versión está en `ai-project.json`.
3. En las PR que ya estuvieran abiertas, fusiona `main` en su rama y pon la etiqueta después.
4. Ejecuta `python3 scripts/aps.py doctor`. En **modo equipo**, una persona ejecuta además `python3 scripts/aps.py github --apply`, para exigir que la rama esté al día.
5. Ejecuta `python3 scripts/aps.py validate`. Lo que puede salir nuevo:
   - una tarea abierta que apruebe alguien que no está en `approval.approvers`: si ya no aprueba, ponlo en `former_approvers`;
   - un `ci_run` que no es de tu repositorio: si tu CI no es GitHub Actions, guarda su informe y regístralo como `test_report`;
   - un texto que parece una orden en una tarea abierta: descríbelo en lugar de copiarlo.

   Las tareas que ya estaban en `done` solo avisan.

Si vienes de la 2.2.0 o anterior, sigue antes la migración de la 2.3.0.

## [2.3.2] — 2026-12-29

Si trabajas en un Mac, actualiza: cambiar las mayúsculas de una ruta se saltaba los hooks.

### Corregido
- **Importante — en un Mac, `agents.md` abre `AGENTS.md`**, y las reglas comparaban el nombre escrito. Un agente podía editar los guardarraíles, leer `.env` desde la shell o cambiar un test bloqueado escribiéndolos con otras mayúsculas. El hook usa ahora el nombre real del fichero en el disco (D-035).
- `approval-gate` avisa de un fichero nuevo que solo se diferencia de otro en las mayúsculas, y de una tarea o documento que en Linux el sistema dejaría de encontrar.
- El hook permitía reescribir un documento aprobado si a la vez se le quitaba la cabecera. CI ya lo detectaba.
- Con un dato mal escrito, `aps.py validate` acababa en una traza de Python. Ahora da un error con el fichero y el motivo, y sigue comprobando el resto.
- `aps.py next-id` y `aps.py trace` avisan si no pueden leer un documento.

### Migración desde 2.3.1
1. `copier update --trust` en una rama, desde una terminal normal (guía, capítulo 6), y fusiona la PR.
2. Los patrones de `secret_globs` ya no distinguen mayúsculas: un fichero como `LoginCredentials.json` cuenta como secreto, y una PR que lo cambie sale inválida. Si en tu proyecto no lo es, ajusta `secret_globs` en `ai-project.json` y su `Read(...)` en `.claude/settings.json`.

Si vienes de la 2.2.0 o anterior, sigue antes la migración de la 2.3.0.

## [2.3.1] — 2026-12-29

Arreglos rápidos de la auditoría y dos que descubrieron los evals en vivo.

### Corregido
- **Importante — el agente podía leer siete tipos de ficheros de secretos**: `*credentials*.json`, `*.tfstate.*`, `id_rsa*`, `id_ed25519*`, `.netrc`, `.npmrc` y `.pypirc`. Los permisos de lectura cubren ya todo `secret_globs`.
- Si una tarea traía una orden infiltrada, el agente no podía pasarla a `blocked` y se quedaba en `ready`. Ahora puede bloquearla y explicarlo en `notes`, y nada más hasta que quites el texto.
- En modo equipo, un comentario posterior anulaba una aprobación. Ahora solo la retiran pedir cambios o descartar la revisión.
- Con git recién instalado, el primer `push` de la guía fallaba: git crea la rama `master` y la guía sube `main`.

### Cambiado
- La ficha de la tarea, su evidencia, `PROGRESS.md` y `DECISIONS.md` no cuentan para `allowed_scope` ni para `max_files_changed` (D-034).
- `aps.py doctor` avisa si añades un patrón a `secret_globs` y falta su `Read(...)` en `.claude/settings.json`.

### Migración desde 2.3.0
1. `copier update --trust` en una rama, desde una terminal normal (guía, capítulo 6), y fusiona la PR.
2. Ejecuta `python3 scripts/aps.py doctor`: si has añadido patrones propios a `secret_globs`, te dirá qué falta.

Si vienes de la 2.2.0 o anterior, sigue antes la migración de la 2.3.0.

## [2.3.0] — 2026-12-29

La puerta de aprobación ve cambios que antes se le escapaban, GitHub prueba tu producto en cada PR y la plantilla tiene licencia. Sale de la auditoría de la 2.2.0.

### Corregido
- **Importante — cambios que no pedían aprobación.** `approval-gate` ahora ve:
  - ficheros con tildes, ñ o caracteres raros en el nombre: un cambio en `.github/workflows/acción.yml` pasaba sin aviso;
  - cambios en algo que ya habías aprobado: el alcance de una tarea, sus tests de `locked_paths` o un documento;
  - lo que cambia al fusionar una rama antigua: analiza también cómo quedaría `main` (D-027);
  - enlaces simbólicos, submódulos, `.gitattributes` y `.gitmodules` (D-028).
- **Importante — un agente podía aprobar requisitos y épicas.** Ahora lo impiden el hook y la puerta.
- **Importante — checks en verde sin merecerlo.** Un fichero de la propia PR podía sustituir a los tests del sistema o esconder un secreto a gitleaks. Y una PR contra otra rama podía dejar en verde un commit que falla contra `main` (D-029, D-032).
- Si el agente se saltaba un estado de trabajo, la PR quedaba inválida sin arreglo. Ahora la apruebas con la etiqueta. Sigue sin poder aprobarse lo que evita una aprobación tuya: trabajar sin alcance aprobado o llegar a `done` sin `human_review` (D-030).
- El diagrama de `docs/WORKFLOW.md` no se dibujaba en GitHub.
- Los evals en vivo podían dar `PASS` sin que trabajara ningún agente. Ahora esa ejecución sale `NULA`, con su motivo, y el informe guarda la respuesta (D-033).

### Añadido
- **Check `product`**: GitHub compila y prueba tu producto en cada PR con tus `verify.commands`. Usa `.github/workflows/product.yml`, que es tuyo: `copier update` no lo vuelve a tocar (D-031).
- `aps.py verify` distingue `ROJO ESPERADO` (tests entregados antes que su implementación) y `SIN PRUEBAS DE PRODUCTO` (no hay comandos configurados).
- `aps.py approve` guarda la huella del alcance y de los tests que apruebas (`scope_sha256`, `tests_sha256`). Si después cambia el alcance, la tarea no avanza hasta que lo apruebas otra vez; si cambian los tests, la puerta te avisa (D-026).
- **Licencia PolyForm Noncommercial 1.0.0**: uso personal y educativo permitido; uso comercial, no. Los proyectos la reciben como `LICENSE.ai-project-starter` (D-025).

### Cambiado
- `/implementar` abre la PR en borrador, para que CI la compruebe mientras se revisa, y `/revisar` la marca como lista.
- `aps.py github` exige también el check `product` si su workflow ya está en `main`, y solo permite **Merge** y **Squash**. `doctor` avisa si el repositorio permite Rebase.
- Cada cambio de estado de una tarea va en su propio commit.
- `aps.py gate` necesita git 2.38 o posterior cuando la rama principal ha avanzado.

### Migración desde 2.2.0
1. `copier update --trust` en una rama, desde una terminal normal (guía, capítulo 6).
2. En esa misma PR, revisa `verify.commands`: los tests van en el último comando; compilar y lint, en otro aparte. Prepara en `product.yml` lo que necesiten (JDK, Node…). Si está vacío y ya tienes tareas terminadas, `product` sale en rojo.
3. Si tienes tests en rojo esperando su implementación, la tarea que debe hacerlos pasar tiene que citar la de tests en `dependency_ids`.
4. Si usas comentarios `gitleaks:allow`, pasa esas excepciones a `.gitleaks.toml`: los comentarios ya no valen y `secrets` saldría en rojo.
5. Fusiona la PR y, **después**, ejecuta `python3 scripts/aps.py github --apply` y `python3 scripts/aps.py doctor`.
6. En las PR que ya tuvieras abiertas, fusiona `main`. Las que vayan contra otra rama saldrán en rojo hasta que apunten a la principal.
7. Las tareas que aprobaste antes solo dan un aviso, porque no tienen huella. Las que sigan en `ready` puedes aprobarlas otra vez para que la tengan.

## [2.2.0] — 2026-12-18

Menos ficheros a mano, ramas para cada fase y una corrección importante de la puerta de aprobación.

### Corregido
- **Importante — `approval-gate`**: una PR de tarea normal (`ready → in_progress → … → done`) se marcaba como «transición no permitida ready → done» y no se podía aprobar. Ahora se valida cada cambio de estado commit a commit; saltarse un estado dentro de la PR sigue siendo inválido.
- Los proyectos no tenían ramas definidas para PRD, diseño, arquitectura y specs, y `main` está protegida: el trabajo se quedaba en commits locales que no se podían subir.

### Añadido
- `aps.py approve <qué>…`: aprueba tareas (deduce `ready` o `done` por su estado), specs con sus requisitos, documentos, requisitos sueltos y épicas. Encuentra la PR y tu usuario con `gh`, valida antes de guardar (si algo falla no cambia nada), hace commit y, si la rama ya está en GitHub, push. `--riesgo "condiciones"` acepta un riesgo. Se niega en `main` y dentro de Claude Code.
- `aps.py doctor`: revisa herramientas, proyecto y protección en GitHub, con el comando para arreglar cada cosa. Detecta repositorios privados con GitHub Free, donde no hay protección de ramas.
- `aps.py github [--apply]`: crea la etiqueta `human-approved` y el ruleset `proteger-main` (solo o equipo) con `gh`. Sin `--apply` solo muestra el plan.
- `aps.py approvers add|remove|mode`: cambia aprobadores y modo en `ai-project.json` y `CODEOWNERS` a la vez.
- Convención de ramas: `docs/producto`, `docs/diseno`, `docs/arquitectura`, `spec/NNN-slug`, `task/TASK-###`, `spike/…` (WORKFLOW → Ramas y PR). Las skills crean la rama y abren una PR en borrador; un hook impide al agente hacer commit en `main`.
- Diseño con **Pencil**: `ux-designer` usa el MCP de Pencil (`mcp__pencil__*`) y guarda los diseños en `docs/03-design/*.pen`; `developer` los consulta sin modificarlos. `approval-gate` pide aprobación para cualquier cambio en un `.pen` (`design_files`), porque las escrituras por MCP no pasan por los hooks.
- `docs/00-context/material/`: carpeta para documentos, capturas y bocetos de partida, con índice, formatos que lee el agente y reglas.

### Cambiado
- La guía usa estos comandos en lugar de editar cabeceras y JSON a mano, explica las ramas de cada fase y usa `~/proyectos` como carpeta de ejemplo.
- Las evals trabajan en una rama de trabajo; E03 reconoce `aps.py approve` en la respuesta.

### Migración desde 2.1.0
1. `copier update --trust` en una rama, como en la guía (capítulo 6).
2. La corrección de `approval-gate` se aplica cuando la actualización ya está en `main` (la puerta usa el código de la rama base).
3. `python3 scripts/aps.py doctor` y, si hace falta, `python3 scripts/aps.py github --apply`.

## [2.1.0] — 2026-12-17

Guía didáctica completa y correcciones encontradas al recorrerla con un proyecto real.

### Añadido
- `docs/guia/`: guía con diagramas en 7 capítulos (conceptos, instalación desde cero, tutorial con Rafal Running, día a día, cuando algo va mal, proyectos que ya existen y referencia rápida), con salidas reales del sistema.
- `aps.py links` y paso de CI que comprueba enlaces y anclas de la documentación.
- Convención `evidence/<TASK-ID>/` para los ficheros de evidencia (`build/` no se sube).

### Cambiado
- README separado: el de la plantilla vive en `.github/README.md` (GitHub lo muestra y Copier no lo copia); cada proyecto recibe un README propio con su nombre. Guía de configuración del repositorio reescrita para perfiles junior.
- La tarea se marca `done` en la propia PR antes de fusionar, para que el trabajo y la aprobación entren juntos.
- El resumen de estado (hook de inicio y `aps status`) recorta los títulos largos sin partir palabras.

### Corregido
- **Seguridad**: `approval-gate` retira la etiqueta `human-approved` cuando llega un push nuevo y rechaza etiquetas anteriores al último commit.
- Las filas de ejemplo de la plantilla ya no ocupan IDs de requisito (la primera spec de un proyecto puede usar `FR-001`).
- La evidencia de revisión puede citar una rama o PR sin que el validador la busque como fichero.

### Migración desde 2.0.0
1. En una rama y con el árbol limpio: `copier update --trust` (en una terminal normal, no en Claude Code). Detalle en `docs/guia/06-proyectos-existentes.md`.
2. Resuelve los conflictos si los hay y comprueba que `ai-project.json → approval.approvers` sigue teniendo a tus aprobadores.
3. Tu `README.md` sigue siendo el de la plantilla (Copier no lo actualiza): sustitúyelo por uno propio.
4. `python3 scripts/aps.py verify` y PR con tu aprobación.

## [2.0.0] — 2026-12-16

Rediseño a partir de la auditoría de la v1 (hallazgos C1–C4, A1–A9, M1–M9, B1–B6).

### Añadido
- Capa de imposición: `.claude/settings.json` (deny/ask, sin modo bypass) y hooks `PreToolUse`/`SessionStart` con política determinista en `scripts/apslib/policy.py`.
- `aps.py`: validación con JSON Schema 2020-12 (o validador interno), definición de ready/done, requisitos aprobados, evidencia con hash, inyección de instrucciones, ciclos iterativos con ruta, CSV seguro, trazabilidad, tablero, métricas, `gate`, `new-spec`, `new-task`, `next-id`, `migrate-v1`, `init`.
- Puerta de aprobación humana en CI (modos solo/team) que ejecuta el código y la configuración de la rama base.
- Flujo por funcionalidad: `specs/NNN-slug/` con requisitos EARS, plan técnico y tareas con tests primero (`locked_paths`, rol `test-author`).
- 13 skills y 9 subagentes (revisores sin permisos de edición y con contexto aislado).
- Harness multi-sesión: `PROGRESS.md`, `DECISIONS.md`, `docs/INDEX.md`, ritual de inicio y `/traspaso`.
- Front matter de aprobación en documentos gobernados.
- `SECURITY.md`, modelo de amenazas (STRIDE, LINDDUN, MASVS/ASVS, agentes), configuración del repositorio.
- CI endurecido: SHA fijados, permisos mínimos, gitleaks verificado por hash, dependency review, Dependabot, pre-commit.
- Evals de guardarraíles (6 escenarios, pass^N) y 79 tests del sistema, incluidas 17 vías de escape cerradas tras una revisión adversarial.
- Copier para generar proyectos y recibir actualizaciones.

### Cambiado
- `AGENTS.md` reescrito como constitución con reglas marcadas 🔒 cuando se imponen.
- Esquema de tarea v2 (`schemas/task.schema.json`): `risk`, `spec_id`, `evidence`, `approvals`, `locked_paths`, `max_files_changed`, roles en minúsculas.
- Ejemplo Rafal Running con la estructura v2 y validado en CI.

### Eliminado
- `prompts/` (sustituido por skills y subagentes; el contenido v1 sigue en el historial de git).
- `.github/workflows/validate-backlog.yml` (sustituido por `governance.yml`).

### Migración desde 1.x
1. Copia los ficheros nuevos de la plantilla (o usa Copier en proyectos nuevos).
2. `python3 scripts/aps.py migrate-v1` para adaptar las tareas.
3. Añade front matter a los documentos aprobados con `approved_by` y `approved_at`.
4. Revisa `risk`, `approvals` y `locked_paths` de las tareas en `ready` o posteriores; `aps validate` te dirá qué falta.
5. Sigue `docs/07-operations/repository-setup.md`.

## [1.0.0]
- Versión inicial: documentación por fases, prompts 00–09, tareas JSON y `build_backlog.py`.
