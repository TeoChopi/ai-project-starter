# Scripts

`aps.py` es la herramienta del sistema. Se ejecuta desde la raíz del proyecto y solo necesita Python 3.9 o superior:

```bash
python3 scripts/aps.py <comando>
```

Los más usados son `validate` (comprueba tareas, specs y documentos), `verify` (lo mismo, más los tests del producto), `status`, `doctor` y `approve`, que solo ejecuta una persona. La lista completa está en la [guía, apartado 7.2](../docs/guia/07-referencia-rapida.md#72-los-comandos-aps), y con `--help`.

| Carpeta | Qué hay |
|---|---|
| `apslib/` | Las reglas. Las comparten los comandos, los hooks de `.claude/hooks/` y CI |
| `ci/` | Lo que solo usa GitHub Actions: comprobar la aprobación humana y actualizar el tablero externo |
| `connectors/` | Los conectores del [tablero externo](connectors/README.md), que es opcional |
| `tests/` | Los tests del sistema: `python3 -m unittest discover -s scripts/tests -t scripts/tests` |

Todo lo de esta carpeta está protegido: un agente no puede cambiarlo.
