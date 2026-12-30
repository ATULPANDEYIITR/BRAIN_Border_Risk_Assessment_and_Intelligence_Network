import sqlite3
import tempfile
import unittest
from pathlib import Path

from src.brain.health import check_database
from src.brain.repository import ObservationRepository


class DatabaseHealthTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temp.name) / "brain.sqlite3"

    def tearDown(self):
        self.temp.cleanup()

    def test_reports_healthy_database_and_schema_version(self):
        ObservationRepository(self.database_path, seed_demo=False)

        result = check_database(str(self.database_path))

        self.assertEqual(result, {"database": "ok", "schema_version": 2})

    def test_missing_database_is_not_created_by_health_check(self):
        with self.assertRaises(sqlite3.OperationalError):
            check_database(str(self.database_path))

        self.assertFalse(self.database_path.exists())

    def test_rejects_unsupported_schema_version(self):
        ObservationRepository(self.database_path, seed_demo=False)
        with sqlite3.connect(self.database_path) as connection:
            connection.execute("PRAGMA user_version = 1")

        with self.assertRaisesRegex(sqlite3.DatabaseError, "schema version"):
            check_database(str(self.database_path))

    def test_rejects_corrupt_database_file(self):
        self.database_path.write_text("not a SQLite database", encoding="utf-8")

        with self.assertRaises(sqlite3.DatabaseError):
            check_database(str(self.database_path))

    def test_rejects_ephemeral_in_memory_database(self):
        with self.assertRaisesRegex(sqlite3.OperationalError, "In-memory"):
            check_database(":memory:")


if __name__ == "__main__":
    unittest.main()
