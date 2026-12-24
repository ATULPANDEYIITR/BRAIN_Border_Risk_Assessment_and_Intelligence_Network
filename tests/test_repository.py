import tempfile
import unittest
from pathlib import Path

from src.brain.domain import normalize_observation
from src.brain.repository import ObservationRepository


def payload():
    return normalize_observation({
        "sector": "West sector",
        "category": "logistics",
        "severity": 4,
        "confidence": 0.8,
        "exposure": 3,
        "description": "Capacity constraint in a test fixture.",
    })


class RepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "test.sqlite3"

    def tearDown(self):
        self.temp.cleanup()

    def test_demo_data_is_explicit_and_seeded_only_once(self):
        first = ObservationRepository(self.db, seed_demo=True)
        self.assertEqual(len(first.list_observations(limit=100)), 6)
        self.assertTrue(all(row["origin"] == "synthetic" for row in first.list_observations(100)))
        second = ObservationRepository(self.db, seed_demo=True)
        self.assertEqual(second.get_summary()["total"], 6)

    def test_create_filter_and_update_status(self):
        repository = ObservationRepository(self.db, seed_demo=False)
        created = repository.create(payload())
        self.assertEqual(created["origin"], "submitted")
        self.assertEqual(created["status"], "open")
        self.assertEqual(len(repository.list_observations(10, category="logistics")), 1)
        updated = repository.update_status(created["id"], "review")
        self.assertEqual(updated["status"], "review")
        summary = repository.get_summary()
        self.assertEqual(summary["total"], 1)
        self.assertEqual(summary["active"], 1)
        self.assertEqual(summary["in_review"], 1)

    def test_closed_observations_leave_active_summary(self):
        repository = ObservationRepository(self.db, seed_demo=False)
        created = repository.create(payload())
        repository.update_status(created["id"], "closed")
        summary = repository.get_summary()
        self.assertEqual(summary["active"], 0)
        self.assertEqual(summary["closed"], 1)
        self.assertEqual(summary["risk_distribution"]["critical"], 0)

    def test_update_missing_record_returns_none(self):
        repository = ObservationRepository(self.db, seed_demo=False)
        self.assertIsNone(repository.update_status(999, "closed"))

    def test_invalid_status_and_limit_are_rejected(self):
        repository = ObservationRepository(self.db, seed_demo=False)
        with self.assertRaises(ValueError):
            repository.update_status(1, "unknown")
        with self.assertRaises(ValueError):
            repository.list_observations(101)


if __name__ == "__main__":
    unittest.main()
