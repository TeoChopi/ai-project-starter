# 8. Ver las tareas en Trello (opcional)

[⬅ Referencia rápida](07-referencia-rapida.md) · [Índice](README.md)

Las tareas viven en el repositorio, y `PROGRESS.md` ya tiene su tablero. Si además quieres verlas en Trello, por ejemplo para seguirlas desde el móvil o enseñárselas a alguien que no usa GitHub, este capítulo lo activa. Si no lo necesitas, sáltatelo: no cambia nada más.

---

## 8.1 Cómo funciona

```mermaid
flowchart LR
    T["📄 Cambia el estado<br/>de una tarea"] -- "push" --> S["🔔 board-signal<br/>solo avisa"]
    S --> B["🔒 board<br/>código de main"]
    B -- "crea o mueve<br/>la tarjeta" --> K["📋 Trello"]

    classDef paso fill:#dbeafe,stroke:#1d4ed8,color:#0f172a
    classDef lock fill:#fee2e2,stroke:#b91c1c,color:#0f172a
    class T,S,K paso
    class B lock
```

- **Va en un solo sentido**, del repositorio a Trello. Mover una tarjeta no cambia la tarea ni aprueba nada; se recoloca la próxima vez que cambie alguna tarea.
- **Se actualiza al subir el cambio a GitHub**, no al guardar el fichero en tu ordenador.
- **Solo toca sus tarjetas**, las que empiezan por el ID de una tarea (`TASK-001 · …`). Puedes tener otras en el mismo tablero, y también las de otro proyecto: cada tarjeta lleva al final de su descripción una marca como `[aps:123456]`, que dice de qué repositorio es. No la borres si compartes el tablero.
- **Respeta lo demás que escribas.** El nombre y la columna los pone el repositorio; el resto de la descripción, los comentarios y las etiquetas son tuyos. Una tarjeta archivada se queda archivada, y nunca se borra ninguna.

---

## 8.2 Antes de empezar

⚠️ **El token de Trello abre toda la cuenta que lo crea**, no solo este tablero. Por eso se guarda en un sitio de GitHub que solo puede usar la rama `main`. Ese sitio existe en los repositorios públicos; en los privados, hace falta un plan de pago (GitHub Pro o superior). Con un repositorio privado y una cuenta gratuita, no lo actives.

Quien administra el repositorio puede abrir ese sitio a otras ramas. Si el agente usa tu sesión de `gh`, eres tú quien lo frena: no le apruebes un `gh api` que no entiendas.

💡 Si tienes otros tableros que no quieres arriesgar, crea una cuenta de Trello aparte, invítala solo a este tablero y genera el token con ella.

Necesitas:

- El proyecto ya subido a GitHub y protegido ([capítulo 2](02-instalacion.md)).
- Un tablero de Trello. Puede estar vacío: las columnas que falten se crean solas.

---

## 8.3 Actívalo

🧑 Todo esto lo haces tú, en tu terminal.

**1. Elige Trello.** En un proyecto nuevo, Copier te lo pregunta al crearlo. En uno que ya tienes, en una rama:

```text
$ git switch main && git pull
$ git switch -c chore/tablero
$ copier update --trust
```

Responde **Trello** cuando pregunte por el tablero y pega su dirección, sin nada detrás del nombre: `https://trello.com/b/AbCd1234/mi-tablero`. Sube la rama, abre la PR, ponle la etiqueta y fusiónala.

**2. Prepara el sitio del token.** Con la PR ya fusionada:

```text
$ git switch main && git pull
$ python3 scripts/aps.py github --apply
```

Crea en GitHub el entorno `tablero`, que solo puede usar `main`. Compruébalo antes de guardar nada en él, pidiéndole a GitHub que lo use desde otra rama:

```text
$ git push origin main:prueba-tablero
$ gh workflow run board.yml --ref prueba-tablero
$ gh run list --workflow board.yml --branch prueba-tablero
```

✅ Pasados unos segundos, esa ejecución sale **en rojo**, con el mensaje `Branch "prueba-tablero" is not allowed to deploy to tablero`. ⚠️ Si se queja de que falta `BOARD_KEY`, es que ha podido entrar: no sigas, y ejecuta `python3 scripts/aps.py doctor`.

Borra la rama de prueba: `git push origin --delete prueba-tablero`.

**3. Crea la clave y el token en Trello.**

- **La clave:** entra en [trello.com/apps/admin](https://trello.com/apps/admin) y crea un Power-Up (el nombre da igual; es un requisito de Trello). En su pestaña **Trello Auth**, pulsa **Generate a new API Key** y cópiala.
- **El token:** abre esta dirección con tu clave al final, pulsa **Allow** y copia lo que aparece:

```text
https://trello.com/1/authorize?expiration=never&scope=read,write&response_type=token&name=tablero&key=TU_CLAVE
```

Con `expiration=30days` el token caduca al mes: es más seguro, pero tendrás que renovarlo.

**4. Guárdalos.** Cada comando te pide que pegues el valor, así que no queda escrito en el historial de la terminal:

```text
$ gh secret set BOARD_KEY --env tablero
$ gh secret set BOARD_TOKEN --env tablero
```

⚠️ No olvides `--env tablero`. Sin él, el secreto queda a la vista de cualquier rama. Y no pegues el token en el chat del agente.

**5. Compruébalo y lánzalo.**

```text
$ python3 scripts/aps.py doctor
$ gh workflow run board.yml
```

✅ `doctor` dice «Tablero: solo main puede usar su token» y no avisa de nada más del tablero. En un minuto, las tareas aparecen en Trello. A partir de ahora se actualiza solo.

---

## 8.4 En qué columna sale cada tarea

| Estado | Columna |
|---|---|
| `backlog` | Backlog |
| `needs_definition` | Por definir |
| `ready` | Lista para empezar |
| `in_progress` | En curso |
| `automated_validation` | Validación automática |
| `human_review` | Revisión humana |
| `done` | Hecho |
| `blocked` | Bloqueado |

- **Salen las tareas que ya están en `main`.** Las de una spec sin fusionar todavía no aparecen.
- **Mientras se trabaja en una tarea**, su estado está en una rama. Si varias la cambian, cuenta el cambio más reciente.
- **«Lista para empezar» y «Hecho» solo salen de `main`**, porque son decisiones tuyas. Una tarea que has cerrado en su rama se queda en «Revisión humana» hasta que fusionas la PR. Y una que ya está en «Hecho» no vuelve atrás por lo que diga una rama.

Para ver lo mismo en la terminal, sin enviar nada: `git fetch --prune && python3 scripts/aps.py board`.

**¿Prefieres otras columnas?** Cambia los nombres en `ai-project.json → board.columns`. Varios estados pueden ir a la misma, por ejemplo si solo quieres «Por hacer», «En curso» y «Hecho».

---

## 8.5 Qué sale de tu repositorio

De cada tarea: el ID, el título, el estado y un enlace al fichero, que lleva el nombre del repositorio. Nada más: ni la descripción, ni los criterios, ni el código. Quien vea el tablero verá los títulos, así que no pongas en ellos nada confidencial.

---

## 8.6 Si usas otra herramienta

Solo se incluye el conector de Trello. Lo que decide en qué estado está cada tarea no depende de él: para Jira, Linear u otra herramienta hay que escribir un fichero en `scripts/connectors/`. El [README de esa carpeta](../../scripts/connectors/README.md) explica qué tiene que hacer.

---

## 8.7 Si algo falla

Mira la última ejecución del workflow **board** en la pestaña **Actions** de GitHub. El error dice qué pasa:

| Mensaje | Qué hacer |
|---|---|
| `falta el secreto BOARD_KEY` (o `BOARD_TOKEN`) | Repite el paso 4, con `--env tablero` |
| `Trello no acepta la clave o el token` | El token ha caducado, lo has revocado o su cuenta no está en el tablero. Genera otro y repite el paso 4 |
| `Trello no encuentra el tablero` | Revisa `ai-project.json → board.url` |
| `Branch "…" is not allowed to deploy to tablero` | Alguien ha lanzado **board** desde otra rama. Es la protección: lánzalo desde `main` |
| `leer las ramas sin fusionar tarda demasiado` | Borra las ramas que ya no uses. Mientras tanto, el tablero solo enseña lo que hay en `main` |
| No hay ninguna ejecución de **board** | ¿Están los dos ficheros `board*.yml` en `main`? Si has cambiado `task_dirs`, cambia también las rutas de `board-signal.yml` |
| Una tarjeta se ha quedado en «En curso» | Si borraste su rama sin fusionarla, nadie ha avisado. Ejecuta `gh workflow run board.yml` |

**Para quitarlo:** `copier update --trust`, responde **No** a la pregunta del tablero y fusiona la PR. Después borra el entorno `tablero` en GitHub (**Settings → Environments**) y revoca el token en tu cuenta de Trello, en el apartado **Applications**.

---

[⬅ Referencia rápida](07-referencia-rapida.md) · [Índice](README.md)
