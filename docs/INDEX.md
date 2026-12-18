# Mapa de contexto

Qué leer y cuándo. Carga solo lo que la tarea necesita: más contexto no es mejor contexto.

| Necesito… | Lee | Cuándo |
|---|---|---|
| Aprender a usar el sistema (personas) | `guia/README.md` | Antes de empezar, o si te pierdes |
| Material aportado (PDF, capturas, marca) | `00-context/material/` | Al iniciar, en producto y en diseño |
| Diseños visuales | `03-design/*.pen` (Pencil MCP) | Al diseñar o implementar pantallas |
| Entender el proyecto | `00-context/project-brief.md`, `00-context/glossary.md` | Primera sesión, o si un término no está claro |
| Saber qué está fuera de juego | `00-context/constraints.md` | Antes de proponer tecnología, coste o plazos |
| Usuarios y problemas | `01-discovery/personas.md`, `01-discovery/user-journeys.md` | Al especificar una funcionalidad |
| Preguntas abiertas | `01-discovery/open-questions.md` | Antes de dar algo por decidido |
| Alcance del producto | `02-product/prd.md`, `02-product/scope-and-release-plan.md` | Al especificar o priorizar |
| Requisitos de producto | `02-product/functional-requirements.md`, `non-functional-requirements.md`, `business-rules.md` | Cuando una tarea cita FR/NFR/BR de producto |
| Una funcionalidad concreta | `specs/NNN-slug/spec.md` y `plan.md` | Siempre que trabajes en ella: es lo primero |
| Interfaz | `03-design/design-system.md`, `03-design/screens-and-navigation.md` | Tareas con UI |
| Arquitectura | `04-architecture/system-architecture.md`, `modules-and-components.md`, ADR relevantes | Antes de crear módulos, dependencias o contratos |
| Datos y contratos | `04-architecture/data-model.md`, `04-architecture/api/` | Tareas que tocan persistencia o API |
| Cómo se prueba | `05-quality/testing-strategy.md` | Al escribir tests o evidencia |
| Seguridad y privacidad | `05-quality/security-and-privacy.md`, `05-quality/threat-model.md` | Riesgo alto o crítico, datos personales, autenticación |
| Entornos y operación | `07-operations/` | Despliegue, configuración, incidencias |
| Estado del trabajo | `../PROGRESS.md`, `python3 scripts/aps.py status` | Al empezar y al terminar |
| Por qué se decidió algo | `../DECISIONS.md`, `04-architecture/adr/` | Antes de cambiar una decisión previa |

Documentos con front matter (`status: draft | in_review | approved | superseded`) están gobernados: solo una persona los aprueba.
