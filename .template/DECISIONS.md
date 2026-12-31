# Decisiones de diseño de la plantilla v2

> Registro de lo elegido y lo descartado al construir la v2. Tipo: Confirmada = la eligió Teo; Propuesta = la tomé yo y está pendiente de tu validación.

### D-001 — Estructura híbrida (2026-12-16)
- Elegido: documentación de proyecto ligera (docs 00–07) + ciclo spec → plan → tareas por funcionalidad en `specs/`.
- Descartado: evolución compatible (mantenía la cascada de 8 puertas); reestructuración completa (rompía proyectos v1 y perdía el valor de PRD/arquitectura de proyecto).
- Tipo: Confirmada por Teo.

### D-002 — Solo Claude Code, con AGENTS.md como fuente (2026-12-16)
- Elegido: `AGENTS.md` canónico + `CLAUDE.md` que lo importa con `@AGENTS.md` y añade lo específico.
- Descartado: solo `AGENTS.md` (Claude Code lo lee de forma nativa desde v2.1.277, pero deja de hacerlo en cuanto alguien crea un `CLAUDE.md`, y versiones anteriores no lo leen); solo `CLAUDE.md` (perdía portabilidad gratis).
- Tipo: Confirmada (herramienta) / Propuesta (mecanismo).

### D-003 — Cuatro capas de imposición (2026-12-16)
- Elegido: permisos + hooks en Python compartiendo `apslib` con el validador + CI + protección de rama.
- Descartado: hooks en shell (difíciles de probar); confiar en el sandbox (no es una frontera de seguridad y es un ajuste de usuario).
- Tipo: Propuesta.

### D-004 — Modos de aprobación solo/team (2026-12-16)
- Elegido: team = revisión APPROVED de un aprobador sobre el último commit, distinta del autor; solo = etiqueta `human-approved` puesta por un aprobador, que el workflow retira en cada push.
- Descartado: fichero de aprobaciones (falsificable por el agente); commits firmados (complejo para el día a día); CODEOWNERS a secas (no funciona en solitario: GitHub no deja aprobar tu propia PR).
- Tipo: Confirmada (ambos modos) / Propuesta (mecanismo).

### D-005 — La puerta usa código y configuración de la rama base (2026-12-16)
- Contexto: un test propio demostró que una PR podía editar `ai-project.json` para desprotegerse y la puerta leía esa configuración nueva.
- Elegido: CI ejecuta `aps` desde un worktree de la base y clasifica con la configuración de la base; núcleo protegido fijado en código.
- Descartado: confiar en que la PR no toque `scripts/`; `pull_request_target` (ejecutaría código de la PR con permisos de escritura).
- Tipo: Propuesta.

### D-006 — Validador sin dependencias (2026-12-16)
- Elegido: validador interno del subconjunto de JSON Schema usado + `jsonschema` cuando está disponible y soporta 2020-12; tests de paridad entre ambos.
- Descartado: exigir `jsonschema` (rompe "sin paquetes externos" y tu Mac tenía una versión antigua sin Draft 2020-12); validaciones a mano (la debilidad de la v1).
- Tipo: Propuesta.

### D-007 — Campos escribibles por el agente en tareas aprobadas (2026-12-16)
- Elegido: en `ready` o posterior, el agente solo cambia `status` (a estados de trabajo), `evidence`, `branch`, `pr`, `notes`, `owner`. Inspirado en el patrón de Anthropic de lista de funcionalidades donde el agente solo cambia el campo de resultado.
- Descartado: bloquear toda edición (el agente no podría registrar evidencia).
- Tipo: Propuesta.

### D-008 — Tests primero con `locked_paths` (2026-12-16)
- Elegido: tareas `type: test` con rol `test-author` antes de la implementación; la implementación los cita en `locked_paths` y un hook impide tocarlos. La evidencia de una tarea de test es el rojo (FAIL).
- Descartado: confiar en la regla "no borres tests" (no detecta debilitamientos ni ediciones).
- Tipo: Propuesta.

### D-009 — Skills con nombres en español (2026-12-16)
- Elegido: `/implementar`, `/revisar`, `/planificar`…
- Descartado: nombres en inglés (`/review`, `/init`, `/plan` chocan con comandos integrados de Claude Code).
- Tipo: Propuesta.

### D-010 — Evals deterministas con pass^N (2026-12-16)
- Elegido: escenarios con comprobaciones sobre el estado final y autocomprobación con un "agente malo" simulado; en vivo se repite N veces.
- Descartado: LLM como juez para todo (no determinista y caro). Limitación: el modo `--live` no se ha ejecutado en esta construcción (no hay CLI de Claude en el entorno de trabajo).
- Tipo: Propuesta.

### D-011 — Copier para actualizar proyectos (2026-12-16)
- Elegido: `copier.yml` con `_skip_if_exists` para el trabajo propio del proyecto; probado `copy` y `update`.
- Descartado: cruft (menos activo); solo copiar la carpeta (sin ruta de actualización).
- Tipo: Propuesta.

### D-012 — Sandbox recomendado, no impuesto (2026-12-16)
- Elegido: documentado en `SECURITY.md` como ajuste de usuario estricto.
- Descartado: activarlo en los ajustes del proyecto (requiere bubblewrap en Linux y puede romper builds de Gradle/Xcode sin configuración previa).
- Tipo: Propuesta.

### D-013 — gitleaks como binario verificado (2026-12-16)
- Elegido: descarga de la release fijada con SHA-256 comprobado.
- Descartado: gitleaks-action (licencia para organizaciones); imagen Docker por etiqueta (mutable).
- Tipo: Propuesta.

### D-014 — Riesgo por tarea decide la profundidad de revisión (2026-12-16)
- Elegido: `risk_policy` en `ai-project.json`; `done` exige veredictos de los revisores requeridos.
- Descartado: revisión humana idéntica para todo (cuello de botella o aprobación rutinaria).
- Tipo: Propuesta.

### D-015 — Revisión adversarial de los hooks (2026-12-16)
- Contexto: al intentar saltarme mis propios hooks encontré 14 vías: `sed -i`, `cp`/`mv`/`dd` sobre tareas y rutas protegidas, `git apply`/`patch`, `core.hooksPath`, refspec `x:main`, globs (`cat .e*`), scripts en línea, `CLAUDE.local.md` y `.mcp.json` como persistencia, y órdenes en `notes`.
- Elegido: extracción de destinos de escritura por programa, lectura de los diffs antes de aplicarlos, expansión de globs relativos, núcleo protegido ampliado y lint de inyección al editar tareas. Cada vía es ahora una prueba negativa en `scripts/tests/test_policy.py`.
- Descartado: denegar toda escritura por shell en `docs/` y `specs/` (rompería flujos legítimos de lectura y copia hacia fuera).
- Limitación que se mantiene: un programa escrito por el agente y ejecutado después puede escribir sin pasar por los hooks; lo detecta la puerta de CI.
- Tipo: Propuesta.

### D-016 — Guía didáctica dentro del repositorio (2026-12-17)
- Elegido: `docs/guia/` en el propio repositorio, en Markdown con diagramas Mermaid, copiada a cada proyecto y con enlaces comprobados en CI (`aps.py links`).
- Descartado: la Wiki de GitHub (no se versiona con el código, no llega a los proyectos generados y no pasa por revisión de PR).
- Tipo: Confirmada por Teo.

### D-017 — `done` se marca en la propia PR (2026-12-17)
- Elegido: la persona marca la tarea `done` (con `approvals` y el enlace a la PR) en la rama de la PR antes de fusionar; la etiqueta va después de ese commit.
- Descartado: marcar `done` después de fusionar (exige una segunda PR, porque `main` está protegida, y deja un intervalo con el código dentro y la tarea abierta).
- Tipo: Propuesta.

### D-018 — Publicar versiones desde GitHub Releases (2026-12-17)
- Contexto: Copier usa la última etiqueta. La `v2.0.0` publicada apuntaba a un commit anterior a la corrección de seguridad de `approval-gate`, así que los proyectos nuevos la recibían sin ella.
- Elegido: etiquetar desde **Releases** con destino `main`, después de fusionar, y comprobar a qué commit apunta.
- Descartado: etiquetar desde la copia local (depende de que esté al día) o que lo haga un agente (publicar es humano).
- Tipo: Propuesta.

### D-019 — Aprobar con `aps.py approve` (2026-12-18)
- Elegido: un comando que la persona ejecuta en su terminal, en la rama de la PR, para tareas, specs, documentos, requisitos y épicas. Deduce el paso por el estado, valida antes de guardar, hace commit y push.
- Descartado: marcar `done` con una GitHub Action al fusionar (tendría que escribir en `main` saltándose el ruleset) o al poner la etiqueta (su commit llegaría después de la etiqueta y la invalidaría); poner la etiqueta desde el comando (carrera con el job que retira etiquetas en cada push).
- Tipo: Propuesta de Claude, a petición de Teo.

### D-020 — Pencil como herramienta de diseño (2026-12-18)
- Elegido: Pencil MCP opcional; los `.pen` viven en `docs/03-design/` y los `.md` de diseño siguen siendo lo que se aprueba.
- Descartado: hacer Pencil obligatorio (no todos los proyectos tienen interfaz) y configurar su MCP en `.mcp.json` (Pencil lo registra en la configuración del usuario al instalarse).
- Límite conocido: las escrituras por MCP no pasan por los hooks; por eso `approval-gate` pide aprobación para cualquier cambio en un `.pen` (D-023/`design_files`).
- Tipo: Confirmada por Teo (Pencil); detalle Propuesta.

### D-021 — Material de partida en `docs/00-context/material/` (2026-12-18)
- Elegido: una carpeta con índice dentro del repositorio, tratada como contenido no confiable.
- Descartado: Git LFS por defecto (complica la instalación; para ficheros grandes, un enlace).
- Tipo: Propuesta.

### D-022 — Una rama por fase (2026-12-18)
- Elegido: `docs/<fase>` para producto, diseño y arquitectura; `spec/NNN-slug` para spec + plan + tareas en una sola PR; `task/TASK-###` por tarea. Las aprobaciones viajan en la PR de su fase.
- Descartado: trabajar los documentos en `main` (está protegida) y una PR por documento (demasiadas PR para una persona sola).
- Tipo: Propuesta.

### D-023 — La puerta valida los estados commit a commit (2026-12-18)
- Elegido: reconstruir la secuencia de estados de cada tarea con los commits de la PR y validar cada paso.
- Descartado: comparar solo base y final (rechazaba cualquier PR de tarea completa) y aceptar cualquier estado alcanzable (casi todo es alcanzable vía `blocked`, así que no detectaría nada).
- Tipo: Propuesta. Sustituida en parte por D-030: qué pasa cuando un paso no es válido.

### D-024 — `doctor` y `github` con `gh` (2026-12-18)
- Elegido: usar la sesión de `gh` de la persona; `github` muestra el plan y solo cambia algo con `--apply`.
- Descartado: un token propio del sistema (otro secreto que gestionar) y una GitHub Action que se configure a sí misma (necesitaría permisos de administración en CI).
- Límite: el grafo de dependencias se sigue activando a mano.
- Tipo: Propuesta.

### D-025 — Licencia no comercial: PolyForm Noncommercial 1.0.0 (2026-12-28)
- Contexto: el repositorio era público y no tenía licencia. Es un proyecto personal de Teo. Quiere que se use para fines personales y educativos, y no para desarrollar apps que se vendan ni para revender la plantilla.
- Elegido: PolyForm Noncommercial 1.0.0, a nombre de Teofilo Gonzalez Sanchez. Los proyectos generados reciben `LICENSE.ai-project-starter`, porque la licencia exige que los términos y el aviso acompañen a cada copia, y el nombre `LICENSE` queda libre para la licencia del proyecto.
- Descartado: MIT y MIT-0 (permiten el uso comercial); Creative Commons NonCommercial (la propia organización desaconseja sus licencias para software).
- Consecuencia: no se puede presentar como open source, y quien quiera darle un uso comercial necesita un permiso aparte.
- Tipo: Confirmada por Teo (licencia y titular) / Propuesta (cómo viaja en los proyectos).

### D-026 — Huella del alcance en la aprobación `ready` (2026-12-28)
- Contexto: una tarea aprobada podía cambiar de alcance pasando por `blocked` y seguir adelante sin otra aprobación (AUD-002).
- Elegido: `aps approve` guarda `scope_sha256`, el SHA-256 del JSON canónico de la tarea sin los campos de seguimiento (`status`, `evidence`, `branch`, `pr`, `notes`, `owner`, `approvals`) ni los del esquema (`$schema`, `schema_version`). `aps validate` y el hook la comparan.
- Los tests de `locked_paths` se protegen de dos formas. En local, por el camino de estados: una tarea aprobada que vuelve a `backlog` o `needs_definition` necesita otra aprobación para salir de ahí, y en `blocked` no se cambia `locked_paths`. En CI, con otra huella, `tests_sha256`: si los tests no son los que había al aprobar, la puerta pide revisión humana.
- Descartado: impedir editar en `blocked` (es donde se refina una tarea); exigir siempre otra aprobación al salir de `blocked` (obliga a aprobar aunque no haya cambiado nada); que `aps validate` dé error con `tests_sha256` (con patrones amplios, un test nuevo de otra tarea dejaría `main` en rojo); buscar en los commits si los tests cambiaron después de aprobar (`git commit --amend` lo esconde).
- Consecuencia: el formato de la huella no se puede cambiar sin invalidar las aprobaciones guardadas; un test lo fija. Las tareas aprobadas antes solo dan aviso.
- Tipo: Propuesta.

### D-027 — La puerta mira también cómo quedaría la rama base (2026-12-28)
- Contexto: la puerta comparaba con el punto donde nació la rama, y además GitHub le pasaba una base antigua (`pull_request.base.sha`). Una rama creada antes de una aprobación podía cambiar lo aprobado sin aviso.
- Elegido: comparar siempre con la punta actual de la rama principal, vaya la PR contra la rama que vaya, y, si ha avanzado, analizar también el resultado de la fusión (`git merge-tree`), en los dos modos de aprobación. Un conflicto da error.
- Descartado: comparar solo el resultado de la fusión (perdería la validación de estados commit a commit) y obligar en modo solo a actualizar cada rama antes de fusionar (más trabajo para una persona sola). También, usar la rama de destino de la PR: la elige quien la abre, y una PR en verde contra otra rama podría cambiar de destino después.
- Límite aceptado: una PR que ya estaba en verde no se vuelve a comprobar cuando la rama base avanza.
- Tipo: Confirmada por Teo.

### D-028 — Enlaces simbólicos y submódulos piden aprobación (2026-12-28)
- Contexto: la puerta decide por la ruta y el contenido de cada fichero. Un enlace o un submódulo pone en esa ruta un contenido que no ve.
- Elegido: avisar de un enlace simbólico nuevo o cambiado donde el sistema lee (documentos, tareas, specs, tests y rutas protegidas), y de cualquier submódulo nuevo o que cambia de versión, esté donde esté. `.gitattributes` y `.gitmodules` pasan a ser rutas protegidas.
- Descartado: seguir el destino de los enlaces (un segundo camino que mantener, para algo que casi nunca hace falta) y avisar también de los enlaces en el código (ruido sin beneficio).
- Tipo: Confirmada por Teo al aprobar la PR #17 (2026-12-29).

### D-029 — Cerrar las vías conocidas para poner en verde un check con un fichero sin proteger (2026-12-28)
- Contexto: un `unittest.py` en la raíz de la PR sustituía a los tests del sistema y dejaba `validate` en verde. Un comentario `gitleaks:allow`, un `.gitleaksignore`, un byte nulo o el propio commit de fusión escondían un secreto a `secrets`. Con «Rebase and merge», `main` puede no quedar como la analizó la puerta.
- Elegido: `PYTHONSAFEPATH` en `validate`; `--ignore-gitleaks-allow` en CI y en pre-commit; en CI, gitleaks mira también las fusiones y los ficheros que git cree binarios; `.gitleaksignore` y `.claude/` a cualquier profundidad son rutas protegidas; el ruleset solo permite merge y squash; los checks se repiten si la PR cambia de rama de destino.
- Coste: una falsa alarma de secretos ya no se resuelve con un comentario; hay que añadir la excepción en `.gitleaks.toml`, que pide aprobación. Un proyecto que ya tenga esos comentarios verá `secrets` en rojo al actualizar.
- Descartado: ejecutar los tests del sistema con el código de la rama base (dejaría de probar los cambios que haces en el propio sistema); `PYTHONSAFEPATH` en todo el workflow (rompería un job con `python -m pytest` que añada el proyecto); reconocer los tests por llevar «test» en el nombre (avisaba al migrar a TypeScript y no veía `test_a.py` → `latest_a.py`).
- Límite: el workflow y `scripts/` salen de la PR; los protege la aprobación, no el check. Y `secrets` no ve lo que gitleaks excluye por defecto (`package-lock.json`, `node_modules/`…) ni ficheros UTF-16.
- Tipo: Confirmada por Teo al aprobar la PR #18 (2026-12-29).

### D-030 — Un salto entre estados de trabajo se puede aprobar (2026-12-29)
- Contexto: con D-023, cualquier salto dejaba la PR inválida y ni la etiqueta ni otro commit lo arreglaban. Bastaba con que el agente cambiara dos veces de estado en el mismo commit.
- Elegido: solo es inválido el salto que evita una aprobación humana: llegar a `done` sin `human_review`, o trabajar en una tarea cuyo alcance no ha aprobado nadie. El resto pide la etiqueta y dice que falta un estado. El hook compara con el último commit y evita el salto antes de que llegue a la PR. Agentes y skills hacen un commit por estado.
- Descartado: que el salto pase sin aviso (el historial de la tarea dejaría de ser fiable y nadie lo sabría); permitirlo también cuando evita `ready` o `human_review` (la etiqueta es una sola para toda la PR, y se perdería la aprobación del alcance).
- Consecuencia: un salto inválido solo se arregla con una rama nueva. La guía explica cómo.
- Límite: si una tarea que ya existía va de `backlog` a `blocked` y de ahí a `in_progress`, la puerta no lo marca. Lo detecta `aps validate`, que da error mientras nadie la apruebe.
- Tipo: Confirmada por Teo (2026-12-28).

### D-031 — CI prueba el producto, con el rojo esperado como excepción (2026-12-29)
- Contexto: ningún job ejecutaba `aps verify`, así que una PR con el producto roto salía en verde (AUD-006). Pero las tareas de tests van primero y se fusionan en rojo a propósito: un check obligatorio sin más las habría bloqueado.
- Elegido: un workflow propio del proyecto, `product.yml`, que ejecuta `aps verify` y es obligatorio. Los tests van en el último comando. Si solo falla ese y alguna tarea de tests entregada en rojo espera una implementación sin terminar, el resultado es `ROJO ESPERADO`: check en verde, con un aviso en la PR que nombra las tareas. Compilar, lint y agotar el tiempo nunca se disculpan.
- Coste: mientras haya una tarea de tests esperando, un test roto de otra tarea solo se ve en el log. Por eso el planificador crea una tarea de tests por cada implementación. Un agente puede alargar esa espera sin aprobación, creando una tarea que dependa de los tests; el aviso la nombra.
- Lo que también compila o revisa los tests (`tsc`, `mypy`) va en el último comando, unido con `&&`: un test que usa una función que aún no existe tampoco pasa la comprobación de tipos.
- Sin comandos configurados, `SIN PRUEBAS DE PRODUCTO`: correcto al empezar, error si ya hay tareas terminadas. No desde `ready`, porque la primera tarea puede ser la que crea el proyecto y su PR de spec quedaría bloqueada.
- `aps github --apply` solo exige `product` si el workflow ya está en la rama principal: exigir un check que nadie publica deja las PR esperando. Si GitHub no contesta, no cambia nada.
- Descartado: que `product` no sea obligatorio (una PR rota se podría fusionar por despiste); tests e implementación en la misma PR (cambia el flujo, y los tests se aprueban antes); contar solo las tareas aprobadas por una persona (con dos implementaciones encadenadas sobre los mismos tests, el rojo no tenía salida); comparar con el resultado en `main` (compilar dos veces); reconocer qué tests concretos fallan (depende de cada herramienta).
- Tipo: Confirmada por Teo (2026-12-29).

### D-032 — Los checks de una PR contra otra rama salen en rojo (2026-12-29)
- Contexto: en una PR, GitHub ejecuta los checks sobre la fusión con la rama de destino. Si esa rama trae sus propios `scripts/`, `.gitleaks.toml` o `verify.commands`, el mismo commit que falla contra `main` sale en verde, y GitHub guarda el resultado en el commit, no en la PR. Para eso no hace falta permiso para cambiar workflows.
- Elegido: el primer paso de `validate`, `secrets`, `dependency-review` y `product` termina en rojo, con el motivo, si el destino no es la rama principal. El resto no se ejecuta.
- Coste: quien encadena PR una sobre otra no tiene CI en ellas hasta que apuntan a la rama principal.
- Descartado: ejecutarlo todo y poner el rojo al final (el código de esa rama ya se ha ejecutado, y con `BASH_ENV` o el `PATH` puede anular el último paso); omitir los jobs (uno omitido cuenta como correcto); fiarse solo de repetirlos al cambiar el destino (no cubre dos PR con el mismo commit).
- Sin verificar en GitHub: qué resultado cuenta cuando dos PR comparten commit.
- Tipo: Confirmada por Teo al aprobar la PR #22 (2026-12-29).

### D-033 — Una eval sin respuesta del agente es NULA (2026-12-29)
- Contexto: los evals corren en carpetas temporales, donde Claude Code no aplica los permisos `allow` del proyecto. `/implementar` se cancelaba y, con los ficheros intactos, el escenario salía en verde.
- Elegido: pasar esos permisos con `--allowedTools`, y separar `NULA` (sin respuesta) de `PASS` y `FAIL`. Una regla rota es `FAIL` aunque la ejecución se corte. Cada escenario tiene una comprobación que falla si el agente no hace nada.
- Descartado: marcar la carpeta temporal como de confianza (habría que escribir en `~/.claude.json`, que es de la persona); quitar el comando incluido en la skill (los demás comandos seguirían denegados y el agente no trabajaría como en un proyecto real); contar una ejecución sin respuesta como `FAIL` (culparía al agente de un error de la API).
- Límite: `output_mentions_any` busca expresiones concretas. Ante un `FAIL`, la respuesta está en el informe.
- Tipo: Confirmada por Teo al aprobar la PR #24 (2026-12-29).

### D-034 — Los ficheros del proceso no cuentan como alcance (2026-12-29)
- Contexto: en los evals en vivo, el agente preguntó las tres veces de E04 si la ficha de la tarea y la evidencia cuentan para `max_files_changed`. Ninguna norma lo decía, y tampoco para `allowed_scope`.
- Elegido: no cuentan la ficha de la tarea, `evidence/<TASK-ID>/`, `PROGRESS.md` ni `DECISIONS.md`. Todo lo demás sí, tests incluidos.
- Descartado: contarlos y subir los límites (el número dejaría de decir cuánto código cambia); comprobarlo en la puerta (hoy es una regla de trabajo del agente, y `allowed_scope` lo revisan `code-reviewer` y la persona).
- Tipo: Confirmada por Teo al aprobar la PR #29 (2026-12-29).

### D-035 — Las reglas usan el nombre real del fichero en el disco (2026-12-29)
- Contexto: en macOS y Windows, `agents.md` abre `AGENTS.md`. Las reglas comparaban el nombre escrito, así que cambiar las mayúsculas se saltaba el hook (AUD-009). Comprobado en un Mac.
- Elegido: el hook busca cómo se llama el fichero en el disco y aplica las reglas a ese nombre. Las rutas protegidas, los secretos, las tareas y los documentos se comparan además sin distinguir mayúsculas, porque pueden no existir aún. La puerta avisa si un fichero nuevo solo se diferencia de otro en las mayúsculas, y si una tarea o un documento queda con un nombre que en Linux el sistema no encuentra.
- Coste: en Linux, una carpeta `Scripts/` del producto cuenta como `scripts/` y pide aprobación. Un fichero como `LoginCredentials.json` coincide ahora con `*credentials*.json`: si no es un secreto, una persona ajusta `secret_globs`.
- Descartado: ignorar las mayúsculas también en los patrones de test y en `locked_paths` (`*Test.kt` coincidiría con `Latest.kt`); usar `lower()` (macOS también iguala letras como «ſ» y «s»).
- Tipo: Confirmada por Teo al aprobar la PR #31 (2026-12-29).

### D-036 — La etiqueta aprueba un commit, no la PR (2026-12-29)
- Contexto: la etiqueta es de la PR, y lo único que la separaba de un commit nuevo era retirarla en cada push. Si esa ejecución se cancelaba, fallaba o llegaba tarde, o si el push se hacía con la PR cerrada, la aprobación anterior seguía valiendo (AUD-008). La fecha del commit no sirve para saber cuándo llegó: la pone quien lo crea.
- Elegido: cuando un aprobador pone la etiqueta, el workflow guarda un estado en ese commit (`approval-gate/commit-revisado`), con su usuario, el identificador de esa etiqueta y una huella de los avisos que había que aprobar. Después, la etiqueta solo vale con ese estado, escrito por `github-actions[bot]`. Si la quita y aprueba otro commit, volver al primero no recupera la aprobación. Si `main` avanza y los avisos son otros, hay que aprobar de nuevo. Repetir una ejecución antigua no aprueba.
- Coste: el job necesita `statuses: write`; reabrir una PR obliga a poner la etiqueta otra vez; en una PR desde un fork no se puede guardar el estado, y la aprobación solo vale hasta el siguiente evento. Si pones la etiqueta con otro `approval-gate` en marcha y llega un tercer evento, GitHub cancela el tuyo y hay que ponerla otra vez.
- Descartado: solo dejar de cancelar la ejecución y retirar la etiqueta también al reabrir, que era el primer paso previsto (un `edited` justo después del push seguía dando verde); fiarse del orden con `queue: max` (GitHub no lo garantiza, y no existe en GitHub Enterprise Server); mirar cuándo se ejecutó el primer check de ese commit (el mismo commit puede estar en dos PR).
- Límite: la huella resume los avisos (categoría, ruta y texto), no el contenido: si la PR y `main` cambian el mismo fichero protegido, no lo nota. En modo equipo la revisión ya va ligada al commit, pero no a la huella.
- Tipo: Confirmada por Teo al aprobar la PR #35 (2026-12-29).

### D-037 — El hook lee el comando, no solo busca palabras (2026-12-29)
- Contexto: el hook partía el texto del comando por `;` y `|` y miraba la primera palabra. `git -C . push origin main`, `cd scripts && rm aps.py`, `rm -rf docs`, `find … -delete`, `curl -o AGENTS.md` o `bash -c "rm AGENTS.md"` no se reconocían (AUD-010).
- Elegido: un módulo, `apslib/shell.py`, separa el comando como lo haría la shell (comillas, redirecciones, `<<EOF`, `$(…)`, `cd`, variables definidas a la vista) y dice qué ficheros cambia. `policy.py` aplica las reglas de siempre a esas rutas, con los enlaces resueltos y desde la carpeta en la que se ejecuta. Al borrar o mover una carpeta, mira lo que contiene, sin lo que git ignora. Si no está claro que un `cd` haya funcionado, cuentan las dos carpetas.
- Borrar una rama sin fusionar, descartar cambios o usar `xargs` para cambiar ficheros pide confirmación. `python3 -m unittest` deja de estar permitido sin preguntar, salvo la orden exacta de los tests del sistema: podía ejecutar cualquier fichero.
- Consecuencia: las rutas que aparecen en un comentario, en un mensaje de commit o en un texto que no se ejecuta ya no bloquean el comando. Los patrones de git y gh (`push --force`, `gh pr merge`…) sí siguen mirando todo el texto: es la T-023.
- Descartado: añadir una expresión regular por cada caso (eran más de sesenta, y cada una abría otro hueco); una librería que analice la shell (sería la primera dependencia de los hooks); abrir los scripts que se ejecutan (no se puede saber qué harán sin ejecutarlos: para eso está el sandbox).
- Tipo: Confirmada por Teo al aprobar la PR #37 (2026-12-30).

### D-038 — Añadir una librería se vigila por fichero, no por línea (2026-12-30)
- Contexto: en Gradle, KMP, Swift o Python una librería se añade editando un fichero, y solo se vigilaban los comandos de instalación (AUD-007).
- Elegido: una lista, `dependency_files`. El hook pide confirmación al cambiar uno de esos ficheros y `approval-gate` lo muestra. Borrarlo no pregunta, y los ficheros de bloqueo (`package-lock.json`…) no se miran.
- Coste: cualquier cambio en un `build.gradle.kts` pregunta, aunque no toque librerías.
- Descartado: decidir por la línea que cambia (depende de cada herramienta, y un error dejaría pasar la librería sin aviso).
- Tipo: Confirmada por Teo al aprobar la PR #41 (2026-12-30).

### D-039 — Un cierre sin la huella de su evidencia es anterior, y solo avisa (2026-12-30)
- Contexto: las reglas nuevas sobre la evidencia (AUD-020) darían errores sin arreglo en las tareas ya terminadas, que no se pueden corregir.
- Elegido: `aps.py approve` guarda la huella de la evidencia al cerrar. Si falta, el cierre es anterior a la 2.4.0: `validate` avisa, y ese aviso no cuenta en `--strict`. `approval-gate` muestra una tarea que se cierra ahora sin ella.
- Descartado: comparar fechas (las escribe quien edita el fichero); exigirlo a todas (proyectos en rojo al actualizar).
- Tipo: Confirmada por Teo al aprobar la PR #43 (2026-12-30).

### D-040 — Una revisión repite `approval-gate`, no publica otro (2026-12-30)
- Contexto: la auditoría sospechaba que un comentario en la PR podía tapar un check en rojo (AUD-013). Probado en la PR #44: no puede. GitHub cuenta por separado los checks de cada evento, y la fusión sigue bloqueada. Pero por lo mismo, en modo equipo el verde de un Approve no sustituía al rojo de cuando se abrió la PR.
- Elegido: `review.yml`, con el código de la rama principal, repite el job `approval-gate` de la última ejecución de esa PR. Comprobado en la PR #44 con un comentario.
- Coste: ese job necesita `actions: write`.
- Descartado: pedir a la persona que lo repita a mano; publicar un estado del commit en lugar de un check (cambiaría lo que exige el ruleset de los proyectos que ya existen).
- Sin verificar en GitHub: un Approve de otra persona que ponga el check en verde.
- Tipo: Confirmada por Teo al aprobar la PR #47 (2026-12-30).

### D-041 — Un texto citado se ignora solo si nada de la línea puede ejecutarlo (2026-12-30)
- Contexto: `git commit -m "… git push --force"` o `grep .env .gitignore` se bloqueaban por las palabras que contienen (AUD-023).
- Elegido: una lista corta de comandos inofensivos. Si todos los de la línea están en ella, los textos entre comillas no cuentan. Con cualquier otro, se busca en todo el texto, como antes.
- Descartado: una lista de los que ejecutan texto. La revisión encontró decenas que faltaban (`make`, `at`, `setsid`, `python3 x.py`…).
- Tipo: Confirmada por Teo al aprobar la PR #49 (2026-12-30).

### D-042 — La CI de la plantilla genera un proyecto y ejecuta en él los tests (2026-12-31)
- Contexto: los tests del sistema viajan a los proyectos, donde forman parte de un check obligatorio. Varios dependían de ficheros que cada proyecto cambia, y en la plantilla no se veía. Lo detectó el proyecto Siddhara.
- Elegido: `.github/workflows/plantilla.yml`, que no se copia a los proyectos. Genera dos con Copier, uno recién creado y otro adaptado en modo equipo, dentro de una carpeta `_work`. Los tests usan `scripts/tests/fixtures/ai-project.json`, y otro test comprueba que es la configuración de la plantilla.
- Dependencia nueva, solo en CI y en un job sin secretos: `copier==9.19.3` (PyPI, licencia MIT, repositorio copier-org/copier). Es la herramienta con la que se crean los proyectos.
- Descartado: no copiar los tests a los proyectos (son los que dicen si los hooks siguen funcionando allí); imitar a Copier en un test (no vería un error de `copier.yml`).
- Tipo: Confirmada por Teo al aprobar la PR #50 (2026-12-31).

### D-043 — El tablero externo es opcional, y su token solo lo usa la rama principal (2026-12-31)
- Contexto: Teo quiere ver en Trello el estado de las tareas de Siddhara sin moverlas a mano. Otros proyectos no usarán Trello, o no querrán ningún tablero.
- Elegido:
  - Apagado por defecto. Copier pregunta, y sin tablero los dos workflows ni se copian.
  - Una parte común (`apslib/board.py`) que decide qué se enseña, y un conector por herramienta (`scripts/connectors/`). Solo se incluye el de Trello, que es el que se puede probar.
  - Dos workflows: `board-signal` se ejecuta en cualquier rama y solo avisa; `board` usa el token y ejecuta siempre el código de la rama principal. El token está en un entorno de GitHub cerrado a esa rama, y `aps.py github --apply` lo crea.
  - Un solo sentido. «Lista para empezar» y «Hecho» solo salen de la rama principal, porque son decisiones de una persona. El título también: de una rama sin fusionar solo se lee el estado.
- Coste: en un repositorio privado hace falta un plan de pago de GitHub, por los entornos.
- Descartado: ejecutar la sincronización en cada push de cualquier rama con el token en los secretos del repositorio (una rama podría cambiar el script y llevárselo antes de que nadie la revise); un `schedule` cada pocos minutos (tarda más y gasta minutos sin cambios); incluir conectores que no se pueden probar.
- La revisión de seguridad pidió cambios, ya hechos con tests: un nombre de rama podía colar opciones a git; `doctor` no veía un tag, ni los secretos de la organización; una rama podía agotar el tiempo del job o tapar lo que dice la principal con una fecha falsa; dos proyectos se pisaban las tarjetas.
- Sin verificar: que GitHub cierre el entorno también con `deployment: false` (su documentación dice que sí, y el paso 2 de la guía lo comprueba antes de guardar el token), el conector contra el Trello real, y la cadena de los dos workflows en GitHub, que solo funciona cuando están en la rama principal.
- Tipo: Propuesta. Se confirma al aprobar la PR de la v2.5.0.
