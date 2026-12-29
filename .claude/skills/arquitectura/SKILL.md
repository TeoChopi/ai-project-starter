---
name: arquitectura
description: Arquitectura base a nivel proyecto. Delega en el subagente architect para arquitectura, módulos, datos, ADR, estrategia de pruebas y modelo de amenazas.
argument-hint: "[restricciones o foco]"
---

0. Trabaja en la rama `docs/arquitectura`: si no existe, créala desde `main` actualizado (`git switch main && git pull && git switch -c docs/arquitectura`); si existe, cámbiate a ella. Nunca escribas en `main`.
1. Comprueba que el PRD está `approved` en `main`. Si no, detente.
2. Delega en **architect**: `docs/04-architecture/` (sistema, módulos, datos, API), ADR para las decisiones estructurales (estado propuesta), `docs/05-quality/testing-strategy.md` y `threat-model.md`. Exige alternativas descartadas por decisión. Foco: $ARGUMENTS
3. Pide a **security-reviewer** una revisión del modelo de amenazas y del diseño (contexto aislado). Integra sus hallazgos o déjalos como preguntas.
4. Propón a la persona los comandos de build, lint y tests para `ai-project.json → verify.commands`, y lo que haya que instalar en `.github/workflows/product.yml` para que se ejecuten en GitHub (son rutas protegidas: las edita ella).
5. Haz commit, sube la rama y abre una PR en borrador. Entrega resumen, ADR propuestos, riesgos y preguntas. La persona aprueba con `python3 scripts/aps.py approve <documentos>` y fusiona.
