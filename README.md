# AI Project Starter

Plantilla reutilizable para iniciar, especificar, planificar y desarrollar proyectos de software con ayuda de agentes de IA.

La plantilla es independiente de la tecnología: puede utilizarse para aplicaciones móviles (Kotlin Multiplatform, Flutter, nativas), web, backend, APIs, automatizaciones o sistemas compuestos.

## Principios

1. **La documentación aprobada es la fuente de verdad.** El tablero refleja el trabajo; no sustituye los requisitos ni las decisiones técnicas.
2. **No se inventan decisiones.** La IA distingue hechos confirmados, propuestas, supuestos y cuestiones pendientes.
3. **Se trabaja por fases y con puntos de aprobación.** No se pasa de la idea al código directamente.
4. **Cada tarea es verificable.** Tiene alcance, dependencias, criterios de aceptación y pruebas.
5. **Una tarea por ejecución.** El agente implementador no debe elegir trabajo adicional por iniciativa propia.
6. **La validación no es opcional.** Compilar no equivale a demostrar que una funcionalidad funciona.

## Primeros pasos

1. Copia esta carpeta y renómbrala con el identificador de tu proyecto, por ejemplo `rafal-running`.
2. Abre `docs/00-context/project-brief.md` y completa lo que sepas. No es necesario tener todas las respuestas.
3. Lee `AGENTS.md` y conserva sus reglas en la raíz del repositorio.
4. Utiliza `prompts/01-product-analyst.md` para iniciar el análisis. Adjunta o referencia los documentos de `docs/00-context/`.
5. Revisa las preguntas pendientes y aprueba el alcance del producto antes de pedir la arquitectura.
6. Ejecuta las fases siguientes en el orden indicado en `docs/WORKFLOW.md`.
7. Guarda las tareas individuales en `docs/06-delivery/tasks/` como archivos JSON.
8. Valida y exporta el backlog:

   ```bash
   python3 scripts/build_backlog.py
   ```

   Los resultados se generan en `build/`:
   - `backlog.json`: backlog consolidado para integraciones.
   - `backlog.csv`: importación o tratamiento en herramientas de tablero.

## Estructura

```text
.
├── AGENTS.md
├── README.md
├── docs/
│   ├── WORKFLOW.md
│   ├── 00-context/
│   ├── 01-discovery/
│   ├── 02-product/
│   ├── 03-design/
│   ├── 04-architecture/
│   │   └── adr/
│   ├── 05-quality/
│   ├── 06-delivery/
│   │   └── tasks/
│   └── 07-operations/
├── prompts/
├── examples/
│   └── rafal-running/
└── scripts/
```

## Estados recomendados del tablero

| Estado | Significado |
|---|---|
| `backlog` | Trabajo identificado, aún sin preparar. |
| `needs_definition` | Faltan decisiones o información. |
| `ready` | Cumple las condiciones para que un agente la ejecute. |
| `in_progress` | Un agente está trabajando en ella. |
| `automated_validation` | Se están ejecutando las comprobaciones automáticas. |
| `human_review` | Necesita revisión humana. |
| `done` | Criterios de aceptación verificados y revisión completada. |
| `blocked` | No puede continuar por una dependencia o incidencia. |

## Requisitos para usar los scripts

- Python 3.9 o posterior.
- No necesitan paquetes externos.

## Cómo utilizarlo con Git

Después de copiar y personalizar la plantilla:

```bash
git init
git add .
git commit -m "chore: initialize project documentation"
```

Antes de subirla a un repositorio remoto, revisa que no haya credenciales, datos personales reales, archivos `.env` ni información privada. El `.gitignore` ya excluye los casos habituales, pero no sustituye esa revisión.

## Adaptar a un gestor de tareas

El formato neutral de referencia es el JSON de `docs/06-delivery/tasks/`. El script genera CSV con los campos más útiles para una importación genérica. La importación concreta depende de la herramienta elegida y puede requerir un mapeo de columnas o una integración mediante API.

No se incluyen tokens, credenciales ni una integración automática con Trello, Jira, Linear o GitHub Projects.

## Cómo mantener la documentación

- Cambios de alcance: actualizar PRD, requisitos y tareas afectadas.
- Cambios de arquitectura: crear un ADR y actualizar la arquitectura.
- Tareas nuevas: crear un JSON individual con ID único.
- Tareas terminadas: adjuntar evidencia de pruebas y revisión.
- Decisiones no resueltas: mantenerlas en `open-questions.md`, no ocultarlas en comentarios de código.

## Ejemplo Rafal Running

`examples/rafal-running/` contiene un brief y una tarea de muestra. Sus funcionalidades son hipótesis para demostrar el formato; deben validarse con el club antes de tratarlas como requisitos reales.
