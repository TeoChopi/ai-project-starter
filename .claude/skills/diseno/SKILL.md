---
name: diseno
description: Diseño base a nivel proyecto. Delega en el subagente ux-designer para design system, navegación global, accesibilidad y patrones de estados.
argument-hint: "[plataformas o foco]"
---

0. Trabaja en la rama `docs/diseno`: si no existe, créala desde `main` actualizado (`git switch main && git pull && git switch -c docs/diseno`); si existe, cámbiate a ella. Nunca escribas en `main`.
1. Comprueba que el PRD está `approved` en `main`. Si no, detente y dilo.
2. Delega en **ux-designer**: `docs/03-design/design-system.md` y `screens-and-navigation.md` a nivel global (navegación, componentes, tokens, accesibilidad WCAG 2.2 AA, i18n). Si el MCP de Pencil está conectado (`/mcp` muestra `pencil`), el design system y las pantallas se dibujan en `docs/03-design/<proyecto>.pen`. Las pantallas de cada funcionalidad se detallan en su spec. Foco: $ARGUMENTS
3. Valida (`python3 scripts/aps.py validate`), haz commit, sube la rama y abre una PR en borrador. Entrega resumen, decisiones pendientes y supuestos. La persona aprueba con `python3 scripts/aps.py approve docs/03-design/design-system.md docs/03-design/screens-and-navigation.md` y fusiona.
