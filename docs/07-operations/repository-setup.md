---
status: draft
version: 0.1
owner: ""
approved_by: ""
approved_at: ""
---
# Configuración del repositorio (una vez por proyecto)

Los ficheros del repositorio no pueden activar la protección de ramas: hazlo tú en GitHub. Sin estos pasos, la puerta de aprobación es solo informativa.

## 1. Inicializar

```bash
python3 scripts/aps.py init --project-id MI-PROYECTO --approval solo --approver tu-login-de-github
# equipo: --approval team --approver ana --approver luis
git add -A && git commit -m "chore: inicializar proyecto"
```

## 2. Protección de la rama principal (Settings → Rules → Rulesets)

- [ ] Exigir pull request antes de fusionar.
- [ ] Checks obligatorios: `validate`, `secrets`, `approval-gate`.
- [ ] Bloquear force push y borrado de la rama.
- [ ] Modo **team**: exigir aprobación y "Require review from Code Owners"; descartar aprobaciones al hacer push.
- [ ] Modo **solo**: crea la etiqueta `human-approved`. GitHub no deja aprobar tu propia PR: la aprobación es la etiqueta, que el workflow retira en cada push.
- [ ] No añadas excepciones (bypass) para cuentas que usen agentes.

## 3. Token del agente

- [ ] Si un agente abre PR, usa un token *fine-grained* limitado a este repositorio con `contents: write` y `pull_requests: write`, **sin** administración, sin poder aprobar y sin gestión de etiquetas.
- [ ] Nunca un token de producción ni con acceso a otros repositorios.

## 4. Tu máquina

- [ ] `pipx install pre-commit && pre-commit install` (gitleaks + validación antes de cada commit).
- [ ] Sandbox de Claude Code activado (`/sandbox`); ver `SECURITY.md`.
- [ ] `ai-project.json → verify.commands` con los comandos reales del proyecto (build, lint, tests). Ejemplo Android/KMP: `./gradlew lint testDebugUnitTest`.

## 5. Comprobación

Abre una PR de prueba que cambie una tarea a `ready` sin la etiqueta: `approval-gate` debe fallar. Añade la etiqueta: debe pasar. Haz otro push: la etiqueta debe desaparecer.
