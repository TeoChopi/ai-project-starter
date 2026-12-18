---
name: diseno
description: Diseño base a nivel proyecto. Delega en el subagente ux-designer para design system, navegación global, accesibilidad y patrones de estados.
argument-hint: "[plataformas o foco]"
---

1. Comprueba que el PRD está `approved`. Si no, detente y dilo.
2. Delega en **ux-designer**: `docs/03-design/design-system.md` y `screens-and-navigation.md` a nivel global (navegación, componentes, tokens, accesibilidad WCAG 2.2 AA, i18n). Si el MCP de Pencil está conectado (`/mcp` muestra `pencil`), el design system y las pantallas se dibujan en `docs/03-design/<proyecto>.pen`. Las pantallas de cada funcionalidad se detallan en su spec. Foco: $ARGUMENTS
3. Valida (`python3 scripts/aps.py validate`) y entrega resumen, decisiones pendientes y supuestos para aprobación humana.
