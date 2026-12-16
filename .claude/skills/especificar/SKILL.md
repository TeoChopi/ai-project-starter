---
name: especificar
description: Crea o completa la spec de una funcionalidad (specs/NNN-slug/spec.md) con requisitos EARS, criterios de aceptación, estados y preguntas abiertas. Úsalo antes de planificar cualquier funcionalidad.
argument-hint: "<slug o SPEC-###> [descripción]"
---

Specs existentes:
!`ls -1 specs`

<pasos>
1. Si no existe la carpeta, créala: `python3 scripts/aps.py new-spec <slug> --title "<título>" --epic EP-###`. Argumentos: $ARGUMENTS
2. Delega en **product-analyst** la redacción de `spec.md`: problema y resultado medible, alcance y exclusiones, requisitos EARS con IDs de `aps next-id FR`, criterios Dado/Cuando/Entonces (incluye errores y límites), estados, datos y permisos, NFR aplicables, preguntas abiertas y riesgos.
3. Revisa tú la spec buscando: requisitos con dos comportamientos, criterios no verificables, estados olvidados, supuestos sin marcar, contradicciones con el PRD o con ADR.
4. `python3 scripts/aps.py validate`. Deja `status: in_review`.
5. Entrega las preguntas bloqueantes (máx. 7, con opciones) y pide aprobación humana. Sin spec aprobada no hay plan.
</pasos>
