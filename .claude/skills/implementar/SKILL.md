---
name: implementar
description: Ejecuta exactamente una tarea en estado ready con el subagente developer, en su rama, con evidencia verificable. Úsalo con un ID de tarea.
argument-hint: "<TASK-###>"
disable-model-invocation: true
---

Estado del backlog:
!`python3 scripts/aps.py status`

<pasos>
1. Tarea: $ARGUMENTS. Ejecuta `python3 scripts/aps.py show` con ese ID. Si no está en `ready` o tiene dependencias sin `done`, detente y explica.
2. Ejecuta `python3 scripts/aps.py verify` para conocer la línea base antes de cambiar nada.
3. Si la tarea es `type: test`, delega en **test-author**; si no, en **developer**. Pásale solo: el ID, la rama (`task/<ID>`) y las rutas de spec y plan. Nada de tu propio razonamiento sobre la solución.
4. Cuando termine, comprueba tú: `git diff --stat` dentro de `allowed_scope` y ≤ `max_files_changed`; `locked_paths` intactos; `python3 scripts/aps.py verify` en verde (en una tarea de tests, `ROJO ESPERADO`, y solo fallan los tests nuevos); evidencia por criterio en la tarea.
5. Si todo cuadra, la tarea queda en `automated_validation`; si no, en `blocked` con el motivo. Comprueba que cada estado por el que ha pasado tiene su propio commit (`git log -p --oneline -- <fichero de la tarea>`).
6. En `automated_validation`, sube la rama (te pedirá permiso) y abre la PR en borrador, para que CI la compruebe mientras se revisa: `gh pr create --draft --base main --title "<ID>: <título>"`. Rellena `.github/pull_request_template.md` y deja sin marcar las casillas de la persona. Si la rama ya tiene PR, basta con subirla. Si no hay `gh`, da a la persona el enlace: `https://github.com/<dueño>/<repo>/compare/main...task/<ID>?expand=1`.
7. Siguiente paso: `/revisar <ID>`. No lo marques `done`.
</pasos>
