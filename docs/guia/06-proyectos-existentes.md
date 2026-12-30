# 6. Proyectos que ya existen

[⬅ Cuando algo va mal](05-cuando-algo-va-mal.md) · [Índice](README.md) · [Siguiente: Referencia rápida ➡](07-referencia-rapida.md)

Hasta ahora has creado proyectos desde cero. Este capítulo cubre los otros tres casos que te vas a encontrar:

| Caso | Apartado |
|---|---|
| Llegas a un proyecto que **ya usa** la plantilla (por ejemplo, entras en un equipo) | 6.1 |
| Un proyecto pasa de una sola persona **a un equipo** | 6.2 |
| Sale una **versión nueva** de la plantilla y quieres sus mejoras | 6.3 |
| Tienes un proyecto **con código** y quieres empezar a usar la plantilla | 6.4 |

---

## 6.1 Te incorporas a un proyecto que ya usa la plantilla

```mermaid
flowchart LR
    A["1 · Clonas<br/>el repositorio"] --> B["2 · Preparas<br/>tu ordenador"] --> C["3 · Lees dónde<br/>está el proyecto"] --> D["4 · Primera sesión:<br/>solo preguntas"] --> E(["5 · 🚦 Te hacen<br/>aprobador"])

    classDef tu fill:#dbeafe,stroke:#1d4ed8,color:#0f172a
    classDef puerta fill:#fef3c7,stroke:#b45309,color:#0f172a
    class A,B,C,D tu
    class E puerta
```

### 1 · Clona el repositorio

```text
$ cd ~/proyectos
$ git clone https://github.com/<owner>/<proyecto>.git
$ cd <proyecto>
```

### 2 · Prepara tu ordenador

Necesitas las mismas herramientas que en el [capítulo 2](02-instalacion.md) (paso 0), **salvo Copier**: el proyecto ya está creado. Después:

```text
$ pipx install pre-commit
$ pre-commit install
$ python3 scripts/aps.py verify
```

✅ `verify` termina en `Resultado: PASS`. Si falla, pregunta al equipo **antes** de cambiar nada: puede que falte algo en tu ordenador (un SDK, una variable de entorno).

### 3 · Lee dónde está el proyecto

No hace falta leerlo todo. En este orden:

| Fichero | Qué te cuenta |
|---|---|
| `PROGRESS.md` → **Ahora** y **Tablero** | Qué se está haciendo y qué tareas hay |
| `docs/00-context/project-brief.md` | De qué va el proyecto |
| `DECISIONS.md` | Por qué las cosas son como son |
| `docs/INDEX.md` | Dónde está cada documento |

### 4 · Primera sesión: solo preguntas

Abre `claude` y pregúntale, sin asignarle ninguna tarea:

> Explícame el estado del proyecto, las decisiones importantes que se han tomado y qué tareas hay pendientes.

💡 **Por qué es seguro**: sin una tarea asignada, `AGENTS.md` solo le deja leer, analizar y proponer. Es la mejor forma de ponerte al día sin riesgo de que cambie nada.

### 5 · 🚦 Que te hagan aprobador

Para poder aprobar PR, alguien que **ya** es aprobador tiene que añadirte. Basta un comando, en una rama, que cambia a la vez `ai-project.json` y `.github/CODEOWNERS`:

```text
$ git switch -c chore/aprobador-luis
$ python3 scripts/aps.py approvers add luis
Aprobación: modo solo · aprobadores ['ana', 'luis'].
Siguiente: commit en una rama y PR; la aprueba alguien que ya sea aprobador (la puerta lee la lista de main).
$ git commit -am "chore: luis aprueba"
$ git push -u origin chore/aprobador-luis
```

Para quitar a alguien: `aps.py approvers remove <usuario>`. Pasa a `approval.former_approvers`: ya no puede aprobar, pero lo que aprobó sigue valiendo.

Además, el dueño del repositorio te da acceso de escritura en GitHub: **Settings → Collaborators → Add people**.

```mermaid
sequenceDiagram
    actor L as 🧑 Luis (nuevo)
    actor A as 🧑 Ana (aprobadora)
    participant GH as GitHub

    L->>GH: PR que añade a Luis (aps.py approvers add)
    GH-->>A: approval-gate ❌ (toca ai-project.json)
    A->>GH: revisa y aprueba
    GH-->>A: approval-gate ✅
    A->>GH: Merge
    Note over L,GH: Desde ahora, Luis puede aprobar
```

💡 **Por qué Luis no puede aprobar su propia PR de alta**: `approval-gate` lee la lista de aprobadores de la rama `main`, no de la PR. Si la leyera de la PR, cualquiera podría añadirse a sí mismo y aprobarse en el mismo paso.

---

## 6.2 De «yo solo» a «equipo»

Si empezaste solo y ahora sois varias personas, cambia el modo de aprobación. En modo equipo, la aprobación deja de ser una etiqueta y pasa a ser una **revisión de GitHub** de otra persona.

```mermaid
flowchart LR
    A["1 · aps.py approvers<br/>mode team, en una PR"] --> B(["🚦 La apruebas con la<br/>etiqueta (aún en solo)"]) --> C["2 · Merge"] --> D["3 · aps.py github<br/>--apply"]

    classDef tu fill:#dbeafe,stroke:#1d4ed8,color:#0f172a
    classDef puerta fill:#fef3c7,stroke:#b45309,color:#0f172a
    class A,C,D tu
    class B puerta
```

1. 🧑 En una rama, añade a las personas y cambia el modo:

   ```text
   $ git switch -c chore/modo-equipo
   $ python3 scripts/aps.py approvers add luis marta
   $ python3 scripts/aps.py approvers mode team --min 1
   $ git commit -am "chore: modo equipo"
   $ git push -u origin chore/modo-equipo
   ```

   Si prefieres que valga la aprobación de **cualquier** persona del equipo distinta del autor de la PR, deja la lista de aprobadores vacía (`approvers remove` de todos).

2. Abre la PR, apruébala con la etiqueta (todavía estás en modo solo) y fusiónala.
3. Vuelve a `main` (`git switch main && git pull`) y ajusta la protección de GitHub: `python3 scripts/aps.py github --apply`. El ruleset pasa a pedir una aprobación de code owners y a descartar las aprobaciones antiguas cuando llega un commit nuevo.

⚠️ Hazlo en este orden. Si cambias antes el ruleset, tu PR de configuración ya necesitará la revisión de otra persona.

✅ En la siguiente PR, `approval-gate` dice `Faltan aprobaciones: 0/1 …` hasta que alguien del equipo pulsa **Approve**.

---

## 6.3 Actualizar a una versión nueva de la plantilla

La plantilla mejora con el tiempo: reglas nuevas, correcciones de seguridad, capítulos de esta guía. Cada versión publicada lleva una etiqueta de git (`v2.1.0`, `v2.2.0`…), y Copier sabe traer los cambios a tu proyecto **sin pisar tu trabajo**.

### Cómo lo hace

```mermaid
flowchart LR
    V1["📦 Plantilla<br/>v2.0.0<br/>(con la que creaste)"] -- "¿qué ha cambiado?" --> V2["📦 Plantilla<br/>v2.1.0<br/>(la nueva)"]
    V2 -- "aplica solo<br/>esas diferencias" --> P["📁 Tu proyecto<br/>(con tu trabajo)"]

    classDef tpl fill:#f1f5f9,stroke:#64748b,color:#0f172a
    classDef tuyo fill:#dcfce7,stroke:#15803d,color:#0f172a
    class V1,V2 tpl
    class P tuyo
```

Copier compara la versión con la que creaste el proyecto (la apunta en `.copier-answers.yml`) con la nueva, y aplica **solo las diferencias**. Lo que tú hayas escrito se queda.

Además, hay ficheros que **nunca** toca en una actualización, porque son tu trabajo:

| Nunca se actualizan | Por qué |
|---|---|
| `README.md`, `PROGRESS.md`, `DECISIONS.md`, `CHANGELOG.md` | Son de tu proyecto |
| Los documentos de `docs/00-context/` a `docs/07-operations/` | Tu producto, tu diseño, tu arquitectura |
| `docs/06-delivery/epics.json` y las tareas | Tu backlog |

### Paso a paso

🧑 En una **terminal normal**, no dentro de Claude Code:

```text
$ git switch main
$ git pull
$ git switch -c chore/plantilla-2.1.0
$ copier update --trust
Updating to template version 2.1.0
```

Copier se queda con la **última versión publicada**. Para ir a una concreta, añade `--vcs-ref v2.1.0`. Después vuelve a ejecutar `aps.py init` con las respuestas que guardaste al crear el proyecto, y verás el mensaje `Proyecto MI-APP inicializado (…)`.

Mira qué ha cambiado (salida real, de un proyecto creado con la 2.0.0):

```text
$ git status --short
 M .copier-answers.yml
 M .github/workflows/governance.yml
 M AGENTS.md
 M VERSION
 M ai-project.json
 M docs/INDEX.md
 M examples/rafal-running/ai-project.json
 M scripts/aps.py
 M scripts/apslib/__init__.py
 M scripts/apslib/policy.py
 M scripts/apslib/project.py
 M scripts/apslib/reports.py
 M scripts/apslib/rules.py
 M scripts/ci/approval_gate.py
 M scripts/tests/test_approval_gate.py
 M scripts/tests/test_validator.py
?? docs/guia/
?? scripts/apslib/links.py
```

✅ Sin conflictos: pasa directamente a «Termina la actualización».

### Si hay conflictos

Si tú y la plantilla habéis cambiado **las mismas líneas** de un fichero, Copier no elige por ti: deja las dos versiones marcadas. `git status` marca el fichero con `UU`. Este es un conflicto **real**, en `docs/INDEX.md`:

```text
<<<<<<< before updating
| Ver el tablero del equipo | `PROGRESS.md` | Cada mañana |
=======
| Aprender a usar el sistema (personas) | `guia/README.md` | Antes de empezar, o si te pierdes |
>>>>>>> after updating
```

| Bloque | Qué es |
|---|---|
| Entre `<<<<<<< before updating` y `=======` | Lo que tenías tú |
| Entre `=======` y `>>>>>>> after updating` | Lo que trae la plantilla |

🧑 Edita el fichero y deja lo que quieras conservar (aquí, las dos filas) y **borra las tres líneas de marcas**. Luego:

```text
$ git add docs/INDEX.md
```

✅ No queda ninguna marca en el proyecto:

```text
$ git grep -n "<<<<<<<"
```

no muestra nada.

### Termina la actualización

```text
$ python3 scripts/aps.py verify
$ python3 -m unittest discover -s scripts/tests -t scripts/tests
$ git add -A
$ git commit -m "chore: actualiza la plantilla a la 2.1.0"
$ git push -u origin chore/plantilla-2.1.0
```

Abre la PR. Como toca guardarraíles (`scripts/`, `AGENTS.md`…), `approval-gate` te pedirá la etiqueta. Antes de ponerla, lee qué trae la versión en el registro de cambios de la plantilla (`.template/CHANGELOG.md`, en su repositorio) y comprueba que `ai-project.json → approval.approvers` sigue teniendo a tu gente.

**Si vienes de la 2.2.0 o anterior**, la actualización trae `.github/workflows/product.yml`, que compila y prueba tu producto en cada PR. Sigue este orden:

1. En esta misma PR, comprueba que `verify.commands` tiene tus comandos. Los tests van en el último, y compilar y lint, en otro aparte: el ejemplo antiguo de la guía lo juntaba todo. Prepara también en `product.yml` lo que necesiten (capítulo 2, paso 7). Desde ahora ese fichero es tuyo: Copier no lo vuelve a tocar. Si `verify.commands` está vacío y ya tienes tareas terminadas, `product` sale en rojo.
   - ¿Tienes tests en rojo esperando su implementación? La tarea que debe hacerlos pasar tiene que citar la de tests en `dependency_ids`.
2. Fusiona la PR.
3. Ejecuta `python3 scripts/aps.py github --apply`, para que `main` exija también el check `product`.
4. En las PR que ya tuvieras abiertas, fusiona `main`. Si no, se quedarán esperando ese check.

⚠️ `copier update` necesita el árbol de trabajo limpio. Si tienes cambios sin commit, verás:

```text
Destination repository is dirty; cannot continue. Please commit or stash your local changes and retry.
```

⚠️ Si lo lanzas desde Claude Code, falla a propósito, porque `aps.py init` solo lo ejecuta una persona:

```text
init cambia la configuración protegida y solo lo ejecuta una persona, no un agente.
```

💡 **Proyectos creados con la 2.0.0**: su `README.md` es el de la plantilla, porque la separación de READMEs llegó en la 2.1.0, y Copier nunca actualiza `README.md`. Sustitúyelo tú por uno propio con el nombre de tu proyecto.

---

## 6.4 Traer la plantilla a un proyecto que ya tiene código

La plantilla está pensada para empezar de cero, pero puedes adoptarla en un proyecto en marcha. El código no cambia: lo que añades es la forma de trabajar.

```mermaid
flowchart TD
    subgraph L["💻 En tu ordenador"]
        direction LR
        A["1 · Commit<br/>y rama nueva"] --> B["2 · copier copy<br/>en tu carpeta"] --> C["3 · Recuperas<br/>lo tuyo"] --> D["4 · Tu build<br/>en verify"]
    end
    subgraph G["🌐 En GitHub y con el agente"]
        direction LR
        E(["5 · 🚦 Primera PR:<br/>revisión a fondo"]) --> F["6 · Proteges<br/>el repositorio"] --> H["7 · 🤖 /iniciar y<br/>/arquitectura"]
    end
    L --> G

    classDef tu fill:#dbeafe,stroke:#1d4ed8,color:#0f172a
    classDef agente fill:#dcfce7,stroke:#15803d,color:#0f172a
    classDef puerta fill:#fef3c7,stroke:#b45309,color:#0f172a
    class A,B,C,D,F tu
    class E puerta
    class H agente
```

**1 · Guarda todo y crea una rama.** Si algo sale mal, podrás volver atrás.

```text
$ cd ~/proyectos/mi-app
$ git status
$ git switch -c chore/adoptar-ai-project-starter
```

✅ `git status` no muestra cambios sin commit.

**2 · Copia la plantilla encima** (fíjate en el punto final: significa «aquí»):

```text
$ copier copy --trust gh:<owner>/ai-project-starter .
```

Responde a las tres preguntas como en el capítulo 2. Después, por cada fichero que ya exista, Copier pregunta:

```text
 Overwrite .gitignore? (Y/n)
```

⚠️ **La respuesta por defecto es sí.** Si pulsas Enter sin pensar, sustituye tu fichero por el de la plantilla. Responde `n` a todos los que sean tuyos. Tu `README.md` está a salvo: Copier nunca lo sustituye (salida real):

```text
  conflict  README.md
      skip  README.md
```

**3 · Recupera lo tuyo si se ha pisado algo.** Mira qué ha cambiado y deshaz lo que no quieras:

```text
$ git status
$ git diff .gitignore
$ git restore .gitignore
```

Si tu `.gitignore` o tu `CODEOWNERS` tenían cosas importantes, combínalos a mano con los de la plantilla en lugar de elegir uno de los dos.

**4 · Dile cómo se compila y se prueba.** Rellena `verify.commands` en `ai-project.json` (capítulo 2, paso 7) con los comandos que ya usáis, y prepara en `.github/workflows/product.yml` lo que necesiten para ejecutarse en GitHub.

✅ `python3 scripts/aps.py verify` termina en `Resultado: PASS`.

**5 · 🚦 La primera PR.** Súbela y ábrela. En esta PR, y **solo** en esta, `approval-gate` avisa:

```text
La rama base no tiene aps: se usan los scripts de la PR (solo en la primera adopción).
```

💡 **Por qué importa**: normalmente la puerta usa el código de `main`, en el que ya confías. Aquí `main` aún no tiene la plantilla, así que la puerta se revisa a sí misma. Mira esta PR con más cuidado que ninguna, sobre todo `.github/` y `scripts/`.

**6 · Protege el repositorio** con `python3 scripts/aps.py github --apply`, como en el capítulo 2 (paso 5), y comprueba con `python3 scripts/aps.py doctor`.

⚠️ **¿Fusionáis en `develop` y no en `main`?** Pon antes `develop` como rama principal en GitHub (**Settings → General → Default branch**). La protección se aplica a esa rama, y `approval-gate` compara siempre con ella.

**7 · Que el agente describa lo que ya existe.** Rellena el brief (`docs/00-context/project-brief.md`) contando qué hace hoy la app, deja en `docs/00-context/material/` lo que tengáis (documentación, capturas) y lanza:

```text
/iniciar
/arquitectura
```

🤖 Con `/arquitectura`, el agente lee el código y documenta la arquitectura **actual**: módulos, datos, decisiones. Tú la apruebas como cualquier otro documento.

💡 **No hace falta especificar lo que ya existe.** Las funcionalidades nuevas siguen el ciclo normal. Cuando toques una parte antigua, la spec describe **el cambio**, no toda esa parte.

---

[⬅ Cuando algo va mal](05-cuando-algo-va-mal.md) · [Índice](README.md) · [Siguiente: Referencia rápida ➡](07-referencia-rapida.md)
