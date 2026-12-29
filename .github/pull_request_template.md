## Qué cambia

<!-- Tarea(s): TASK-### · Spec: SPEC-### -->

## Evidencia

- [ ] `python3 scripts/aps.py verify` en local: PASS, o ROJO ESPERADO (digo qué tests fallan y qué tarea los espera)
- [ ] Cada criterio de aceptación tiene evidencia en la tarea (`evidence`): PASS, o FAIL si es una tarea de tests
- [ ] Revisiones exigidas por el riesgo registradas (code-reviewer / qa / security-reviewer)

## Para la persona que aprueba

- [ ] He leído el diff completo, no solo el resumen del agente
- [ ] ¿Toca rutas protegidas (`.claude/`, `.github/`, `scripts/`, `schemas/`, `AGENTS.md`, `ai-project.json`)? Si es así, entiendo por qué
- [ ] ¿Cambia estados a `ready`/`done` o aprueba documentos? Lo he comprobado
- [ ] ¿Borra o desactiva tests? Está justificado
- [ ] ¿Añade dependencias? Existen, están mantenidas y su licencia es compatible
- [ ] Sin secretos ni datos personales reales

<!-- Modo solo: añade la etiqueta human-approved cuando lo hayas revisado. Cada push nuevo la retira. -->
