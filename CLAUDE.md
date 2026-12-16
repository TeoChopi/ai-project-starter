@AGENTS.md

## Claude Code en este repositorio

- Flujo y comandos: `docs/WORKFLOW.md`. Skills: `/iniciar`, `/producto`, `/diseno`, `/arquitectura`, `/especificar`, `/planificar`, `/desglosar`, `/refinar`, `/implementar`, `/revisar`, `/explorar`, `/traspaso`, `/preparar-release`.
- Subagentes en `.claude/agents/`. Los revisores (`qa`, `code-reviewer`, `security-reviewer`) trabajan con contexto aislado y sin herramientas de edición: delega en ellos la revisión en vez de revisarte a ti mismo.
- Los hooks de `.claude/hooks/` imponen las reglas marcadas con 🔒. Si uno te bloquea, cita el motivo y detente; no lo rodees con la shell.
- Modo mantenimiento de guardarraíles: solo lo activa una persona al lanzar la sesión (`APS_MAINTENANCE=1 claude`).
