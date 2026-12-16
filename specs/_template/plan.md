---
id: SPEC-NNN
title: "Plan técnico — {{TITULO}}"
status: draft
version: 0.1
owner: ""
approved_by: ""
approved_at: ""
approval_ref: ""
---
# Plan técnico — SPEC-NNN

> Requiere la spec aprobada. Describe **cómo**; el **qué** está en `spec.md`.

## 1. Resumen del enfoque

Situación actual · problema · decisión propuesta, en 5–8 líneas.

## 2. Impacto en la arquitectura

- Módulos/componentes afectados (de `docs/04-architecture/modules-and-components.md`):
- Nuevos módulos o dependencias (con justificación, licencia y mantenimiento):
- ¿Necesita ADR? Sí/No — `docs/04-architecture/adr/ADR-####-…md`

## 3. Diseño

- Flujo principal (diagrama Mermaid si ayuda):
- Contratos (API, eventos, interfaces públicas) y versionado:
- Modelo de datos y migraciones (con rollback):
- Errores, reintentos y estados sin conexión:
- Seguridad y privacidad (refs. `threat-model.md`):
- Observabilidad (logs sin datos personales, métricas):

## 4. Pruebas por criterio

| Criterio | Nivel (unit / integración / UI / contrato) | Test ID / ruta | Se escribe en la tarea |
|---|---|---|---|
| AC-001 | | | TASK-### (tests primero, luego `locked_paths`) |

## 5. Desglose propuesto

| Orden | Tarea (verbo + resultado) | Tipo | Riesgo | Depende de | Paralelizable |
|---|---|---|---|---|---|
| 1 | Escribir tests de aceptación de … | test | | — | |

## 6. Riesgos técnicos y alternativas descartadas

| Alternativa | Por qué se descarta |
|---|---|

## 7. Esfuerzo y nivel de revisión

| Parte | Esfuerzo (alto/medio/bajo) | Por qué |
|---|---|---|
