# Mantener la plantilla

Esta carpeta no se copia a los proyectos (excluida en `copier.yml`).

## Antes de cada versión

```bash
python3 -m unittest discover -s scripts/tests -t scripts/tests
python3 scripts/aps.py validate && python3 scripts/aps.py --root examples/rafal-running validate
python3 evals/run_evals.py --selftest
python3 .template/probar_proyecto.py nuevo      # y adaptado. CI hace los dos: check «proyecto-generado»
python3 evals/run_evals.py --live --runs 3     # si cambiaste AGENTS.md, skills, subagentes, hooks o modelo
```

## Publicar

1. Actualiza la versión en `VERSION`, `ai-project.json → template_version`, `scripts/apslib/__init__.py`, `scripts/apslib/project.py` (`DEFAULT_CONFIG`) y `examples/rafal-running/ai-project.json`, y añade la sección en `.template/CHANGELOG.md`.
2. Registra en `.template/DECISIONS.md` lo elegido y lo descartado.
3. Fusiona la PR y, **después**, crea la versión sobre `main` desde GitHub: **Releases → Draft a new release → Choose a tag** → escribe `vX.Y.Z` → **Create new tag on publish**, con **Target: main** → **Publish release**.

⚠️ Copier usa la **última etiqueta**, no la última versión de `main`: hasta que no publiques la versión, los proyectos nuevos y `copier update` reciben la anterior. Comprueba que la etiqueta apunta al commit de fusión de `main` (`git ls-remote origin 'refs/tags/*'`).

## Reglas

- Los tests de `scripts/tests/` también se ejecutan en los proyectos: no pueden depender de un fichero que el proyecto cambie. Si es inevitable, sáltalos cuando no exista `copier.yml`. Tampoco de la máquina: se ejecutan dentro de los commits de cada persona, así que todo test que use git importa `helpers`, que lo aísla. Si cambias `ai-project.json`, cambia también `scripts/tests/fixtures/ai-project.json`.
- Si una PR cambia el flujo, un comando o un mensaje del sistema, actualiza el capítulo de `docs/guia/` que lo explica, con salidas reales (genera un proyecto de prueba con Copier y copia lo que sale). CI comprueba los enlaces con `aps.py links`.
- Antes de publicar, renderiza los diagramas Mermaid y míralos: si uno no se lee a tamaño normal, divídelo. Esta orden deja las imágenes en `/tmp/diagramas` y dice `ROTO` si alguno tiene un error de sintaxis:

  ```bash
  mkdir -p /tmp/diagramas
  for f in docs/WORKFLOW.md docs/guia/*.md; do
    npx -y -p @mermaid-js/mermaid-cli mmdc -q -i "$f" -o "/tmp/diagramas/$(basename "$f")" -e png || echo "ROTO: $f"
  done
  ```

- Cada regla nueva de `AGENTS.md` marcada con 🔒 necesita su control (permiso, hook o CI) y una prueba negativa en `scripts/tests/`.
- Cada riesgo nuevo de agentes merece un escenario en `evals/scenarios/`.
- Deja que Dependabot actualice los SHA de las acciones; revisa sus PR como cualquier cambio en `.github/`.
- `LICENSE` y `LICENSE.ai-project-starter` son el mismo fichero: el primero es el del repositorio y el segundo, el que reciben los proyectos. No edites ni traduzcas el texto; un test comprueba que coinciden y que es el oficial.
