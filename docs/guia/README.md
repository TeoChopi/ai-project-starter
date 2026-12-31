# Guía de AI Project Starter

Esta guía te lleva desde cero hasta trabajar con soltura en un proyecto creado con esta plantilla. Está pensada para alguien que **no** ha usado antes agentes de IA para programar.

```mermaid
flowchart TD
    subgraph L["Aprender · léelos en orden"]
        direction LR
        A["📘 1. Conceptos<br/>10 min"] --> B["🛠️ 2. Instalación<br/>30 min"] --> C["🏃 3. Tutorial<br/>45 min"]
    end
    subgraph U["Consultar · cuando lo necesites"]
        direction LR
        D["📅 4. El día a día"] ~~~ E["🧯 5. Cuando algo<br/>va mal"] ~~~ F["🏗️ 6. Proyectos que<br/>ya existen"] ~~~ G["📋 7. Referencia<br/>rápida"] ~~~ H["📌 8. Tablero<br/>de Trello"]
    end
    L --> U

    classDef cap fill:#dbeafe,stroke:#1d4ed8,color:#0f172a
    classDef con fill:#dcfce7,stroke:#15803d,color:#0f172a
    class A,B,C cap
    class D,E,F,G,H con
```

## Capítulos

| # | Capítulo | Qué aprenderás | Tiempo |
|---|---|---|---|
| 1 | [Conceptos en 10 minutos](01-conceptos.md) | Qué hace el agente, qué haces tú y por qué el sistema es seguro | 10 min |
| 2 | [Instalación desde cero](02-instalacion.md) | Crear un proyecto, subirlo a GitHub y protegerlo | 30 min |
| 3 | [Tutorial: tu primera funcionalidad](03-tutorial.md) | Llevar una funcionalidad real de la idea a «terminada» | 45 min |
| 4 | [El día a día](04-dia-a-dia.md) | Empezar y cerrar sesiones, decidir qué toca, aprobar PR | Consulta |
| 5 | [Cuando algo va mal](05-cuando-algo-va-mal.md) | Qué significa cada bloqueo y error, y qué hacer | Consulta |
| 6 | [Proyectos que ya existen](06-proyectos-existentes.md) | Entrar en un equipo, actualizar la plantilla, adoptarla en código existente | Consulta |
| 7 | [Referencia rápida](07-referencia-rapida.md) | Comandos, estados, aprobaciones y dónde está cada cosa | Consulta |
| 8 | [Ver las tareas en Trello](08-tablero.md) | Opcional: un tablero que se actualiza solo desde el repositorio | 15 min |

Lee los capítulos 1 a 3 en orden la primera vez. Los capítulos 4 a 8 son de consulta: ve directamente al que necesites.

## Cómo leer esta guía

Verás estos símbolos en todos los capítulos:

| Símbolo | Significa |
|---|---|
| 🧑 | Lo haces **tú** |
| 🤖 | Lo hace **el agente** (Claude Code) |
| 🚦 | **Puerta**: el trabajo no avanza hasta que tú lo apruebas |
| ✅ | **Comprobación**: así sabes que el paso ha ido bien |
| ⚠️ | **Cuidado**: un error frecuente y cómo evitarlo |
| 💡 | **Por qué**: la razón detrás de un paso |

Los bloques de código que empiezan por `$` son comandos para escribir en la terminal (sin el `$`). Las salidas de Copier, de `aps` y de los hooks son **reales**: se han copiado de un proyecto creado con esta misma plantilla. Los números de versión de herramientas (`2.x.x`) son orientativos.

## Si te atascas

1. Busca el mensaje en el [capítulo 5](05-cuando-algo-va-mal.md): tiene los bloqueos y errores más frecuentes, con qué hacer en cada caso.
2. Si estás instalando, mira la tabla [«Si algo falla»](02-instalacion.md#si-algo-falla) del capítulo 2.
3. Pregunta a Claude Code: pega el error y di en qué paso de la guía estás. Leer, analizar y explicar sí puede hacerlo siempre.
