---
status: draft
version: 0.1
owner: ""
approved_by: ""
approved_at: ""
---
# Project Brief — Rafal Running

> Ejemplo: hipótesis sin validar. No representa decisiones oficiales del club.

## 1. Descripción provisional

Explorar el desarrollo de una aplicación móvil para centralizar información y actividades de un club de running, facilitar la comunicación con sus miembros y simplificar la organización de entrenamientos y eventos.

## 2. Problema que se quiere explorar

La información de entrenamientos, carreras, cambios de horario y comunicaciones podría estar distribuida en diferentes canales. Se quiere estudiar si una aplicación propia puede reunir esa información y mejorar la coordinación del club.

Esta descripción es una hipótesis que debe contrastarse con el club.

## 3. Objetivos propuestos

- Facilitar el acceso a la información del club.
- Mejorar la comunicación de actividades y avisos.
- Simplificar la consulta y, si el club lo necesita, la inscripción a actividades.
- Reducir tareas administrativas repetitivas.

## 4. Usuarios que se deben investigar

- Socios / miembros del club.
- Administradores o junta directiva.
- Entrenadores o responsables de entrenamientos.
- Personas interesadas en el club, si se contempla acceso público.

No se presupone que todos estos roles necesiten una cuenta ni que tengan permisos diferenciados; debe decidirse durante el análisis.

## 5. Funcionalidades candidatas (no aprobadas)

- Información del club.
- Calendario de entrenamientos y eventos.
- Detalle de actividades: fecha, hora, lugar, distancia o nivel, si procede.
- Avisos y noticias.
- Notificaciones push.
- Inscripción y cancelación de asistencia, si existe esa necesidad.
- Perfil de miembro.
- Panel web o interfaz administrativa.

## 6. Plataformas candidatas

- Android e iOS.
- Panel web de administración, sujeto a validar su necesidad.

## 7. Preferencias tecnológicas iniciales

- Evaluar Kotlin Multiplatform para compartir lógica entre Android e iOS.
- Evaluar Compose Multiplatform para compartir interfaz, comparándolo con interfaces nativas.
- Evaluar si el MVP necesita backend propio o si puede resolverse inicialmente con un servicio gestionado.
- Seleccionar web, backend, base de datos y alojamiento después de conocer las necesidades operativas.

Estas son preferencias de partida, no decisiones técnicas.

## 8. Preguntas pendientes

- ¿Quién puede utilizar la aplicación: socios, invitados o cualquier persona?
- ¿Quién administra el contenido y las actividades?
- ¿Cómo se gestionan hoy los entrenamientos y cambios de última hora?
- ¿Hace falta confirmar asistencia o reservar plazas?
- ¿Se necesita un histórico de carreras y resultados?
- ¿Se gestionarán datos de menores o información sensible?
- ¿Hay cuotas, pagos o gestión de socios dentro del alcance?
- ¿Qué canal de comunicación debe complementar o sustituir la aplicación?
- ¿Quién mantendrá la aplicación y con qué recursos?
- ¿Qué presupuesto y plazo existen?

## 9. MVP a explorar

Como hipótesis inicial, estudiar un MVP centrado en información del club, calendario de actividades y comunicaciones. La inscripción, pagos, resultados y gestión completa de socios deberían incluirse solo si se confirma su valor y viabilidad.

## 10. Criterio de éxito a definir

Acordar con el club métricas como adopción de miembros, uso del calendario, alcance de comunicaciones y reducción de trabajo administrativo. No fijar objetivos numéricos sin una línea base.
