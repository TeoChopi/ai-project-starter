---
name: preparar-release
description: Evalúa si una versión puede publicarse y prepara las notas de versión. No publica ni despliega.
argument-hint: "<versión> <entorno>"
disable-model-invocation: true
---

1. Versión y entorno: $ARGUMENTS. Lista las tareas incluidas (`done`) y comprueba que cada una tiene evidencia y `approvals`.
2. `python3 scripts/aps.py validate --strict`, `python3 scripts/aps.py trace` y `python3 scripts/aps.py verify`. Tiene que terminar en `PASS`: `ROJO ESPERADO` y `SIN PRUEBAS DE PRODUCTO` son `NOT_READY`.
3. Comprueba: regresión y compatibilidad, migraciones y rollback, seguridad y secretos, observabilidad y alertas, copias de seguridad, riesgos aceptados vigentes.
4. Pide a **security-reviewer** una revisión de lo incluido si hay tareas de riesgo high o critical.
5. Redacta las notas en `docs/07-operations/release-notes/<versión>.md` usando la plantilla de `docs/07-operations/release-notes-template.md` y actualiza `CHANGELOG.md` (sección Unreleased → versión).
6. Devuelve `READY`, `NOT_READY` o `READY_WITH_ACCEPTED_RISKS` con evidencias, bloqueos y responsables. Publicar es una decisión humana.
