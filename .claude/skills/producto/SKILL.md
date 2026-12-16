---
name: producto
description: Fase de producto a nivel proyecto. Delega en el subagente product-analyst para PRD, NFR medibles, reglas de negocio, alcance del MVP y épicas.
argument-hint: "[foco opcional]"
---

1. Delega en el subagente **product-analyst** con este encargo: completar en borrador `docs/01-discovery/` (personas, journeys, preguntas) y `docs/02-product/` (PRD, NFR, reglas, alcance) y proponer épicas en `docs/06-delivery/epics.json` (status `proposed`). Foco: $ARGUMENTS
2. Los requisitos funcionales de cada funcionalidad irán en su spec (`/especificar`); aquí solo los transversales.
3. Revisa su resultado con ojo crítico: ¿hay NFR sin umbral?, ¿alcance sin exclusiones?, ¿propuestas presentadas como hechos?
4. Ejecuta `python3 scripts/aps.py validate`.
5. Entrega a la persona: resumen ejecutivo, MVP propuesto, riesgos y preguntas bloqueantes. Pídele que revise y, si está de acuerdo, apruebe el PRD (front matter). Tú no lo apruebas.
