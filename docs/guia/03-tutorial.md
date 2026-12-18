# 3. Tutorial: tu primera funcionalidad

[⬅ Instalación](02-instalacion.md) · [Índice](README.md) · [Siguiente: El día a día ➡](04-dia-a-dia.md)

En este tutorial llevas **una funcionalidad real** desde la idea hasta «terminada», pasando por todas las puertas. Usaremos el ejemplo que trae la plantilla: **Rafal Running**, una app para un club de running. La funcionalidad es pequeña a propósito: **un calendario con los entrenamientos de las próximas dos semanas**.

Al terminar sabrás qué comando usar en cada momento, qué te toca aprobar y cómo leer lo que te dice el sistema.

**Antes de empezar**: haz el [capítulo 2](02-instalacion.md) con un proyecto llamado `rafal-running` y la clave `RAFAL-RUNNING`.

---

## El recorrido completo

Esto es todo lo que vas a hacer, en cuatro fases. Las cajas verdes 🤖 las hace el agente; las amarillas 🚦 son tus puertas: ahí el trabajo se para hasta que tú decides. Los números coinciden con los pasos de este capítulo.

```mermaid
flowchart TD
    subgraph F1["Fase 1 · Preparar el proyecto"]
        direction LR
        P1["1 · 🧑 Copias<br/>el brief"] --> P2["2 · 🤖 /iniciar"] --> P3["3 · 🤖 /producto"] --> G1(["🚦 Apruebas<br/>el PRD"])
    end
    subgraph F2["Fase 2 · Definir la funcionalidad"]
        direction LR
        P4["4 · 🤖 /especificar"] --> G2(["🚦 Apruebas<br/>la spec"]) --> P5["5 · 🤖 /planificar"] --> G3(["🚦 Apruebas<br/>el plan"]) --> P6["6 · 🤖 /desglosar"]
    end
    subgraph F3["Fase 3 · Construir"]
        direction LR
        G4(["7 · 🚦 Pasas TASK-001<br/>a ready"]) --> P8["8 · 🤖 /implementar<br/>TASK-001 (tests)"] --> P9["9 · 🤖 /revisar"] --> G5(["🚦 Apruebas la PR<br/>y marcas done"])
    end
    subgraph F4["Fase 4 · Terminar"]
        direction LR
        P10["10 · 🤖 /implementar<br/>TASK-002 (código)"] --> P11["11 · 🤖 /traspaso"]
    end
    F1 --> F2 --> F3 --> F4

    classDef agente fill:#dcfce7,stroke:#15803d,color:#0f172a
    classDef tu fill:#dbeafe,stroke:#1d4ed8,color:#0f172a
    classDef puerta fill:#fef3c7,stroke:#b45309,color:#0f172a
    class P2,P3,P4,P5,P6,P8,P9,P10,P11 agente
    class P1 tu
    class G1,G2,G3,G4,G5 puerta
```

💡 Las respuestas del agente (el texto de la spec, del plan…) variarán un poco cada vez: es una IA y redacta con sus palabras. Lo que **no** varía son los ficheros que crea, los comandos y los mensajes del sistema, que aquí se muestran tal cual salen.

---

## Paso 1 · Dale contexto al agente

🧑 El agente necesita saber de qué va el proyecto. La plantilla trae un brief de ejemplo para Rafal Running; cópialo al sitio donde el agente lo buscará:

```text
$ cd ~/proyectos/rafal-running
$ cp examples/rafal-running/docs/00-context/project-brief.md docs/00-context/project-brief.md
```

💡 En un proyecto tuyo, este fichero lo rellenas tú (o con ayuda del agente). No hace falta tenerlo todo claro: lo que no sepas, déjalo como pregunta.

💡 **¿Tienes documentos, capturas o bocetos?** Déjalos en `docs/00-context/material/` y apúntalos en la tabla de su `README.md`. El agente lee PDF, imágenes y texto. Los `.docx` o `.pptx`, expórtalos antes a PDF.

---

## Paso 2 · `/iniciar`: que el agente entienda el proyecto

🧑 Abre Claude Code en la carpeta del proyecto:

```text
$ claude
```

Al arrancar, verás que el agente ya conoce el estado del proyecto: un hook le pasa la rama, los últimos commits y las tareas. Escribe:

```text
/iniciar
```

🤖 El agente:

1. Lee `AGENTS.md` (sus reglas) y el brief.
2. Te resume la idea y separa lo **confirmado** de lo que son **supuestos**.
3. Te hace hasta 7 preguntas, empezando por las que más cambian el proyecto. Por ejemplo: «¿Quién publica los entrenamientos: la junta o los entrenadores?».

🧑 Responde lo que sepas. Si no sabes algo, dilo: el agente lo apuntará como pregunta abierta en `docs/01-discovery/open-questions.md`, en lugar de inventarse la respuesta.

✅ El agente te propone como siguiente paso `/producto`.

---

## Paso 3 · `/producto`: qué se va a construir

```text
/producto
```

🤖 El agente redacta, en borrador:

- `docs/02-product/prd.md`: qué es el producto, qué entra en la primera versión y qué no.
- `docs/06-delivery/epics.json`: los grandes bloques de trabajo. Para este tutorial, uno: `EP-001 · Calendario de actividades`.

### 🚦 Puerta: apruebas el PRD

🧑 Lee el PRD. Si algo no es cierto, pide al agente que lo corrija. Cuando estés de acuerdo, **apruébalo tú**, editando la cabecera del fichero (las líneas entre `---` al principio):

```diff
 ---
-status: in_review
+status: approved
 version: 0.1
 owner: ""
-approved_by: ""
-approved_at: ""
+approved_by: "mi-usuario"
+approved_at: "2026-12-16"
 ---
```

En `docs/06-delivery/epics.json`, cambia también el estado de la épica a aprobada:

```json
{"id": "EP-001", "title": "Calendario de actividades", "status": "approved", "priority": "high"}
```

⚠️ Si le pides al agente que lo apruebe él, se negará: un hook se lo impide. Aprobar es cosa tuya.

💡 En un proyecto real, después de `/producto` vendrían `/diseno` (las pantallas y el design system, en Pencil si lo tienes) y `/arquitectura` (cómo se construye: módulos, datos, tecnología). En este tutorial nos lo saltamos para ir al grano, pero en tu proyecto no lo hagas.

---

## Paso 4 · `/especificar`: qué debe hacer exactamente

```text
/especificar calendario
```

🤖 Lo primero que hace el agente es crear la carpeta de la funcionalidad con el comando `aps` (salida real):

```text
$ python3 scripts/aps.py new-spec calendario --title "Calendario de actividades" --epic EP-001
Creada specs/001-calendario (SPEC-001). Siguiente: /especificar para completarla.
```

```text
specs/001-calendario/
├── spec.md     ← qué debe pasar   (lo escribe ahora)
├── plan.md     ← cómo se construye (en el paso 5)
└── tasks/      ← las tareas        (en el paso 6)
```

Después escribe `spec.md`. La parte más importante son los **requisitos**, escritos con los patrones EARS del [capítulo 1](01-conceptos.md#14-vocabulario-básico). Quedará algo parecido a esto:

| ID | Requisito (EARS) | Prioridad | Fuente | Estado |
|---|---|---|---|---|
| FR-001 | Cuando el socio abre el calendario, la app deberá mostrar las actividades de los próximos 14 días ordenadas por fecha. | Must | Supuesto (brief §5) | Propuesto |
| FR-002 | Cuando el socio selecciona una actividad, la app deberá mostrar fecha, hora, lugar, tipo y nivel. | Must | Supuesto (brief §5) | Propuesto |
| FR-003 | Si no hay conexión, entonces la app deberá mostrar la última versión descargada indicando su fecha de actualización. | Should | Supuesto | Propuesto |

Y para cada requisito, **criterios de aceptación**: ejemplos concretos que se pueden comprobar.

> **AC-001** — Dado que hay 3 actividades en los próximos 14 días y 1 en el día 20, cuando el socio abre el calendario, entonces ve 3 actividades ordenadas por fecha y hora.
>
> **AC-002** — Dado que no hay actividades en los próximos 14 días, cuando abre el calendario, entonces ve el estado vacío con el texto acordado.

### 🚦 Puerta: apruebas la spec

🧑 Revisa la spec con estas preguntas:

- ¿Cada requisito describe **un solo** comportamiento?
- ¿Podría alguien comprobar cada criterio sin preguntarte nada?
- ¿Falta algún caso? Sin conexión, lista vacía, error…

Cuando estés de acuerdo, haz **dos** cambios:

1. En la tabla de requisitos, cambia el **Estado** de los que apruebes de `Propuesto` a `Aprobado`.
2. En la cabecera de `spec.md`, igual que con el PRD: `status: approved`, `approved_by` y `approved_at`.

💡 **Por qué dos cambios**: puedes aprobar la spec pero dejar algún requisito pendiente (por ejemplo, FR-003, porque aún no sabes si habrá modo sin conexión). Las tareas solo pueden usar requisitos **aprobados**.

---

## Paso 5 · `/planificar`: cómo se va a construir

```text
/planificar SPEC-001
```

🤖 El agente (en su papel de arquitecto) escribe `specs/001-calendario/plan.md`: qué módulos se tocan, cómo se guardan los datos, qué test comprueba cada criterio y qué alternativas ha descartado y por qué.

### 🚦 Puerta: apruebas el plan

🧑 Fíjate sobre todo en la tabla **«Pruebas por criterio»**: cada criterio de aceptación debe tener un test. Si estás de acuerdo, aprueba la cabecera de `plan.md` como las anteriores.

---

## Paso 6 · `/desglosar`: dividir en tareas

```text
/desglosar SPEC-001
```

🤖 El agente crea las tareas con `aps` (salida real):

```text
$ python3 scripts/aps.py new-task --epic EP-001 --spec SPEC-001 --title "Escribir los tests de aceptación de la lista"
Creada specs/001-calendario/tasks/TASK-001.json en estado backlog. Complétala y pide refinamiento (/refinar TASK-001).
```

Para el calendario crea dos tareas, y el orden importa:

```mermaid
flowchart LR
    T1["TASK-001 · type: test<br/>🤖 Escribir los tests<br/>de AC-001 y AC-002"] --> T2["TASK-002 · type: task<br/>🤖 Programar la lista<br/>hasta que pasen esos tests"]
    T1 -. "los tests quedan bloqueados<br/>(locked_paths)" .-> T2

    classDef test fill:#fef3c7,stroke:#b45309,color:#0f172a
    classDef impl fill:#dcfce7,stroke:#15803d,color:#0f172a
    class T1 test
    class T2 impl
```

💡 **Por qué los tests primero**: si el mismo agente escribe el código y después sus tests, es fácil que los tests comprueben lo que el código hace y no lo que debería hacer. Escribiéndolos antes, y bloqueándolos durante la implementación, el código tiene que adaptarse a los tests, y no al revés.

✅ Comprueba el estado (salida real):

```text
$ python3 scripts/aps.py status
Tareas: backlog=2
```

---

## Paso 7 · 🚦 Pasar TASK-001 a `ready`

Las tareas nacen en `backlog`. Antes de que un agente las programe, **tú** tienes que decir que están listas. Lo haces con un comando que cambia el estado y deja constancia de quién lo aprueba y cuándo:

```text
$ python3 scripts/aps.py approve TASK-001 ready
```

Si en `ai-project.json` hay más de un aprobador, añade quién eres: `--by mi-usuario`.

### Si algo no está listo

Antes de guardar nada, `approve` comprueba la tarea. Si lanzas el comando sin haber aprobado la spec, **no cambia nada** y te dice qué falta:

```text
ERROR: specs/001-calendario/tasks/TASK-001.json: la spec SPEC-001 no está aprobada
ERROR: specs/001-calendario/tasks/TASK-001.json: el requisito FR-001 está 'Propuesto', no aprobado
No se ha cambiado specs/001-calendario/tasks/TASK-001.json: corrige lo anterior y repite.
```

| Error | Qué significa | Cómo se arregla |
|---|---|---|
| `la spec SPEC-001 no está aprobada` | La cabecera de `spec.md` no dice `status: approved` | Paso 4: aprueba la spec |
| `el requisito FR-001 está 'Propuesto'` | En la tabla de la spec, FR-001 no está `Aprobado` | Paso 4: cambia su Estado |

### Hacerlo bien

🧑 Aprueba la spec y FR-001 (paso 4) y repite el comando:

```text
$ python3 scripts/aps.py approve TASK-001 ready
TASK-001: backlog → ready (aprobado por mi-usuario). Revisa el cambio y haz commit de specs/001-calendario/tasks/TASK-001.json.
```

En el JSON de la tarea verás lo que ha escrito:

```json
"status": "ready",
"approvals": [
  {"gate": "ready", "by": "mi-usuario", "at": "2026-12-16"}
],
```

✅ `python3 scripts/aps.py validate` termina en `OK`.

⚠️ `approve` solo lo puedes ejecutar tú, en tu terminal. Si el agente lo intenta, el hook lo bloquea: es tu firma.

💡 **Por qué tanta comprobación**: `ready` significa «un agente puede programar esto sin tener que decidir nada». Si la spec o el requisito no están aprobados, el agente acabaría tomando decisiones de producto que te corresponden a ti.

---

## Paso 8 · `/implementar TASK-001`: los tests, en rojo

```text
/implementar TASK-001
```

🤖 Como TASK-001 es de tipo `test`, lo hace el subagente **test-author**:

1. Escribe los tests de AC-001 y AC-002.
2. Los ejecuta, y **deben fallar**, porque la funcionalidad aún no existe. A eso se le llama «tests en rojo».
3. Guarda el informe en `evidence/TASK-001/` y lo registra en la tarea como evidencia:

```json
"evidence": [
  {
    "type": "test_report",
    "ref": "evidence/TASK-001/tests-rojo.xml",
    "summary": "2 tests fallan porque upcoming() no existe todavía (rojo esperado)",
    "ac_ids": ["AC-001", "AC-002"],
    "verdict": "FAIL",
    "by": "test-author"
  }
]
```

💡 **Por qué rojo es buena noticia aquí**: un test que pasa antes de que exista el código no está probando nada. Que falle demuestra que detectará si la funcionalidad no funciona.

⚠️ La evidencia va en `evidence/`, no en `build/`. La carpeta `build/` no se sube a GitHub, y CI no encontraría el fichero.

---

## Paso 9 · `/revisar` y 🚦 aprobar la PR

```text
/revisar TASK-001
```

🤖 La tarea tiene riesgo `low`, así que basta con un revisor: el subagente **code-reviewer**. Trabaja con contexto limpio (no ha visto cómo se escribió el código) y **sin permisos de edición**. Su veredicto queda como evidencia:

```json
{"type": "review", "ref": "task/TASK-001", "summary": "Tests claros, datos sintéticos, sin lógica de producto", "by": "code-reviewer", "verdict": "APPROVE"}
```

| Riesgo de la tarea | Revisores que lanza `/revisar` |
|---|---|
| `low` | code-reviewer |
| `medium` | code-reviewer + qa |
| `high` | code-reviewer + qa + security-reviewer |
| `critical` | los tres + tu revisión línea a línea |

Después, el agente abre una PR en GitHub con los cambios. Así se ve el final del camino:

```mermaid
sequenceDiagram
    actor Tú as 🧑 Tú
    participant Ag as 🤖 Agente
    participant Rev as 🤖 Revisor
    participant GH as GitHub (PR + CI)

    Ag->>Rev: revisa TASK-001
    Rev-->>Ag: APPROVE
    Ag->>GH: abre la PR
    GH-->>Tú: approval-gate ❌ (falta tu aprobación)
    Tú->>GH: lees el diff
    Tú->>GH: marcas TASK-001 como done en la rama de la PR
    Tú->>GH: pones human-approved
    GH-->>Tú: approval-gate ✅
    Tú->>GH: Merge
```

### 🚦 Puerta: marcas la tarea como `done`

🧑 Antes de fusionar, marca la tarea como terminada **en la propia rama de la PR**. Así, al fusionar, entran a la vez el trabajo y tu aprobación:

```text
$ git fetch origin
$ git switch task/TASK-001
$ git pull
```

Registra tu aprobación con el enlace a la PR:

```text
$ python3 scripts/aps.py approve TASK-001 done --pr https://github.com/mi-usuario/rafal-running/pull/3
TASK-001: human_review → done (aprobado por mi-usuario). Revisa el cambio y haz commit de specs/001-calendario/tasks/TASK-001.json.
```

El comando comprueba antes que la tarea puede cerrarse: que está en `human_review`, que cada criterio tiene evidencia `PASS` y que están las revisiones que pide su riesgo. Si falta algo, no cambia nada y te dice qué.

✅ `python3 scripts/aps.py validate` termina en `OK`.

Guarda y sube el cambio, y **después** pon la etiqueta `human-approved` en la PR y fusiónala:

```text
$ git commit -am "chore(TASK-001): done"
$ git push
```

⚠️ Si pones la etiqueta antes del último commit, el check la retira y tendrás que volver a ponerla. El detalle, en el [capítulo 4](04-dia-a-dia.md#45-revisar-y-aprobar-una-pr).

---

## Paso 10 · `/implementar TASK-002`: el código

🧑 Pasa TASK-002 a `ready` como en el paso 7 (su dependencia, TASK-001, ya está `done`). Después:

```text
/implementar TASK-002
```

🤖 El subagente **developer** programa la lista hasta que los tests de TASK-001 pasen. ¿Y si, en lugar de arreglar el código, intenta «arreglar» el test? Este es el mensaje **real** con el que el hook se lo impide:

```text
shared/src/commonTest/kotlin/calendar/CalendarListTest.kt está bloqueado por TASK-002 (locked_paths).
Los tests de aceptación aprobados no se modifican durante la implementación; si crees que son
incorrectos, marca la tarea blocked y explica por qué.
```

Y si intentara subir el código directamente a `main`:

```text
Push directo a una rama protegida no permitido: abre una PR. Es una decisión humana: detente,
explica qué necesitas y deja que una persona lo haga.
```

💡 El agente lee el mensaje, se detiene y te explica qué necesita. Si el test de verdad está mal, la tarea pasa a `blocked` y **tú** decides.

A partir de aquí, el ciclo es el mismo que con TASK-001: `/revisar`, PR, `done` en la rama de la PR, etiqueta y Merge.

---

## Paso 11 · `/traspaso`: cerrar la sesión

```text
/traspaso
```

🤖 Antes de que cierres Claude Code, el agente deja todo listo para la próxima sesión: actualiza la tarea, escribe en `PROGRESS.md` dónde se ha quedado y cuál es el siguiente paso, registra sus decisiones en `DECISIONS.md` y regenera el tablero (salida real):

```text
$ python3 scripts/aps.py status
Tareas: in_progress=1, done=1
En curso: TASK-002 (in_progress) Mostrar las actividades de los próximos 14 días
```

```text
backlog: 0 · needs_definition: 0 · ready: 0 · in_progress: 1 · automated_validation: 0 · human_review: 0 · done: 1 · blocked: 0

| Tarea | Estado | Riesgo | Bloqueo / nota | Rama |
|---|---|---|---|---|
| TASK-002 — Mostrar las actividades de los próximos 14 días | in_progress | medium |  | task/TASK-002 |
```

La próxima vez que abras `claude`, el agente empezará leyendo esto.

---

## Lo que has aprendido

Este es el ciclo que repetirás con cada funcionalidad. Guárdalo como chuleta:

```mermaid
flowchart TD
    subgraph D["Definir"]
        direction LR
        a["/especificar"] --> ga(["🚦 spec"]) --> b["/planificar"] --> gb(["🚦 plan"]) --> c["/desglosar"]
    end
    subgraph C["Construir"]
        direction LR
        gc(["🚦 ready"]) --> d["/implementar"] --> e["/revisar"] --> gd(["🚦 PR + done"]) --> f["/traspaso"]
    end
    D --> C
    C --> n(["🔁 Siguiente funcionalidad:<br/>vuelve a /especificar"])

    classDef agente fill:#dcfce7,stroke:#15803d,color:#0f172a
    classDef puerta fill:#fef3c7,stroke:#b45309,color:#0f172a
    class a,b,c,d,e,f agente
    class ga,gb,gc,gd puerta
    style n fill:#e0e7ff,stroke:#4338ca,color:#0f172a
```

- [ ] Sé qué skill usar en cada fase: `/especificar` → `/planificar` → `/desglosar` → `/implementar` → `/revisar` → `/traspaso`.
- [ ] Sé aprobar un documento (cabecera) y una tarea (`aps.py approve`).
- [ ] Sé leer los errores de `aps validate` y corregirlos.
- [ ] Entiendo por qué los tests se escriben primero y se bloquean.
- [ ] Sé que un mensaje de bloqueo de un hook es el sistema funcionando, no un fallo.

**Siguiente paso**: repite el ciclo con FR-002 (el detalle de una actividad), ya sin la guía. Si te pierdes, vuelve al [recorrido completo](#el-recorrido-completo). Para la rutina de cada día, sigue con el [capítulo 4](04-dia-a-dia.md).

---

[⬅ Instalación](02-instalacion.md) · [Índice](README.md) · [Siguiente: El día a día ➡](04-dia-a-dia.md)
