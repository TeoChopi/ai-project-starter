# Ejemplo: Rafal Running

Proyecto de ejemplo con la estructura v2: brief, una épica, una spike de descubrimiento (RR-001), una spec en EARS (SPEC-001) y una tarea de tests de aceptación escrita antes de implementar (RR-002).

**Importante:** son hipótesis para demostrar el formato, no decisiones del club. Nada está aprobado.

```bash
python3 scripts/aps.py --root examples/rafal-running validate
python3 scripts/aps.py --root examples/rafal-running trace --out /tmp/trace.md
```

Lo valida CI en cada cambio, así que el ejemplo no se queda desactualizado.
