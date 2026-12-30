---
status: draft
version: 0.2
owner: ""
approved_by: ""
approved_at: ""
---
# Configurar el repositorio (una vez por proyecto)

Las comprobaciones de CI detectan lo que necesita tu aprobación, pero **solo GitHub puede impedir que se fusione** algo sin ella. Se hace una vez.

> **La forma rápida:** con la CLI de GitHub iniciada (`gh auth login`), `python3 scripts/aps.py github --apply` hace los pasos 1 y 3, y `python3 scripts/aps.py doctor` comprueba el resultado. Esta página explica cómo hacerlo a mano desde la web.

> ⚠️ **Repositorios privados con cuenta gratuita**: GitHub no permite rulesets ni proteger ramas. Las comprobaciones seguirán avisando, pero no impedirán fusionar. Hazlo público o usa un plan de pago.

Antes de empezar, el proyecto tiene que estar subido a GitHub y haber pasado al menos una vez la ejecución **governance** (pestaña **Actions**). Si no, GitHub todavía no conoce los nombres de las comprobaciones que vas a pedir en el paso 3.

## Paso 1. Crea la etiqueta de aprobación

Solo si trabajas en modo **solo**. GitHub no te deja aprobar tus propias PR, así que la aprobación es esta etiqueta.

1. En tu repositorio, abre **Issues** (o **Pull requests**) y pulsa **Labels**.
2. Pulsa **New label**.
3. Nombre: `human-approved`, exactamente así.
4. Descripción: «Revisado y aprobado por una persona». Color: el que quieras.
5. Pulsa **Create label**.

## Paso 2. Activa el grafo de dependencias

Lo necesita la comprobación `dependency-review`, que avisa si una PR añade librerías con vulnerabilidades conocidas.

1. **Settings → Advanced Security** (en algunas cuentas aparece como **Code security**).
2. En **Dependency graph**, pulsa **Enable**.

## Paso 3. Protege la rama `main`

1. **Settings → Rules → Rulesets → New ruleset → New branch ruleset**.
2. **Ruleset Name:** `proteger-main`.
3. **Enforcement status:** cámbialo a **Active**. Si se queda en *Disabled*, la regla no hace nada.
4. **Bypass list:** déjala vacía. Si te añades, podrías fusionar sin pasar las comprobaciones.
5. **Target branches:** pulsa **Add target → Include default branch**. Debe desaparecer el aviso amarillo «This ruleset does not target any resources».
6. En **Rules**, marca:
   - **Restrict deletions** (nadie puede borrar `main`).
   - **Block force pushes** (nadie puede reescribir el historial de `main`).
   - **Require a pull request before merging**.
     - **Allowed merge methods:** deja **Merge** y **Squash**, y quita **Rebase**. Con él, `main` puede no quedar como la analizó `approval-gate`.
     - Modo **solo**: deja **Required approvals** en `0`. Tu aprobación es la etiqueta.
     - Modo **team**: pon **Required approvals** en `1` o más, y marca **Require review from Code Owners** y **Dismiss stale pull request approvals when new commits are pushed**.
   - **Require status checks to pass**. Pulsa **Add checks** y añade, uno a uno: `validate`, `secrets`, `approval-gate`, `dependency-review` y `product`. Si alguno no aparece al escribirlo, es que todavía no se ha ejecutado nunca: vuelve cuando haya pasado una PR.
     - Modo **team**: marca también **Require branches to be up to date before merging**. Así, dos PR que usen el mismo ID no se fusionan sin que `validate` lo detecte.
7. Deja sin marcar el resto de opciones.
8. Pulsa **Create** (o **Save changes**).

## Paso 4. Comprueba que funciona

Pide a Claude Code: «abre una PR de prueba que marque `docs/00-context/constraints.md` como aprobado». Después:

1. Sin etiqueta, `approval-gate` debe salir en **rojo**.
2. Pon la etiqueta `human-approved` (o aprueba la review, en modo team). En un minuto debe pasar a **verde**.
3. Pide al agente un commit más en esa PR. La etiqueta debe **desaparecer sola** y `approval-gate` volver a **rojo**.
4. Cierra la PR **sin fusionarla**.

Si los tres resultados coinciden, el repositorio está protegido.

## Paso 5. Prepara tu ordenador (recomendado)

- **Buscar secretos antes de cada commit:**
  ```bash
  pipx install pre-commit
  pre-commit install
  ```
- **Sandbox de Claude Code:** dentro de Claude Code, escribe `/sandbox` y actívalo. Limita lo que pueden hacer los comandos del agente. Más detalles en `SECURITY.md`.
- **Comandos de verificación:** abre `ai-project.json` y pon en `verify.commands` los comandos con los que compilas y pruebas el proyecto. Por ejemplo, en Android: `["./gradlew lint assembleDebug", "./gradlew testDebugUnitTest"]`. Los tests, siempre en el último. GitHub los ejecuta en cada PR con `.github/workflows/product.yml`: instala ahí lo que necesiten. Los dos ficheros están protegidos: los editas tú, no el agente.

## Si un agente abre PR por ti

Usa un token de GitHub *fine-grained* limitado a este repositorio, con permisos de escritura sobre el contenido y las pull requests, y **sin** permisos de administración ni de **Workflows** (con ese permiso podría falsear los checks desde otra rama). Así el agente puede proponer cambios, pero no tocar la protección de `main`. Que suba con ese token, no con tu clave SSH. Nunca le des un token con acceso a producción ni a otros repositorios.

⚠️ **En modo solo, ese token también puede poner la etiqueta.** GitHub da ese permiso junto con el de las pull requests, y con un token tuyo la etiqueta saldría a tu nombre. Los hooks bloquean los comandos habituales para ponerla, pero no todos. Si ves en una PR una etiqueta que no has puesto tú, quítala.
