"""La versión de la plantilla está escrita en varios ficheros: tienen que decir lo mismo."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / "scripts"), str(REPO / "scripts/tests")]

from apslib import __version__  # noqa: E402
from apslib.project import DEFAULT_CONFIG  # noqa: E402
from helpers import default_config  # noqa: E402


class VersionTest(unittest.TestCase):
    def test_the_scripts_agree(self):
        self.assertEqual(DEFAULT_CONFIG["template_version"], __version__)

    @unittest.skipUnless((REPO / "copier.yml").exists(), "un proyecto no lleva VERSION, y su configuración es suya")
    def test_every_copy_agrees(self):
        copies = {name: json.loads((REPO / name).read_text(encoding="utf-8"))["template_version"] for name in ("ai-project.json", "examples/rafal-running/ai-project.json")}
        copies["VERSION"] = (REPO / "VERSION").read_text(encoding="utf-8").strip()
        copies["changelog"] = (REPO / ".template/CHANGELOG.md").read_text(encoding="utf-8").split("## [", 1)[1].split("]", 1)[0]
        self.assertEqual(copies, dict.fromkeys(copies, __version__))

    @unittest.skipUnless((REPO / "copier.yml").exists(), "cada proyecto adapta su configuración")
    def test_the_configuration_of_the_tests_is_the_one_of_the_template(self):
        config = json.loads((REPO / "ai-project.json").read_text(encoding="utf-8"))
        config["approval"]["approvers"] = ["ana"]
        self.assertEqual(default_config(), config)


if __name__ == "__main__":
    unittest.main()
