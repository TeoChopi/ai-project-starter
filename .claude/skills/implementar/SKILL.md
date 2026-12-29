---
name: implementar
description: Ejecuta exactamente una tarea con el subagente developer, en su rama, con evidencia verificable. La tarea está en ready, o en in_progress porque una revisión pidió cambios. Úsalo con un ID de tarea.
argument-hint: "<TASK-###>"
disable-model-invocation: true
---

Estado del backlog:
!`python3 scripts/aps.py status`

<pasos>
1. Tarea: $ARGUMENTS. Ejecuta `python3 scripts/aps.py show` con ese ID. Tiene que estar en `ready`, o en `in_progress` si se retoma (una revisión pidió cambios: están en `notes`). Si no, o si tiene dependencias sin `done`, detente y explica.
2. Ejecuta `python3 scripts/aps.py verify` para conocer la línea base antes de cambiar nada.
3. Si la tarea es `type: test`, delega en **test-author**; si no, en **developer**. Pásale solo: el ID, la rama (`task/<ID>`), las rutas de spec y plan, y si la tarea se retoma. Nada de tu propio razonamiento sobre la solución.
4. Cuando termine, comprueba tú: `git diff --stat` dentro de `allowed_scope` y ≤ `max_files_changed`, sin contar los ficheros del proceso (`AGENTS.md` §4); `locked_paths` intactos; `python3 scripts/aps.py verify` en verde, o en `ROJO ESPERADO` si los tests de esta tarea hacen lo que deben (fallar, si es una tarea de tests; pasar, si es de implementación); evidencia por criterio en la tarea.
5. Si todo cuadra, la tarea queda en `automated_validation`; si no, en `blocked` con el motivo. Comprueba que cada estado por el que ha pasado tiene su propio commit (`git log -p --oneline -- <fichero de la tarea>`).
6. En `automated_validation`, sube la rama (te pedirá permiso). Si aún no tiene PR, ábrela en borrador, para que CI la compruebe mientras se revisa: copia `.github/pull_request_template.md` a `build/pr-<ID>.md` (`mkdir -p build`; no se sube), rellena la copia sin marcar las casillas de la persona y ejecuta `gh pr create --draft --title "<ID>: <título>" --body-file build/pr-<ID>.md`. Si no hay `gh`, da a la persona el enlace: `https://github.com/<dueño>/<repo>/compare/main...task/<ID>?expand=1`.
7. Siguiente paso: `/revisar <ID>`. No lo marques `done`.
</pasos>
