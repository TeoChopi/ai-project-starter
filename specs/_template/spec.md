---
id: SPEC-NNN
title: "{{TITULO}}"
epic: "{{EPICA}}"
status: draft
version: 0.1
owner: ""
approved_by: ""
approved_at: ""
approval_ref: ""
---
# SPEC-NNN — {{TITULO}}

## 1. Problema y resultado

- Para quién (persona de `docs/01-discovery/personas.md`):
- Problema que resuelve hoy:
- Resultado esperado y cómo se medirá:
- Evidencia (entrevista, dato, ticket) o **Supuesto** explícito:

## 2. Alcance

### Incluido
- …

### Fuera de alcance (explícito)
- …

## 3. Requisitos (EARS)

Un requisito por fila, verificable y sin "y" que esconda dos comportamientos. Patrones:

- **Ubicuo**: El `<sistema>` deberá `<respuesta>`.
- **Evento**: Cuando `<disparador>`, el `<sistema>` deberá `<respuesta>`.
- **Estado**: Mientras `<estado>`, el `<sistema>` deberá `<respuesta>`.
- **No deseado**: Si `<condición no deseada>`, entonces el `<sistema>` deberá `<respuesta>`.
- **Opcional**: Donde `<característica>`, el `<sistema>` deberá `<respuesta>`.

IDs globales: `python3 scripts/aps.py next-id FR`. Estado: Propuesto → Aprobado (lo cambia una persona).

| ID | Requisito (EARS) | Prioridad (Must/Should/Could) | Fuente | Estado |
|---|---|---|---|---|

## 4. Criterios de aceptación

Por requisito, en Dado / Cuando / Entonces. Incluye al menos un caso de error o límite por requisito Must.

### FR-### 
- **AC-001** — Dado … Cuando … Entonces …
- **AC-002** — Dado … Cuando … Entonces …

## 5. Estados y datos

| Estado | Qué ve o recibe el usuario |
|---|---|
| Inicial / carga / vacío / error / sin conexión / sin permisos | … |

- Datos que se leen o escriben (y si son personales):
- Permisos y roles:

## 6. Requisitos no funcionales aplicables

NFR-### de `docs/02-product/non-functional-requirements.md` que esta funcionalidad debe cumplir, con su umbral.

## 7. Preguntas abiertas

| ID | Pregunta | Por qué bloquea | Opciones | Decisión | Estado |
|---|---|---|---|---|---|

## 8. Riesgos

| Riesgo | Probabilidad | Impacto | Mitigación |
|---|---|---|---|

## 9. Historial

| Versión | Fecha | Cambio | Quién |
|---|---|---|---|
| 0.1 | AAAA-MM-DD | Borrador inicial | |
