---
id: SPEC-001
title: "Calendario de actividades del club"
epic: EP-001
status: draft
version: 0.1
owner: ""
approved_by: ""
approved_at: ""
approval_ref: ""
---
# SPEC-001 — Calendario de actividades del club

> Ejemplo de formato. Todo lo que sigue son **Supuestos** pendientes de validar con el club (ver RR-001).

## 1. Problema y resultado

- Para quién: socio que entrena con el club.
- Problema: los horarios y cambios de última hora llegan por varios canales y se pierden (**Supuesto**).
- Resultado esperado: el socio consulta en un solo sitio qué entrenamientos hay esta semana.
- Medida: % de socios activos que abren el calendario al menos una vez por semana (sin línea base todavía).

## 2. Alcance

### Incluido
- Lista de actividades de los próximos 14 días.
- Detalle de una actividad.

### Fuera de alcance
- Inscripción y asistencia (pendiente de RR-001).
- Pagos y gestión de socios.

## 3. Requisitos (EARS)

| ID | Requisito (EARS) | Prioridad | Fuente | Estado |
|---|---|---|---|---|
| FR-001 | Cuando el socio abre el calendario, la app deberá mostrar las actividades de los próximos 14 días ordenadas por fecha. | Must | Supuesto (brief §5) | Propuesto |
| FR-002 | Cuando el socio selecciona una actividad, la app deberá mostrar fecha, hora, lugar, tipo y nivel. | Must | Supuesto (brief §5) | Propuesto |
| FR-003 | Si no hay conexión, entonces la app deberá mostrar la última versión descargada indicando su fecha de actualización. | Should | Supuesto | Propuesto |

## 4. Criterios de aceptación

### FR-001
- **AC-001** — Dado que hay 3 actividades en los próximos 14 días y 1 en el día 20, cuando el socio abre el calendario, entonces ve 3 actividades ordenadas por fecha y hora.
- **AC-002** — Dado que no hay actividades en los próximos 14 días, cuando abre el calendario, entonces ve el estado vacío con el texto acordado.

### FR-003
- **AC-003** — Dado que la última sincronización fue ayer y no hay conexión, cuando abre el calendario, entonces ve las actividades guardadas y la fecha de ayer.

## 5. Estados y datos

| Estado | Qué ve el socio |
|---|---|
| Carga | Indicador de carga |
| Vacío | Mensaje sin actividades |
| Error | Mensaje y opción de reintentar |
| Sin conexión | Datos guardados + fecha de actualización |

- Datos: actividades (no personales). Sin datos de socios en esta spec.

## 7. Preguntas abiertas

| ID | Pregunta | Por qué bloquea | Opciones | Decisión | Estado |
|---|---|---|---|---|---|
| Q-001 | ¿Quién publica y modifica actividades? | Define el origen de datos | Junta / entrenadores / ambos | — | abierta |
