---
name: revisar
description: Revisión independiente de una tarea con los subagentes que exige su riesgo (code-reviewer, qa, security-reviewer), en paralelo y con contexto aislado. Registra los veredictos como evidencia.
argument-hint: "<TASK-###>"
---

<pasos>
1. `python3 scripts/aps.py show` con el ID $ARGUMENTS. Lee su `risk` y `ai-project.json → risk_policy` para saber qué revisiones son obligatorias. Mira también CI en la PR de la rama (`gh pr checks`): si `validate`, `secrets`, `product` o `dependency-review` fallan, no revises algo que no pasa: tarea a `in_progress` con el fallo en `notes`, commit y siguiente paso, `/implementar <ID>`. Si en local pasa y solo falla en GitHub, o arreglarlo exige tocar una ruta protegida, la tarea va a `blocked`, con lo que tiene que hacer la persona. Si es `secrets`, para y avísala: puede que haya que anular una clave. Si siguen en curso, míralos otra vez antes del paso 5. `approval-gate` puede estar en rojo: espera a la persona.
2. Lanza en paralelo los subagentes requeridos (**code-reviewer**, **qa**, **security-reviewer**). A cada uno pásale solo: ID de tarea, rama base y rama de la tarea, y ruta de la spec. **No** les pases el informe del desarrollador ni tu opinión: la independencia es el objetivo.
3. Para riesgo `critical`, la persona tiene que revisarla línea a línea y decir qué ha comprobado al cerrarla: `aps.py approve <ID> --comprobado "…"`. Díselo en tu informe; esa evidencia no la escribas tú.
4. Registra cada veredicto en `evidence`: `{"type": "review", "by": "<subagente>", "verdict": "APPROVE|REQUEST_CHANGES|PASS|FAIL|…", "ref": "<URL de la PR, o la rama>", "summary": "<hallazgos clave>"}`.
5. Si todos aprueban: pasa la tarea a `human_review` y resume para la persona qué mirar en la PR. Si alguno pide cambios: tarea a `in_progress` con los hallazgos en `notes` (ciclo de retrabajo, se mide en `aps metrics`); el siguiente paso es `/implementar <ID>`. Haz commit en cuanto cambies el estado: cada uno va en el suyo.
6. `python3 scripts/aps.py validate`. Si pasa, sube la rama (te pedirá permiso).
7. Solo si la tarea queda en `human_review`: si la rama no tiene PR, ábrela como indica `/implementar` (`aps.py approve` la necesita para cerrar la tarea), y márcala como lista con `gh pr ready`. Si no hay `gh`, pide a la persona que pulse **Ready for review**. No la fusiones ni le pongas etiquetas.
</pasos>
