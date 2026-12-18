---
name: especificar
description: Crea o completa la spec de una funcionalidad (specs/NNN-slug/spec.md) con requisitos EARS, criterios de aceptación, estados y preguntas abiertas. Úsalo antes de planificar cualquier funcionalidad.
argument-hint: "<slug o SPEC-###> [descripción]"
---

Specs existentes:
!`ls -1 specs`

<pasos>
0. Trabaja en la rama `spec/NNN-slug` de la funcionalidad (créala desde `main` actualizado si no existe). La spec, el plan y las tareas van en esa misma rama y en una sola PR.
1. Si no existe la carpeta, créala: `python3 scripts/aps.py new-spec <slug> --title "<título>" --epic EP-###`. Argumentos: $ARGUMENTS
2. Delega en **product-analyst** la redacción de `spec.md`: problema y resultado medible, alcance y exclusiones, requisitos EARS con IDs de `aps next-id FR`, criterios Dado/Cuando/Entonces (incluye errores y límites), estados, datos y permisos, NFR aplicables, preguntas abiertas y riesgos.
3. Revisa tú la spec buscando: requisitos con dos comportamientos, criterios no verificables, estados olvidados, supuestos sin marcar, contradicciones con el PRD o con ADR.
4. `python3 scripts/aps.py validate`. Deja `status: in_review`.
5. Haz commit, sube la rama y abre una PR en borrador si aún no existe. Entrega las preguntas bloqueantes (máx. 7, con opciones) y pide aprobación humana: `python3 scripts/aps.py approve SPEC-###` en esa rama (aprueba la spec y sus requisitos). Sin spec aprobada no hay plan.
</pasos>
