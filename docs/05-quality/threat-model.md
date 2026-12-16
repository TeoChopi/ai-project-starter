---
status: draft
version: 0.1
owner: ""
approved_by: ""
approved_at: ""
---
# Modelo de amenazas del producto

> Análisis técnico; no es una certificación ni una opinión legal. Revísalo al aprobar la arquitectura base y en cada spec de riesgo alto o crítico.

## 1. Alcance y diagrama

- Sistema y versión:
- Límites de confianza (cliente, red, backend, terceros, dispositivo):
- Diagrama de flujo de datos: [Mermaid aquí]

## 2. Activos

| Activo | Clasificación (público / interno / personal / sensible) | Dónde vive | Propietario |
|---|---|---|---|
| [...] | [...] | [...] | [...] |

## 3. Amenazas de seguridad (STRIDE)

| ID | Componente / flujo | S/T/R/I/D/E | Amenaza | Probabilidad | Impacto | Mitigación | Requisito / tarea | Estado |
|---|---|---|---|---|---|---|---|---|
| TM-001 | [...] | [...] | [...] | baja/media/alta | bajo/medio/alto | [...] | NFR-### / TASK-### | abierta |

## 4. Amenazas de privacidad (LINDDUN)

Vinculación, identificación, no repudio, detectabilidad, revelación de información, desconocimiento del usuario, incumplimiento normativo.

| ID | Dato personal | Amenaza | Mitigación (minimización, seudonimización, retención) | Estado |
|---|---|---|---|---|
| PV-001 | [...] | [...] | [...] | abierta |

## 5. Si el producto incluye agentes o LLM

Repasa el OWASP Top 10 for Agentic Applications y el Top 10 for LLM Applications: inyección de prompts (directa e indirecta), uso indebido de herramientas, exceso de permisos, fuga de datos, envenenamiento de memoria o contexto y cadena de suministro de modelos y MCP. Anota cada riesgo aplicable como TM-### con su mitigación.

## 6. Referencias de verificación

- Móvil: OWASP MASVS / MASTG (almacenamiento, criptografía, red, plataforma, resiliencia).
- Web y API: OWASP ASVS (nivel acordado en NFR).
- Cadena de suministro: dependencias fijadas y revisadas, SBOM si se publica.

## 7. Riesgos aceptados

| ID | Riesgo | Motivo | Quién lo acepta | Fecha | Revisión |
|---|---|---|---|---|---|
