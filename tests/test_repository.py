import sqlite3
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

from src.brain.domain import normalize_observation, timestamp_text, utc_now
from src.brain.repository import ObservationRepository


def payload(**overrides):
    values = {
        "sector": "West sector", "category": "logistics", "severity": 4,
        "confidence": 0.8, "exposure": 3,
        "description": "Capacity constraint in a test fixture.",
        "source_label": "Test source category",
    }
    values.update(overrides)
    return normalize_observation(values)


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
        self.assertEqual(len(first.get_audit_events(100)), 6)
        second = ObservationRepository(self.db, seed_demo=True)
        self.assertEqual(second.get_summary()["total"], 6)
        self.assertEqual(len(second.get_audit_events(100)), 6)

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

    def test_status_changes_are_audited_atomically_and_noop_is_not_audited(self):
        repository = ObservationRepository(self.db, seed_demo=False)
        created = repository.create(payload())
        repository.update_status(created["id"], "open")
        repository.update_status(created["id"], "review")
        repository.update_status(created["id"], "review")
        repository.update_status(created["id"], "closed")
        events = repository.get_audit_events(20)
        self.assertEqual([event["event_type"] for event in events], ["status_changed", "status_changed", "created"])
        self.assertEqual(events[0]["previous_status"], "review")
        self.assertEqual(events[0]["new_status"], "closed")
        self.assertEqual(events[-1]["actor"], "local-operator:unattributed")

    def test_audit_table_rejects_update_and_delete(self):
        repository = ObservationRepository(self.db, seed_demo=False)
        created = repository.create(payload())
        with repository._connection() as connection:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute("UPDATE audit_events SET actor = 'changed' WHERE observation_id = ?", (created["id"],))
        with repository._connection() as connection:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute("DELETE FROM audit_events WHERE observation_id = ?", (created["id"],))

    def test_trends_return_complete_day_series(self):
        repository = ObservationRepository(self.db, seed_demo=False)
        now = utc_now().replace(microsecond=0)
        repository.create(payload(occurred_at=timestamp_text(now - timedelta(days=1))))
        trends = repository.get_trends(7, now=now)
        self.assertEqual(len(trends["points"]), 7)
        self.assertEqual(trends["observations"], 1)
        self.assertEqual(sum(point["total"] for point in trends["points"]), 1)
        self.assertEqual(trends["points"][-2]["total"], 1)

    def test_quality_report_flags_stale_low_confidence_and_missing_source(self):
        repository = ObservationRepository(self.db, seed_demo=False)
        now = utc_now().replace(microsecond=0)
        repository.create(payload(occurred_at=timestamp_text(now - timedelta(days=45)), confidence=0.2, source_label=""))
        report = repository.get_data_quality(now=now)
        self.assertEqual(report["checked_active"], 1)
        self.assertEqual(report["flags"]["stale_active"], 1)
        self.assertEqual(report["flags"]["low_confidence"], 1)
        self.assertEqual(report["flags"]["missing_source_label"], 1)

    def test_duplicate_candidates_are_review_prompts(self):
        repository = ObservationRepository(self.db, seed_demo=False)
        shared = timestamp_text(utc_now().replace(microsecond=0) - timedelta(hours=2))
        repository.create(payload(occurred_at=shared))
        repository.create(payload(occurred_at=shared, description="Separate report"))
        report = repository.get_data_quality()
        self.assertEqual(report["flags"]["duplicate_candidate_groups"], 1)
        self.assertEqual(report["flags"]["duplicate_candidate_extra_records"], 1)
        self.assertIn("may be separate", report["guidance"]["duplicate_candidate_groups"])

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

    def test_invalid_status_limit_and_trend_range_are_rejected(self):
        repository = ObservationRepository(self.db, seed_demo=False)
        with self.assertRaises(ValueError):
            repository.update_status(1, "unknown")
        with self.assertRaises(ValueError):
            repository.list_observations(101)
        for value in (0, 6, 91, True, "30"):
            with self.assertRaises(ValueError):
                repository.get_trends(value)


if __name__ == "__main__":
    unittest.main()
