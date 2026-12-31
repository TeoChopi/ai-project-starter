# AI Project Starter

Plantilla para crear proyectos de software en los que trabajas con agentes de IA (Claude Code) sin perder el control.

La idea es sencilla: **el agente propone y trabaja; tú decides**. La plantilla trae reglas para los agentes, y además las hace cumplir. Un agente no puede aprobar su propio trabajo, saltarse tests, leer secretos ni tocar las reglas, aunque se equivoque o alguien intente engañarlo.

Sirve para cualquier tecnología: apps Android, iOS o Kotlin Multiplatform, web, backend o automatizaciones.

> Este es el README **de la plantilla**. Cada proyecto que crees tendrá su propio README, con su nombre y sus primeros pasos.

> 📘 **¿Primera vez?** La [guía completa](/docs/guia/README.md) lo explica con diagramas: conceptos, instalación y un tutorial de una funcionalidad de principio a fin.

---

## Crear un proyecto nuevo, paso a paso

Calcula unos 20 minutos la primera vez. Haz los pasos en orden: cada uno depende del anterior.

### Antes de empezar: comprueba que tienes lo necesario

Abre una terminal y ejecuta estos comandos. Cada uno debería mostrar una versión; si alguno da error, instálalo antes de seguir.

```bash
git --version        # git
python3 --version    # Python 3.9 o superior
claude --version     # Claude Code 2.1.295 o posterior
brew --version       # Homebrew (en Mac), para instalar lo demás
```

También necesitas una cuenta de GitHub. Apunta tu **usuario de GitHub** (el que aparece en la URL de tu perfil, `github.com/<tu-usuario>`): lo usarás en el paso 2.

### Paso 1. Instala Copier

[Copier](https://copier.readthedocs.io) es la herramienta que crea tu proyecto a partir de esta plantilla. Además recuerda de qué versión salió, para que más adelante puedas recibir las mejoras de la plantilla.

```bash
brew install pipx && pipx ensurepath   # si no tienes pipx
pipx install copier
copier --version                       # comprobación: debe mostrar una versión
```

Si `copier` no se encuentra después de instalarlo, cierra la terminal y abre una nueva.

### Paso 2. Genera el proyecto

Ve a la carpeta donde guardas tus proyectos y ejecuta el comando cambiando dos cosas:

- `<owner>`: el usuario de GitHub dueño de la plantilla (el tuyo, si es tu copia).
- `mi-proyecto`: el nombre de la carpeta que se va a crear. Usa minúsculas y guiones.

```bash
cd ~/proyectos
copier copy --trust gh:<owner>/ai-project-starter mi-proyecto
```

Qué significa cada parte:

| Parte | Para qué sirve |
|---|---|
| `copier copy` | Crea un proyecto nuevo a partir de una plantilla. |
| `--trust` | Permite que, al terminar, la plantilla ejecute un script que configura el proyecto con tus respuestas (`scripts/aps.py init`). Sin esto, Copier se niega. |
| `gh:<owner>/ai-project-starter` | De dónde se descarga la plantilla (un repositorio de GitHub). |
| `mi-proyecto` | La carpeta nueva que se crea. Debe no existir todavía. |

Copier te hará cuatro preguntas:

| Pregunta | Qué responder | Ejemplo |
|---|---|---|
| Clave del proyecto | Un nombre corto en MAYÚSCULAS, con guiones si hace falta. Aparece en los IDs y en la configuración. | `MI-APP` |
| ¿Quién aprueba? | **Yo solo** si trabajas solo; **Un equipo** si otras personas revisarán tus PR. | Yo solo |
| Aprobadores | Tu usuario de GitHub. Si es un equipo, los de todas las personas que aprueban, separados por comas. | `mi-usuario` |
| ¿Tablero externo? | **No**, si es tu primera vez. Opcional: ver las tareas en Trello ([capítulo 8](/docs/guia/08-tablero.md)). | No |

Al terminar verás un mensaje como `Proyecto MI-APP inicializado (aprobación: solo; aprobadores: ['mi-usuario'])`. Si no aparece, revisa la sección [Si algo falla](#si-algo-falla).

### Paso 3. Guarda el proyecto en git

```bash
cd mi-proyecto
git init -b main
git add -A
git commit -m "chore: proyecto desde AI Project Starter"
```

`git init -b main` crea el repositorio local, con `main` como rama principal; los otros dos comandos guardan todos los ficheros en un primer commit.

### Paso 4. Súbelo a GitHub

1. En GitHub, pulsa **+ → New repository**.
2. Ponle el mismo nombre que la carpeta (`mi-proyecto`).
3. Elige **Public** o **Private**.
4. **No marques** "Add a README", ".gitignore" ni "license": el repositorio tiene que crearse vacío, porque esos ficheros ya los trae tu proyecto.
5. Pulsa **Create repository** y ejecuta en la terminal (cambiando el usuario):

```bash
git remote add origin https://github.com/<tu-usuario>/mi-proyecto.git
git push -u origin main
```

Comprobación: en la pestaña **Actions** del repositorio aparece una ejecución llamada **governance**. A los pocos minutos debe quedar en verde.

### Paso 5. Configura la protección del repositorio

Este paso es **imprescindible**. Sin él, las comprobaciones de CI avisan pero no impiden nada. Con la CLI de GitHub (`gh auth login`) es un comando:

```bash
python3 scripts/aps.py github           # muestra lo que va a hacer
python3 scripts/aps.py github --apply   # crea la etiqueta y protege main
python3 scripts/aps.py doctor           # comprueba que todo está bien
```

Falta activar a mano el grafo de dependencias (**Settings → Advanced Security**). ⚠️ En un repositorio **privado** con una cuenta gratuita, GitHub no permite proteger ramas: hazlo público o usa un plan de pago. Si prefieres configurarlo desde la web, está explicado pantalla a pantalla en `docs/07-operations/repository-setup.md`.

### Paso 6. Empieza a trabajar

```bash
claude
```

Dentro de Claude Code:

1. Pide que te ayude a rellenar `docs/00-context/project-brief.md` con lo que sepas del proyecto. No hace falta tenerlo todo claro.
2. Escribe `/iniciar`. El agente resumirá el proyecto y te hará las preguntas que bloquean el diseño.

A partir de aquí, el README de tu proyecto explica el trabajo del día a día.

### Si algo falla

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| `copier: command not found` | La terminal no ve los programas de pipx. | Ejecuta `pipx ensurepath`, cierra la terminal y abre otra. |
| Copier dice que la plantilla no es de confianza o que no ejecuta tareas | Falta `--trust`. | Repite el comando del paso 2 con `--trust`. |
| `init cambia la configuración protegida y solo lo ejecuta una persona` | Has lanzado Copier desde dentro de Claude Code. | Ejecútalo en una terminal normal, fuera de Claude Code. |
| `project-id debe ir en MAYÚSCULAS` | La clave tiene minúsculas o espacios. | Repite el paso 2 con una clave como `MI-APP`. |
| `git push` rechazado | El repositorio de GitHub no estaba vacío. | Crea otro repositorio sin README, .gitignore ni licencia. |
| `error: src refspec main does not match any` | Tu rama se llama `master`: creaste el repositorio con `git init`, sin `-b main`. | `git branch -M main` y repite el `push`. |
| La ejecución **governance** sale en rojo | Abre la ejecución en **Actions** y lee el paso que falla. | Si no lo entiendes, pide a Claude Code que lo revise con el enlace. |

### Alternativa sin Copier

Si no puedes instalar Copier, copia la carpeta de la plantilla **sin** `.git/`, `.template/`, `copier.yml`, `VERSION`, `LICENSE` y `.github/README.md`. Después, desde una terminal normal (no desde Claude Code), ejecuta:

```bash
python3 scripts/aps.py init --project-id MI-APP --approval solo --approver <tu-usuario>
```

Y sigue desde el paso 3. Lo que pierdes es poder recibir mejoras de la plantilla con un comando.

---

## Recibir mejoras de la plantilla

Cuando la plantilla publique una versión nueva, desde la carpeta de tu proyecto:

```bash
git status                  # debe estar limpio: haz commit antes de actualizar
copier update --trust
git diff                    # revisa qué ha cambiado
```

Copier no toca tu trabajo: el brief, los requisitos, la arquitectura, las tareas, `PROGRESS.md`, `DECISIONS.md` y tu README se quedan como están. Si algún fichero tiene cambios tuyos y de la plantilla a la vez, Copier marca el conflicto para que lo resuelvas como en un merge de git.

---

## Cómo funciona

| Pieza | Qué hace | Dónde |
|---|---|---|
| Constitución | Reglas para cualquier agente: qué es fiable, qué solo hace una persona, cómo demostrar que algo funciona | `AGENTS.md` (Claude Code lo carga vía `CLAUDE.md`) |
| Flujo por funcionalidad | Contexto del proyecto una vez; luego, por cada funcionalidad: spec → plan → tareas → implementación → revisión | `docs/WORKFLOW.md`, `specs/` |
| Skills | `/iniciar`, `/producto`, `/diseno`, `/arquitectura`, `/especificar`, `/planificar`, `/desglosar`, `/refinar`, `/implementar`, `/revisar`, `/explorar`, `/traspaso`, `/preparar-release` | `.claude/skills/` |
| Subagentes | Analista, UX, arquitecto, planificador, autor de tests, desarrollador y revisores independientes, sin herramientas de edición | `.claude/agents/` |
| Imposición | Permisos y hooks que bloquean lo que un agente no debe hacer | `.claude/settings.json`, `.claude/hooks/` |
| Validador | Comprueba tareas, requisitos, aprobaciones y evidencias | `scripts/aps.py` |
| Continuidad | Cada sesión empieza sabiendo en qué punto se quedó la anterior | `PROGRESS.md`, `DECISIONS.md` |
| CI | Validación, búsqueda de secretos, la puerta de aprobación humana, y la compilación y los tests de tu producto | `.github/workflows/governance.yml` y `product.yml` |
| Tablero | Opcional: las tareas en Trello, actualizadas solas desde el repositorio | `.github/workflows/board.yml`, `scripts/connectors/` |
| Medición | Escenarios que comprueban que los agentes respetan las reglas | `evals/` |

## Seguridad

`SECURITY.md` explica las capas de protección, qué no puede hacer un agente, el modo mantenimiento (`APS_MAINTENANCE=1 claude`) y las limitaciones conocidas.

## Mantener la plantilla

Lo que solo sirve para la plantilla vive en `.template/` y no se copia a los proyectos: `CHANGELOG.md`, `DECISIONS.md` y `MAINTAINING.md`. Este README tampoco se copia: está en `.github/README.md`, que GitHub muestra en la página del repositorio, y Copier lo excluye. El README que reciben los proyectos es el de la raíz.

## Licencia

[PolyForm Noncommercial 1.0.0](/LICENSE) © 2026 Teofilo Gonzalez Sanchez. El código está disponible, pero **no es open source**: el uso comercial está reservado. Este resumen no sustituye al texto de la licencia.

| Puedes | No puedes sin permiso |
|---|---|
| Usarla para aprender, enseñar o investigar | Desarrollar con ella una app o un producto que vayas a vender |
| Usarla en proyectos personales sin intención comercial | Vender la plantilla, tal cual o modificada |
| Modificarla y compartirla con los mismos fines, conservando la licencia y el aviso de autoría | Usarla en el trabajo de una empresa |

Los centros educativos, las ONG y las administraciones públicas también pueden usarla.

**¿Quieres darle un uso comercial?** Abre una [issue](https://github.com/TeoChopi/ai-project-starter/issues) y lo hablamos.

Los proyectos que generes incluyen ficheros de la plantilla, así que reciben una copia de la licencia en `LICENSE.ai-project-starter`. No la borres.
