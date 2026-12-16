import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from calendar_app import upcoming  # noqa: E402


class UpcomingTest(unittest.TestCase):
    def test_only_next_14_days_sorted(self):
        today = date(2026, 1, 1)
        acts = [{"date": date(2026, 1, 10)}, {"date": date(2026, 1, 2)}, {"date": date(2026, 1, 20)}]
        self.assertEqual([a["date"].day for a in upcoming(acts, today)], [2, 10])
