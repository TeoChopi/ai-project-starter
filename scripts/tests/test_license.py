"""Licencia de la plantilla: el texto es el oficial y viaja a los proyectos generados."""
import hashlib
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
NOTICE = "Required Notice: Copyright 2026 Teofilo Gonzalez Sanchez (https://github.com/TeoChopi/ai-project-starter)"
# PolyForm-Noncommercial-1.0.0.md de github.com/polyformproject/polyform-licenses
OFFICIAL_SHA256 = "c0ea4a896d2c8c394b29f9427589996db826cd501c512279ff0ed3ef48fabbe5"


class LicenseTest(unittest.TestCase):
    def test_copy_for_projects_keeps_notice_and_official_text(self):
        text = (REPO / "LICENSE.ai-project-starter").read_text(encoding="utf-8")
        notice, blank, official = text.split("\n", 2)
        self.assertEqual((notice, blank), (NOTICE, ""))
        self.assertEqual(hashlib.sha256(official.encode("utf-8")).hexdigest(), OFFICIAL_SHA256)

    @unittest.skipUnless((REPO / "copier.yml").exists(), "solo en el repositorio de la plantilla: LICENSE es del proyecto")
    def test_template_license_is_the_same_and_is_not_copied(self):
        self.assertEqual((REPO / "LICENSE").read_bytes(), (REPO / "LICENSE.ai-project-starter").read_bytes())
        self.assertIn('  - "/LICENSE"', (REPO / "copier.yml").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
