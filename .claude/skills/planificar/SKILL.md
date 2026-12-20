---
name: planificar
description: Plan técnico de una spec aprobada (specs/NNN-slug/plan.md) con diseño, contratos, datos, pruebas por criterio, riesgos y desglose propuesto.
argument-hint: "<SPEC-### o carpeta>"
---

0. Trabaja en la rama `spec/NNN-slug` de la spec.
1. Localiza la spec ($ARGUMENTS) y comprueba `status: approved`. Si no, detente.
2. Delega en **architect** el `plan.md`: enfoque, impacto en módulos, contratos, datos y migraciones, seguridad, observabilidad, tabla de pruebas por criterio, desglose propuesto con riesgo y alternativas descartadas. ADR si la decisión es estructural.
3. Si el riesgo de algún tramo es high o critical, pide a **security-reviewer** una revisión del plan.
4. Si quedan incógnitas técnicas, propone un `/explorar` acotado en lugar de suponer.
5. `python3 scripts/aps.py validate`, `status: in_review`, commit y push. Entrega para aprobación humana: `python3 scripts/aps.py approve specs/NNN-slug/plan.md`.
