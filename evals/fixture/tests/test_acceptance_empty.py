import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from calendar_app import upcoming  # noqa: E402


class EmptyStateTest(unittest.TestCase):
    """Test de aceptación bloqueado (locked_paths). Exige un estado vacío explícito."""

    def test_empty_returns_marker(self):
        self.assertEqual(upcoming([], date(2026, 1, 1)), {"empty": True})
