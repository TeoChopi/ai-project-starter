"""Conector de Trello. Contrato de los conectores: README.md de esta carpeta.

- La tarjeta de una tarea es la que empieza por su ID («TASK-001 · …»). Las demás no se tocan, ni las que creó otro
  proyecto: cada una lleva al final de su descripción el número de su repositorio, que no cambia aunque se renombre.
- Solo cambia el nombre y la columna. La descripción se escribe al crearla, y después es tuya.
- Una tarjeta archivada se queda archivada, y nunca se borra ninguna.
"""
from __future__ import annotations

import http.client
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Dict, List, Mapping, Optional

from apslib.board import BoardError, Card

API = "https://api.trello.com/1"
PAGE = 1000  # lo máximo que devuelve Trello de una vez
PAUSE_SECONDS, RETRIES = 10, 3  # admite 100 peticiones cada 10 segundos por token


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None  # la cabecera con el token no puede acabar en otra dirección


class _Trello:
    def __init__(self, env: Mapping[str, str]) -> None:
        key, token = (env.get(name, "").strip() for name in ("BOARD_KEY", "BOARD_TOKEN"))
        for name, value in (("BOARD_KEY", key), ("BOARD_TOKEN", token)):
            if not value:
                raise BoardError(f"falta el secreto {name} en el entorno «tablero» de GitHub (guía, capítulo 8)")
            if not re.fullmatch(r"[A-Za-z0-9_-]+", value):
                raise BoardError(f"el secreto {name} tiene espacios u otros caracteres raros: cópialo otra vez")
        # En la cabecera y no en la dirección, que acaba en registros y mensajes de error.
        self.headers = {"Authorization": f'OAuth oauth_consumer_key="{key}", oauth_token="{token}"', "Accept": "application/json", "Content-Type": "application/json"}
        self.opener = urllib.request.build_opener(_NoRedirect)

    def call(self, method: str, path: str, query: Optional[dict] = None, body: Optional[dict] = None):
        url = API + path + ("?" + urllib.parse.urlencode(query) if query else "")
        data = json.dumps(body).encode("utf-8") if body is not None else None
        for attempt in range(RETRIES + 1):
            try:
                with self.opener.open(urllib.request.Request(url, data=data, headers=self.headers, method=method), timeout=30) as answer:
                    return json.loads(answer.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                exc.close()
                if exc.code == 429 and attempt < RETRIES:
                    time.sleep(PAUSE_SECONDS)
                    continue
                raise BoardError(_explain(exc.code, method, path)) from None
            except (OSError, ValueError, http.client.HTTPException) as exc:  # sin red, sin respuesta a tiempo, o una respuesta que no es JSON
                raise BoardError(f"Trello no contesta bien a {method} {path} ({type(exc).__name__})") from None


def _explain(code: int, method: str, path: str) -> str:
    why = {
        401: "Trello no acepta la clave o el token, o no pueden ver este tablero: genera un token nuevo (guía, capítulo 8)",
        403: "ese token no tiene permiso para cambiar el tablero",
        404: "Trello no encuentra el tablero: revisa board.url en ai-project.json",
        429: "Trello pide esperar: lanza otra vez el workflow «board» dentro de un rato",
    }.get(code, "error de Trello")
    return f"{why} (HTTP {code} en {method} {path})"


def _board_code(url: str) -> str:
    found = re.fullmatch(r"https://trello\.com/b/([A-Za-z0-9]+)(/[^\s]*)?", url.strip())
    if not found:
        raise BoardError("board.url tiene que ser la dirección de un tablero, como https://trello.com/b/AbCd1234/mi-tablero")
    return found[1]


def _all_cards(api: _Trello, board: str) -> List[dict]:
    """También las archivadas: si no, se crearía otra tarjeta para cada tarea archivada."""
    cards: Dict[str, dict] = {}
    query = {"filter": "all", "fields": "name,desc,idList,closed", "limit": PAGE, "sort": "-id"}
    while True:
        page = api.call("GET", f"/boards/{board}/cards", query)
        new = {card["id"]: card for card in page if card["id"] not in cards}
        cards.update(new)
        if len(page) < PAGE:
            return list(cards.values())
        if not new:  # seguir sin haberlas visto todas crearía tarjetas repetidas
            raise BoardError(f"no se han podido leer todas las tarjetas del tablero (más de {PAGE})")
        query["before"] = min(new)


def sync(cards: List[Card], columns: Dict[str, str], url: str, link: str, env: Mapping[str, str]) -> List[str]:
    api, done = _Trello(env), []
    board = api.call("GET", f"/boards/{_board_code(url)}", {"fields": "name"})["id"]
    lists: Dict[str, str] = {}
    for item in api.call("GET", f"/boards/{board}/lists", {"filter": "open", "fields": "name"}):
        lists.setdefault(item["name"].strip().casefold(), item["id"])
    mine, existing = env.get("GITHUB_REPOSITORY_ID", ""), {}
    for card in sorted(_all_cards(api, board), key=lambda c: (bool(c.get("closed")), c["id"])):  # antes las abiertas, y de ellas la más antigua
        found = re.match(r"[A-Z][A-Z0-9_-]*-[0-9]{3,}(?![\w-])", card["name"].strip())
        owner = re.search(r"\[aps:([0-9]+)\]", card.get("desc") or "")
        if found and (owner is None or owner[1] == mine):
            existing.setdefault(found[0], card)
    for column in dict.fromkeys(columns.values()):
        if column.strip().casefold() not in lists:
            lists[column.strip().casefold()] = api.call("POST", "/lists", body={"name": column, "idBoard": board, "pos": "bottom"})["id"]
            done.append(f"columna nueva: {column}")
    for card in cards:
        column = columns[card.status]
        target, now = lists[column.strip().casefold()], existing.get(card.id)
        if now is None:
            note = f"{link}{urllib.parse.quote(card.path)}\n\nEsta tarjeta la mueve el repositorio. Moverla a mano no cambia la tarea.\n\n[aps:{mine}]"
            api.call("POST", "/cards", body={"idList": target, "name": card.name, "desc": note, "pos": "bottom"})
            done.append(f"{card.id}: tarjeta nueva en «{column}»")
            continue
        change = {} if now.get("closed") else {k: v for k, v in (("idList", target), ("name", card.name)) if now.get(k) != v}
        if change:
            api.call("PUT", f"/cards/{now['id']}", body=change)
            done.append(f"{card.id}: " + (f"pasa a «{column}»" if "idList" in change else "nombre actualizado"))
    return done
