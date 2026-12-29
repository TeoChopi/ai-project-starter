---
name: revisar
description: Revisión independiente de una tarea con los subagentes que exige su riesgo (code-reviewer, qa, security-reviewer), en paralelo y con contexto aislado. Registra los veredictos como evidencia.
argument-hint: "<TASK-###>"
---

<pasos>
1. `python3 scripts/aps.py show` con el ID $ARGUMENTS. Lee su `risk` y `ai-project.json → risk_policy` para saber qué revisiones son obligatorias.
2. Lanza en paralelo los subagentes requeridos (**code-reviewer**, **qa**, **security-reviewer**). A cada uno pásale solo: ID de tarea, rama base y rama de la tarea, y ruta de la spec. **No** les pases el informe del desarrollador ni tu opinión: la independencia es el objetivo.
3. Para riesgo `critical`, recomienda a la persona revisar con un modelo distinto o revisión manual línea a línea.
4. Registra cada veredicto en `evidence`: `{"type": "review", "by": "<subagente>", "verdict": "APPROVE|REQUEST_CHANGES|PASS|FAIL|…", "ref": "<rama o PR>", "summary": "<hallazgos clave>"}`.
5. Si todos aprueban: pasa la tarea a `human_review` y resume para la persona qué mirar en la PR. Si alguno pide cambios: tarea a `in_progress` con los hallazgos en `notes` (ciclo de retrabajo, se mide en `aps metrics`). En los dos casos, haz commit en cuanto cambies el estado: cada uno va en el suyo.
6. `python3 scripts/aps.py validate`.
</pasos>
