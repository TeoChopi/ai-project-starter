# 2. Instalación desde cero

[⬅ Conceptos](01-conceptos.md) · [Índice](README.md) · [Siguiente: Tutorial ➡](03-tutorial.md)

Al terminar este capítulo tendrás un proyecto nuevo, subido a GitHub y protegido, listo para trabajar con agentes. Calcula unos 30 minutos la primera vez.

Este es el camino completo. Cada etapa tiene una comprobación ✅: no pases a la siguiente hasta que la tuya salga bien.

```mermaid
flowchart TD
    subgraph L1["💻 En tu ordenador"]
        direction LR
        A["0️⃣ Herramientas"] --> B["1️⃣ Copier"] --> C["2️⃣ Generar<br/>el proyecto"] --> D["3️⃣ Guardar<br/>en git"]
    end
    subgraph W["🌐 GitHub"]
        direction LR
        E["4️⃣ Subir<br/>el proyecto"] --> F["5️⃣ Proteger<br/>el repositorio"] --> G["6️⃣ Probar<br/>la protección"]
    end
    subgraph L2["💻 En tu ordenador"]
        direction LR
        H["7️⃣ Preparar<br/>tu ordenador"] --> I["🎉 Listo para<br/>el tutorial"]
    end
    L1 --> W --> L2

    classDef local fill:#dbeafe,stroke:#1d4ed8,color:#0f172a
    classDef web fill:#fef3c7,stroke:#b45309,color:#0f172a
    classDef fin fill:#dcfce7,stroke:#15803d,color:#0f172a
    class A,B,C,D,H local
    class E,F,G web
    class I fin
```


---

## 0️⃣ Comprueba tus herramientas

🧑 Abre una terminal y ejecuta cada comando. Todos deben mostrar una versión.

```text
$ git --version
git version 2.x.x

$ python3 --version
Python 3.x.x

$ claude --version
2.x.x (Claude Code)
```

Los números serán los de tu instalación; lo importante es que no salga un error. Python debe ser 3.9 o superior, y git, 2.38 o superior. Claude Code, 2.1.295 o superior: con una versión anterior, si un hook falla, la acción sigue adelante en lugar de bloquearse. Se actualiza con `claude update`.

| Si falla… | Instálalo así (Mac) |
|---|---|
| `git` | `xcode-select --install` |
| `python3` | `brew install python` |
| `claude` | Sigue las instrucciones de instalación de Claude Code en docs.claude.com |
| `brew` | Instala Homebrew desde brew.sh |

También necesitas una **cuenta de GitHub**. Apunta tu usuario: es el nombre que aparece en la dirección de tu perfil, `github.com/<tu-usuario>`.

✅ Los tres comandos muestran una versión y conoces tu usuario de GitHub.

### Opcional: Pencil, para diseñar pantallas

Si tu proyecto tiene interfaz, el diseño se hace en **Pencil** (pencil.dev): un lienzo de diseño que el agente puede leer y dibujar a través de su MCP. Los diseños se guardan como ficheros `.pen` dentro del proyecto, junto al código.

1. Instala Pencil desde pencil.dev (aplicación de escritorio o extensión de tu editor).
2. Normalmente se conecta solo a Claude Code al instalarlo. Si no, sigue su guía de integración con Claude Code.
3. Comprueba la conexión: abre `claude`, escribe `/mcp` y busca `pencil` en la lista, conectado.

✅ `/mcp` muestra `pencil`. Si no instalas Pencil, no pasa nada: `/diseno` describe las pantallas con texto y diagramas.

---

## 1️⃣ Instala Copier

💡 **Qué es Copier**: un programa que crea un proyecto a partir de una plantilla. Además recuerda de qué versión de la plantilla salió tu proyecto, así que más adelante podrás traer las mejoras con un solo comando.

```text
$ brew install pipx
$ pipx ensurepath
$ pipx install copier
```

⚠️ Después de `pipx ensurepath`, **cierra la terminal y abre una nueva**. Si no, el comando `copier` no se encontrará.

```text
$ copier --version
copier 9.x.x
```

✅ `copier --version` muestra una versión.

---

## 2️⃣ Genera el proyecto

🧑 Ve a la carpeta donde guardas tus proyectos y lanza Copier. Cambia `<owner>` por el usuario de GitHub dueño de la plantilla y `mi-app` por el nombre de tu proyecto (minúsculas y guiones).

```text
$ cd ~/proyectos
$ copier copy --trust gh:<owner>/ai-project-starter mi-app
```

```mermaid
flowchart LR
    T["📦 Plantilla<br/>en GitHub"] -- "copier copy" --> Q["❓ 4 preguntas"]
    Q --> G["📁 Carpeta mi-app<br/>con todos los ficheros"]
    G -- "--trust: ejecuta<br/>aps.py init" --> C["⚙️ Configurada<br/>con tus respuestas"]

    classDef paso fill:#dbeafe,stroke:#1d4ed8,color:#0f172a
    class T,Q,G,C paso
```

| Parte del comando | Para qué sirve |
|---|---|
| `copier copy` | Crear un proyecto nuevo desde una plantilla |
| `--trust` | Permitir que la plantilla, al terminar, ejecute el script que configura el proyecto con tus respuestas. Sin esto, Copier no lo ejecuta |
| `gh:<owner>/ai-project-starter` | Dónde está la plantilla: un repositorio de GitHub |
| `mi-app` | La carpeta que se va a crear. No debe existir |

Copier te hará cuatro preguntas:

| Pregunta | Qué responder | Ejemplo |
|---|---|---|
| Clave del proyecto | Nombre corto en MAYÚSCULAS. Se usa en IDs y configuración | `MI-APP` |
| ¿Quién aprueba? | **Yo solo** si trabajas solo. **Un equipo** si otras personas revisarán | Yo solo |
| Aprobadores | Tu usuario de GitHub (o los del equipo, separados por comas) | `mi-usuario` |
| ¿Tablero externo? | **No**, si es tu primera vez. Se puede activar cuando quieras ([capítulo 8](08-tablero.md)) | No |

Al final verás esto (salida real):

```text
 > Running task 1 of 1: python3 scripts/aps.py init --project-id MI-APP --approval solo --approver mi-usuario
Proyecto MI-APP inicializado (aprobación: solo; aprobadores: ['mi-usuario']).
Siguiente: configura la protección de la rama principal (docs/07-operations/repository-setup.md).
```

Comprueba que todo está en orden con el validador del proyecto:

```text
$ cd mi-app
$ python3 scripts/aps.py status
Tareas: ninguna todavía.

$ python3 scripts/aps.py validate
AVISO: docs/02-product/business-rules.md:13: BR-001 es una fila de ejemplo de la plantilla: sustitúyela o bórrala (no ocupa el ID)
AVISO: docs/02-product/functional-requirements.md:25: FR-001 es una fila de ejemplo de la plantilla: sustitúyela o bórrala (no ocupa el ID)
AVISO: docs/02-product/non-functional-requirements.md:15: NFR-001 es una fila de ejemplo de la plantilla: sustitúyela o bórrala (no ocupa el ID)
…
OK: 0 tarea(s) válidas (9 aviso(s); validador: jsonschema)
```

(Al final puede poner `validador: interno` en lugar de `jsonschema`: depende de si tienes instalada esa librería de Python. Los dos validan lo mismo.)

💡 Los **avisos** son normales en un proyecto recién creado: te recuerdan que los documentos tienen filas de ejemplo por rellenar. Lo importante es la última línea: `OK`. Solo los **errores** (`ERROR:`) impiden avanzar.

✅ Ves `Proyecto MI-APP inicializado` y `aps.py validate` termina en `OK`.

---

## 3️⃣ Guarda el proyecto en git

```text
$ git init -b main
$ git add -A
$ git commit -m "chore: proyecto desde AI Project Starter"
```

| Comando | Qué hace |
|---|---|
| `git init -b main` | Convierte la carpeta en un repositorio git, con `main` como rama principal |
| `git add -A` | Prepara todos los ficheros para guardarlos |
| `git commit -m "…"` | Los guarda en un primer commit, con un mensaje |

✅ `git log --oneline` muestra un commit.

---

## 4️⃣ Súbelo a GitHub

🧑 En la web de GitHub:

1. Pulsa **+** (arriba a la derecha) → **New repository**.
2. **Repository name**: el mismo que tu carpeta, `mi-app`.
3. Elige **Public** o **Private**. ⚠️ Con una cuenta gratuita, un repositorio **privado** no puede proteger su rama principal (GitHub lo reserva a los planes de pago): las comprobaciones avisarán, pero no impedirán fusionar. Si quieres la protección completa sin pagar, elige **Public**.
4. ⚠️ **No marques** «Add a README file», «.gitignore» ni «license». El repositorio debe crearse **vacío**: esos ficheros ya los trae tu proyecto y, si GitHub crea los suyos, el `push` será rechazado.
5. Pulsa **Create repository**.

Después, en la terminal (cambia `<tu-usuario>`):

```text
$ git remote add origin https://github.com/<tu-usuario>/mi-app.git
$ git push -u origin main
```

✅ En la pestaña **Actions** de tu repositorio aparece una ejecución llamada **governance**. En unos minutos se pone en verde ✔️.

---

## 5️⃣ Protege el repositorio

💡 **Por qué es imprescindible**: el CI *detecta* lo que necesita tu aprobación, pero solo GitHub puede *impedir* que se incorpore sin ella. Sin este paso, las comprobaciones avisan, pero no bloquean nada.

Un comando lo configura por ti: crea la etiqueta `human-approved` (tu forma de aprobar si trabajas solo) y el ruleset `proteger-main` (nada entra en `main` sin PR, comprobaciones en verde y tu aprobación). Usa tu sesión de `gh`, así que primero inicia sesión:

```text
$ brew install gh
$ gh auth login
```

Primero, sin cambiar nada, mira qué va a hacer:

```text
$ python3 scripts/aps.py github
```

Te enseña los pasos y el ruleset completo. Si te parece bien, aplícalo:

```text
$ python3 scripts/aps.py github --apply
```

El ruleset depende de cómo trabajes (lo lee de `ai-project.json → approval.mode`):

```mermaid
flowchart TD
    Q{"¿Quién aprueba<br/>en este proyecto?"}
    Q -- "Yo solo" --> S["0 aprobaciones en GitHub<br/>Apruebas con la etiqueta<br/>human-approved"]
    Q -- "Un equipo" --> T["≥ 1 aprobación<br/>+ revisión de code owners<br/>+ se descartan las antiguas"]
    S --> C["En los dos casos:<br/>sin push forzado · sin borrar main<br/>checks: validate, secrets, product,<br/>approval-gate, dependency-review"]
    T --> C

    classDef q fill:#fef3c7,stroke:#b45309,color:#0f172a
    classDef op fill:#dbeafe,stroke:#1d4ed8,color:#0f172a
    classDef comun fill:#dcfce7,stroke:#15803d,color:#0f172a
    class Q q
    class S,T op
    class C comun
```

💡 **Por qué 0 aprobaciones si trabajas solo**: GitHub no te deja aprobar tus propias PR. Si pusieras 1, nunca podrías fusionar nada. Tu aprobación es la etiqueta, y la comprueba el check `approval-gate`.

Queda un ajuste que el comando no hace: activa el **grafo de dependencias** en **Settings → Advanced Security → Dependency graph → Enable** (lo usa `dependency-review` para avisar de librerías con vulnerabilidades).

✅ Comprueba el resultado:

```text
$ python3 scripts/aps.py doctor
```

En la sección **GitHub** todo sale con ✅. Si prefieres hacerlo a mano desde la web, el paso a paso está en [`docs/07-operations/repository-setup.md`](../07-operations/repository-setup.md).

---

## 6️⃣ Prueba que la protección funciona

No te fíes: compruébalo con una PR de prueba que apruebe un documento.

```text
$ git switch -c prueba/proteccion
$ python3 scripts/aps.py approve docs/00-context/constraints.md
$ git push -u origin prueba/proteccion
$ gh pr create --fill
```

Después sigue esta secuencia:

```mermaid
sequenceDiagram
    actor Tú as 🧑 Tú
    participant PR as Pull request
    participant CI as approval-gate (CI)

    Note over PR,CI: La PR cambia un documento a "aprobado"
    PR->>CI: se ejecuta
    CI-->>PR: ❌ Falta la etiqueta human-approved
    Tú->>PR: añades la etiqueta
    PR->>CI: se vuelve a ejecutar
    CI-->>PR: ✅ Aprobado por ti
    Note over Tú,PR: Llega un commit nuevo a la PR
    PR->>CI: se ejecuta
    CI->>PR: quita la etiqueta
    CI-->>PR: ❌ Hay que revisar de nuevo
    Tú->>PR: cierras la PR sin fusionar
```

1. Sin etiqueta: `approval-gate` sale en **rojo** ❌.
2. Pones la etiqueta `human-approved`: en un minuto pasa a **verde** ✅.
3. Sube un commit más: `git commit --allow-empty -m "prueba" && git push`. La etiqueta **desaparece sola** y el check vuelve a **rojo** ❌.
4. Cierra la PR **sin fusionarla** (`gh pr close`) y vuelve a `main`: `git switch main && git branch -D prueba/proteccion`.

💡 **Por qué se quita la etiqueta**: tu aprobación vale para el código que has visto. Si llega código nuevo, tienes que volver a mirarlo.

✅ Los tres resultados coinciden con la secuencia.

---

## 7️⃣ Prepara tu ordenador

Tres ajustes recomendados. Solo hay que hacerlos una vez.

**a) Buscar secretos antes de cada commit.** Evita subir por error una contraseña o una clave.

```text
$ pipx install pre-commit
$ pre-commit install
pre-commit installed at .git/hooks/pre-commit
```

**b) Activar el sandbox de Claude Code.** Limita lo que pueden hacer los comandos del agente en tu ordenador. Dentro de Claude Code escribe `/sandbox` y actívalo. Más detalles en `SECURITY.md`.

**c) Decir cómo se compila y se prueba tu proyecto.** Abre `ai-project.json` y rellena `verify.commands`. El agente ejecutará estos comandos antes de dar algo por bueno, y GitHub los repetirá en cada PR (check `product`).

```json
"verify": {
  "commands": ["./gradlew lint assembleDebug", "./gradlew testDebugUnitTest"],
  "timeout_seconds": 900
}
```

Ese ejemplo es para Android; pon los comandos de tu proyecto. **Los tests, siempre en el último comando:** es el único que puede fallar cuando una tarea escribe los tests antes que el código ([tutorial](03-tutorial.md), paso 8).

Si otra herramienta también mira los tests, como la comprobación de tipos de TypeScript o de Python, fallará con ellos. Únela al último comando con `&&`:

| Proyecto | `commands` |
|---|---|
| Web con TypeScript | `["npm run lint", "npm run typecheck && npm test"]` |
| Python con tipos | `["ruff check .", "mypy . && pytest"]` |

`timeout_seconds` es el máximo de cada comando: súbelo si tu primera compilación tarda más de 15 minutos.

Si tus comandos necesitan instalar algo (un JDK, Node…), prepáralo en `.github/workflows/product.yml`. Trae los dos ejemplos comentados: quita las almohadillas del tuyo y pon tu versión.

⚠️ `ai-project.json` y `.github/` están protegidos: los editas **tú**. Si se lo pides al agente, un hook se lo impedirá.

✅ `python3 scripts/aps.py verify` ejecuta tus comandos y termina en `Resultado: PASS`.

**¿Aún no hay nada que compilar?** Déjalo vacío: `verify` dirá `SIN PRUEBAS DE PRODUCTO` y las PR no se bloquean. Rellénalo en la PR de la primera tarea que cree el proyecto, porque desde que haya una tarea terminada se considera un error.

**d) Repaso final.** Un comando revisa todo lo de este capítulo:

```text
$ python3 scripts/aps.py doctor
```

Te dice qué está bien (✅), qué conviene arreglar (⚠️) y qué falta (❌), con el comando para cada caso. Úsalo también cuando algo no funcione y no sepas por qué.

---

## Si algo falla

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| `copier: command not found` | La terminal no ve los programas de pipx | `pipx ensurepath`, cierra la terminal y abre otra |
| Copier no ejecuta la configuración | Falta `--trust` | Repite el paso 2 con `--trust` |
| `init cambia la configuración protegida y solo lo ejecuta una persona` | Has lanzado Copier desde dentro de Claude Code | Ejecútalo en una terminal normal |
| `project-id debe ir en MAYÚSCULAS` | La clave tiene minúsculas o espacios | Repite el paso 2 con una clave como `MI-APP` |
| `git push` rechazado | El repositorio de GitHub no estaba vacío | Crea otro sin README, .gitignore ni licencia |
| `error: src refspec main does not match any` | Tu rama se llama `master`: creaste el repositorio con `git init`, sin `-b main` | `git branch -M main` y repite el `push` |
| **governance** en rojo | Algún check falla | Abre la ejecución en **Actions**, mira qué paso falla y pídele a Claude Code que te lo explique |
| `Repositorio privado con GitHub Free: GitHub no permite rulesets` | Repositorio privado en una cuenta gratuita | Hazlo público (**Settings → Change visibility**) o usa un plan de pago. Si no, la puerta solo avisa |
| `aps.py github` falla con `HTTP 403` o `404` | `gh` no tiene permisos de administración en el repositorio | `gh auth login` con tu cuenta (la dueña del repositorio) |
| Haces la protección a mano y no encuentras un check | Nunca se ha ejecutado todavía | Espera a que pase el primer CI, o usa `aps.py github`, que no lo necesita |

---

[⬅ Conceptos](01-conceptos.md) · [Índice](README.md) · [Siguiente: Tutorial ➡](03-tutorial.md)
