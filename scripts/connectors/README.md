# Conectores del tablero externo

Un conector lleva las tareas a una herramienta concreta. `trello.py` es el único incluido. Cómo se activa y qué se enseña está en la [guía, capítulo 8](../../docs/guia/08-tablero.md).

## Escribir otro

Crea `scripts/connectors/<nombre>.py` con esta función, y pon ese nombre en `ai-project.json → board.connector`:

```python
def sync(cards, columns, url, link, env) -> list[str]:
```

| Recibe | Qué es |
|---|---|
| `cards` | Las tareas, ordenadas por ID: `id`, `title`, `status`, `path` y `name` (`TASK-001 · Título`) |
| `columns` | El nombre de la columna de cada estado (`board.columns`) |
| `url` | La dirección del tablero (`board.url`) |
| `link` | El principio del enlace a un fichero en GitHub: añádele `path` |
| `env` | Las variables de entorno. `BOARD_KEY` y `BOARD_TOKEN` son los secretos del entorno `tablero`, y cada herramienta los usa a su manera (en Jira, por ejemplo, el correo y el token) |

Devuelve una línea por cada cambio hecho, para el registro. Si no puede terminar, lanza `BoardError` (de `apslib.board`) con un mensaje para la persona.

## Lo que tiene que cumplir

- **Se puede repetir.** Se ejecuta con cada cambio y siempre recibe todas las tareas: si nada ha cambiado, no escribe nada.
- **Solo toca lo suyo.** Reconoce sus tarjetas por el ID y por el repositorio (`GITHUB_REPOSITORY_ID` en `env`): dos proyectos pueden tener una `TASK-001` en el mismo tablero. Deja en paz las demás y no borra ninguna.
- **No enseña el token.** Ni en una dirección, ni en un mensaje, ni siguiendo una redirección a otro sitio.
- **Un solo sentido.** Lo que lea de la herramienta no cambia el repositorio.
- **Solo la biblioteca estándar de Python**, como el resto de `scripts/`.

Añade sus tests en `scripts/tests/`, con un servidor simulado como el de `test_board.py`. En Jira, además, los estados dependen de cómo lo haya configurado cada empresa: hay que preguntar qué pasos permite cada incidencia antes de moverla.

`scripts/` está protegido: el conector necesita tu aprobación, como cualquier guardarraíl.
