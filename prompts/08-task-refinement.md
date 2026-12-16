# Prompt 08 — Refinamiento de tarea

Analiza la tarea `[TASK-###]` antes de que pase a `ready`.

Comprueba:

1. Objetivo y valor claros.
2. Alcance y exclusiones explícitos.
3. Requisitos existentes y aprobados.
4. Dependencias identificadas y resueltas.
5. Componentes afectados identificados sin fingir precisión si aún no se conocen.
6. Criterios de aceptación verificables, preferiblemente en formato Dado/Cuando/Entonces.
7. Plan de pruebas adecuado.
8. Riesgos, permisos y decisiones pendientes.
9. Tamaño razonable para una ejecución y revisión.
10. Posibilidad de paralelismo sin colisiones.

Devuelve una lista de problemas y una propuesta de redacción. No cambies el estado a `ready` ni apruebes decisiones por tu cuenta.
