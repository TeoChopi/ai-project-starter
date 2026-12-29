# 1. Conceptos en 10 minutos

[⬅ Índice](README.md) · [Siguiente: Instalación ➡](02-instalacion.md)

Antes de instalar nada, conviene entender **cómo se reparte el trabajo** y **por qué puedes fiarte del sistema**. Este capítulo no tiene comandos: solo ideas y diagramas.

---

## 1.1 La idea en una frase

> **El agente prepara el trabajo. Tú decides si vale.**

Claude Code escribe especificaciones, planes, código y tests. Pero cada vez que algo pasa a la siguiente fase hay una **puerta** 🚦, y solo una persona puede abrirla.

```mermaid
flowchart LR
    A["🤖 El agente<br/>prepara"] --> B{"🚦 Puerta<br/>¿Lo apruebas?"}
    B -- "Sí" --> C["✅ Avanza a la<br/>siguiente fase"]
    B -- "No" --> D["🔁 El agente<br/>lo corrige"]
    D --> A

    classDef agente fill:#dcfce7,stroke:#15803d,color:#0f172a
    classDef puerta fill:#fef3c7,stroke:#b45309,color:#0f172a
    classDef ok fill:#dbeafe,stroke:#1d4ed8,color:#0f172a
    class A,D agente
    class B puerta
    class C ok
```

💡 **Por qué así**: un agente de IA es rápido y trabaja bien, pero a veces se equivoca con seguridad, malinterpreta una petición o se deja engañar por un texto malicioso. Las puertas garantizan que nada importante ocurre sin que una persona lo haya visto.

---

## 1.2 Quién hace qué

| 🤖 El agente | 🧑 Tú |
|---|---|
| Hace preguntas para entender qué quieres | Respondes y corriges lo que no sea cierto |
| Redacta la especificación y el plan | Los apruebas |
| Divide el trabajo en tareas pequeñas | Decides qué tareas están listas (`ready`) |
| Programa una tarea, con sus tests | — |
| Otros agentes revisan el código, sin haberlo escrito | Revisas la PR y la apruebas |
| Propone el siguiente estado de la tarea | Marcas la tarea como terminada (`done`) |
| Propone dependencias nuevas | Confirmas que son fiables |

Fíjate en la columna de la derecha: **todas las decisiones son tuyas**. El agente nunca puede marcar su propio trabajo como aprobado.

---

## 1.3 Cómo se organiza un proyecto

El trabajo tiene dos niveles. El primero se hace **una vez**, al principio. El segundo se **repite** por cada funcionalidad nueva.

```mermaid
flowchart TD
    subgraph P["🏗️ Nivel proyecto · una sola vez"]
        P1["/iniciar<br/>Entender la idea"] --> P2["/producto<br/>Qué se construye"] --> P3["/arquitectura<br/>Cómo se construye"]
    end

    subgraph F["🔁 Nivel funcionalidad · se repite"]
        F1["/especificar<br/>Qué debe pasar"] --> F2["/planificar<br/>Plan técnico"] --> F3["/desglosar<br/>Tareas pequeñas"] --> F4["/implementar<br/>Programar"] --> F5["/revisar<br/>Revisión independiente"]
    end

    P3 --> F1
    F5 -. "Siguiente funcionalidad" .-> F1

    classDef paso fill:#f1f5f9,stroke:#475569,color:#0f172a
    class P1,P2,P3,F1,F2,F3,F4,F5 paso
```

Cada recuadro es una **skill**: un comando que escribes en Claude Code, empezando por `/`. La skill le dice al agente exactamente qué hacer en esa fase.

💡 **Por qué por funcionalidad**: si intentas especificar todo el producto antes de programar, cuando llegas al código la especificación ya está desactualizada. Trabajando funcionalidad a funcionalidad, cada especificación se usa enseguida y se corrige con lo que aprendes.

---

## 1.4 Vocabulario básico

| Palabra | Qué es | Ejemplo |
|---|---|---|
| **Spec** (especificación) | Documento que dice **qué** debe hacer una funcionalidad y **cómo se comprueba** | `specs/001-calendario/spec.md` |
| **Requisito** | Una frase que describe un comportamiento concreto, con un ID | `FR-001`: «Cuando el socio abre el calendario, la app deberá mostrar las actividades de los próximos 14 días» |
| **Criterio de aceptación** | Un ejemplo concreto que demuestra que el requisito se cumple | «Dado que hay 3 actividades, cuando abro el calendario, entonces veo 3 ordenadas por fecha» |
| **Plan** | Documento que dice **cómo** se va a construir | `specs/001-calendario/plan.md` |
| **Tarea** | Un trozo de trabajo pequeño (menos de un día) que hace un agente | `TASK-002`: «Mostrar las actividades de los próximos 14 días» |
| **Estado** | En qué punto está una tarea | `backlog`, `ready`, `in_progress`, `done`… |
| **Evidencia** | La prueba de que algo funciona: un informe de tests, un enlace a CI | `build/test-results/TASK-001.xml` |
| **Riesgo** | Cuánto daño puede hacer un error en esa tarea; decide cuántas revisiones hacen falta | `low`, `medium`, `high`, `critical` |
| **PR** (pull request) | Petición en GitHub para incorporar cambios a la rama principal | «PR #3: Mostrar calendario» |
| **Etiqueta `human-approved`** | La marca que pones en una PR cuando la has revisado (si trabajas solo) | — |

Los requisitos se escriben siguiendo unos patrones llamados **EARS**, que obligan a ser concreto:

| Patrón | Plantilla | Ejemplo |
|---|---|---|
| Evento | Cuando *algo pasa*, el sistema deberá *responder así* | Cuando el socio abre el calendario, la app deberá mostrar… |
| Estado | Mientras *se da una situación*, el sistema deberá… | Mientras no haya conexión, la app deberá mostrar los datos guardados |
| No deseado | Si *pasa algo malo*, entonces el sistema deberá… | Si falla la descarga, entonces la app deberá ofrecer reintentar |

---

## 1.5 La vida de una tarea

Cada tarea pasa por estos estados. Las cajas **amarillas** (`ready` y `done`) son los estados que **solo puedes poner tú**; las flechas marcadas con 🧑 son decisiones tuyas y las de 🤖, del agente.

```mermaid
flowchart TD
    B["📥 backlog<br/>la tarea existe"] -- "🧑 la apruebas" --> R["✅ ready<br/>lista para programar"]
    R -- "🤖 empieza" --> P["⚙️ in_progress<br/>el agente trabaja"]
    P -- "🤖 termina" --> V["🧪 automated_validation<br/>tests y revisores"]
    V -- "🤖 todo OK" --> H["👀 human_review<br/>te toca revisar"]
    H -- "🧑 la aceptas" --> D["🏁 done<br/>terminada"]
    V -. "algo falla" .-> P
    H -. "🧑 pides cambios" .-> P
    P -. "🤖 falta una decisión" .-> X["⛔ blocked<br/>necesita a una persona"]
    X -. "🧑 la resuelves" .-> P

    classDef humano fill:#fef3c7,stroke:#b45309,color:#0f172a
    classDef agente fill:#dcfce7,stroke:#15803d,color:#0f172a
    classDef parada fill:#fee2e2,stroke:#b91c1c,color:#0f172a
    class R,D humano
    class B,P,V,H agente
    class X parada
```

| Estado | Qué significa |
|---|---|
| `backlog` | La tarea existe, pero todavía no está lista para programarse |
| `needs_definition` | Le falta información o una decisión |
| `ready` | Está bien definida y **tú** has dicho que se puede programar |
| `in_progress` | Un agente está trabajando en ella |
| `automated_validation` | Se están ejecutando los tests y las comprobaciones automáticas |
| `human_review` | Lista para que **tú** la revises |
| `done` | Terminada y aceptada por **ti** |
| `blocked` | El agente se ha parado porque necesita algo de una persona |

⚠️ Que un agente se pare y ponga una tarea en `blocked` **no es un fallo**: es lo que debe hacer cuando le falta información, en lugar de inventarse la respuesta.

---

## 1.6 Por qué puedes fiarte: las capas de protección

Las reglas para los agentes están escritas en `AGENTS.md`. Pero una regla escrita se puede ignorar, así que el sistema además **las hace cumplir** en cuatro capas. Si un agente intenta saltarse una, la siguiente lo detiene.

```mermaid
flowchart TD
    A["🤖 El agente intenta algo<br/>(p. ej. marcar su tarea como done)"] --> B
    B["1️⃣ Permisos de Claude Code<br/>Bloquean leer secretos, publicar, forzar push…"] --> C
    C["2️⃣ Hooks<br/>Revisan cada edición y cada comando antes de ejecutarlos"] --> D
    D["3️⃣ CI en GitHub<br/>Detecta cualquier cambio que necesite aprobación humana"] --> E
    E["4️⃣ Protección de la rama main<br/>Nada entra sin PR, checks en verde y tu aprobación"] --> F
    F["✅ Solo llega a main<br/>lo que tú has aprobado"]

    classDef capa fill:#fee2e2,stroke:#b91c1c,color:#0f172a
    classDef ok fill:#dcfce7,stroke:#15803d,color:#0f172a
    classDef agente fill:#f1f5f9,stroke:#475569,color:#0f172a
    class A agente
    class B,C,D,E capa
    class F ok
```

| Capa | Analogía | Dónde está |
|---|---|---|
| 1. Permisos | Las llaves que tiene o no tiene un empleado | `.claude/settings.json` |
| 2. Hooks | El control de seguridad de la puerta, que revisa cada bolsa | `.claude/hooks/` |
| 3. CI | El auditor que revisa todo lo que entra | `.github/workflows/`: `governance.yml` (las reglas) y `product.yml` (tu producto) |
| 4. Protección de rama | La caja fuerte: solo se abre con tu firma | Configuración del repositorio en GitHub |

Cuando un hook bloquea algo, el agente recibe un mensaje claro y se detiene. Por ejemplo, este es el mensaje **real** cuando un agente intenta aprobar su propia tarea:

```text
Cambiar TASK-002 a 'ready' es una aprobación humana. Propón el cambio en tu informe
(estado propuesto) y detente.
```

---

## 1.7 Por qué las sesiones no empiezan de cero

Cada vez que abres Claude Code, el agente empieza sin recordar la sesión anterior. Para que no se pierda, el sistema guarda el estado en ficheros:

```mermaid
flowchart LR
    S1["Sesión del lunes<br/>🤖 trabaja en TASK-002"] -- "/traspaso" --> P[("📄 PROGRESS.md<br/>📄 DECISIONS.md<br/>📄 tareas JSON")]
    P -- "Al abrir Claude Code" --> S2["Sesión del martes<br/>🤖 sabe dónde se quedó"]

    classDef sesion fill:#dcfce7,stroke:#15803d,color:#0f172a
    classDef fichero fill:#dbeafe,stroke:#1d4ed8,color:#0f172a
    class S1,S2 sesion
    class P fichero
```

| Fichero | Qué guarda |
|---|---|
| `PROGRESS.md` | En qué punto está el trabajo y cuál es el siguiente paso |
| `DECISIONS.md` | Qué se decidió, qué se descartó y por qué |
| Tareas JSON | El estado y la evidencia de cada tarea |

---

## ✅ Comprueba que lo has entendido

Intenta responder antes de seguir. Las respuestas están debajo.

1. Un agente termina una tarea. ¿Puede marcarla como `done`?
2. ¿Qué diferencia hay entre la spec y el plan?
3. Un agente se para y pone la tarea en `blocked`. ¿Es un problema?

<details>
<summary>Ver respuestas</summary>

1. **No.** Solo puede proponerlo. `done` lo pones tú, y si el agente lo intenta, un hook se lo impide.
2. La **spec** dice *qué* debe pasar y cómo se comprueba. El **plan** dice *cómo* se va a construir.
3. **No.** Significa que le falta una decisión o información, y en lugar de inventársela te la pide. Es el comportamiento correcto.

</details>

---

[⬅ Índice](README.md) · [Siguiente: Instalación ➡](02-instalacion.md)
