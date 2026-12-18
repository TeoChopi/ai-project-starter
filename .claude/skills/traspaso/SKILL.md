---
name: traspaso
description: Cierre de sesión. Deja el estado listo para que la siguiente sesión (o persona) continúe sin perder contexto. Úsalo siempre antes de terminar.
---

1. Tarea activa: estado propuesto correcto, `evidence`, `branch` y `notes` al día.
2. `PROGRESS.md` → sección **Ahora** (rama, tarea, estado, siguiente paso concreto, bloqueos para personas) y una entrada nueva en **Registro de sesiones**: hecho, verificado (comando → resultado), no verificado y por qué, siguiente. Si hay más de 10 entradas, condensa las antiguas.
3. `python3 scripts/aps.py status --write` para regenerar el tablero.
4. `DECISIONS.md`: lo elegido y lo descartado en esta sesión, con el porqué.
5. `python3 scripts/aps.py validate` y árbol limpio: commit con mensaje claro. Si estás en `main`, para: mueve el trabajo a su rama antes de commitear. Sube la rama (te pedirá permiso) para que el trabajo no se quede solo en este ordenador.
6. Muestra a la persona el resumen de **Ahora** y los supuestos hechos en la sesión.
