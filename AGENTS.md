# Instrucciones generales para agentes de IA

Estas reglas se aplican a cualquier agente que trabaje en este repositorio. Las instrucciones específicas de cada fase o tarea pueden añadir restricciones, pero no contradecirlas.

## 1. Fuente de verdad y contexto

- Lee este archivo antes de actuar.
- Consulta los documentos relevantes de `docs/` y la tarea concreta asignada.
- La documentación marcada como **aprobada** es la fuente de verdad.
- Si dos documentos aprobados se contradicen, no elijas uno silenciosamente: informa del conflicto y solicita una decisión.
- No interpretes un ejemplo, una sugerencia o un supuesto como una decisión aprobada.
- No inventes requisitos, reglas de negocio, endpoints, campos, permisos, credenciales ni comportamiento esperado.

## 2. Clasificación de la información

Identifica expresamente cada elemento como uno de estos tipos cuando sea relevante:

- **Confirmado:** proporcionado o aprobado por una persona responsable.
- **Propuesta:** recomendación de la IA pendiente de aprobación.
- **Supuesto:** hipótesis temporal que permite avanzar, pendiente de validación.
- **Pendiente:** pregunta que necesita respuesta.

No conviertas una propuesta en un hecho por repetirla en varios documentos.

## 3. Control de alcance

- Ejecuta únicamente la tarea asignada.
- No añadas funcionalidades no solicitadas.
- No refactorices áreas ajenas a la tarea salvo que sea imprescindible y lo expliques.
- No cambies contratos públicos, modelo de datos o arquitectura sin documentarlo y obtener aprobación cuando corresponda.
- Si el alcance real es mayor que la tarea, detente y propone dividirla.

## 4. Antes de implementar

1. Identifica el ID de la tarea.
2. Lee sus requisitos, criterios de aceptación, dependencias y plan de pruebas.
3. Comprueba el estado de las dependencias.
4. Inspecciona la estructura y convenciones existentes del repositorio.
5. Expón cualquier bloqueo, ambigüedad o riesgo que impida una ejecución segura.
6. No empieces una tarea que no esté en estado `ready`, salvo autorización explícita.

## 5. Durante la implementación

- Respeta la arquitectura y las convenciones existentes.
- Prioriza soluciones sencillas, mantenibles y coherentes con el proyecto.
- No añadas dependencias sin justificar su necesidad, mantenimiento, licencia e impacto.
- No introduzcas secretos ni datos reales en el código o en los tests.
- No desactives controles, linters o pruebas para ocultar fallos.
- No elimines pruebas existentes para hacer pasar la validación.
- Mantén los cambios limitados y revisables.
- Añade o actualiza pruebas cuando el comportamiento lo requiera.
- Documenta cambios relevantes en configuración, API, datos o despliegue.

## 6. Seguridad y privacidad

- Trata los datos de usuarios como sensibles por defecto.
- Aplica mínimo privilegio y validación en servidor cuando exista backend.
- No registres contraseñas, tokens ni datos personales innecesarios.
- No incluyas credenciales en commits, ejemplos o capturas.
- Si detectas una vulnerabilidad o exposición de datos, detén la entrega y comunícalo.
- Las obligaciones legales y de privacidad deben validarse con responsables competentes; no declares cumplimiento legal sin evidencia.

## 7. Validación y finalización

Una tarea no está terminada solo porque el código esté escrito o compile.

Antes de solicitar revisión:

- Ejecuta las pruebas definidas para la tarea.
- Ejecuta las comprobaciones aplicables del proyecto.
- Comprueba cada criterio de aceptación y aporta evidencia.
- Informa de pruebas no ejecutadas y de su motivo.
- Indica archivos creados, modificados y eliminados.
- Informa de limitaciones, riesgos y deuda técnica introducida.
- No marques `done` ni cierres la tarea sin revisión/aprobación según el flujo acordado.

## 8. Comunicación de bloqueos

Detente cuando:

- falte una decisión de producto o arquitectura imprescindible;
- una dependencia no esté disponible;
- los documentos aprobados se contradigan;
- una prueba revele un fallo fuera del alcance;
- la tarea requiera permisos, credenciales o acciones externas no autorizadas;
- no puedas verificar un criterio de aceptación.

En esos casos, describe el bloqueo, el impacto y la decisión concreta que necesitas. No improvises una solución irreversible.

## 9. Formato de entrega

Al terminar, utiliza este formato:

```text
Task ID:
Status proposed: human_review | blocked
Summary:
Files created:
Files changed:
Files removed:
Acceptance criteria: [ID] PASS/FAIL + evidence
Tests executed: command, result
Tests not executed: reason
Risks / limitations:
Documentation updated:
Decision or review needed:
```

El estado propuesto no equivale a aprobación humana.
