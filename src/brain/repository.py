"""SQLite persistence for coarse, non-personal observations."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path
from typing import Iterator

from .domain import STATUSES, normalize_observation, present_observation, timestamp_text, utc_now


DEMO_SCENARIOS = (
    ("North sector", "infrastructure", 5, 0.88, 4, "Synthetic scenario: infrastructure service interruption."),
    ("East sector", "environment", 3, 0.76, 3, "Synthetic scenario: seasonal weather disruption."),
    ("West sector", "logistics", 4, 0.82, 4, "Synthetic scenario: logistics capacity constraint."),
    ("South sector", "public_safety", 2, 0.91, 2, "Synthetic scenario: public-safety coordination notice."),
    ("Central sector", "mobility", 3, 0.67, 3, "Synthetic scenario: transport flow variation."),
    ("North sector", "other", 2, 0.58, 2, "Synthetic scenario: routine cross-agency information update."),
)


class ObservationRepository:
    def __init__(self, database_path: str | Path, seed_demo: bool = True) -> None:
        self.database_path = str(database_path)
        if self.database_path != ":memory:":
            Path(self.database_path).expanduser().resolve().parent.mkdir(
                parents=True, exist_ok=True
            )
        self._initialize(seed_demo=seed_demo)

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.database_path, timeout=5.0)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 5000")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _initialize(self, seed_demo: bool) -> None:
        with self._connection() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS observations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    occurred_at TEXT NOT NULL,
                    sector TEXT NOT NULL,
                    category TEXT NOT NULL,
                    severity INTEGER NOT NULL CHECK (severity BETWEEN 1 AND 5),
                    confidence REAL NOT NULL CHECK (confidence BETWEEN 0 AND 1),
                    exposure INTEGER NOT NULL CHECK (exposure BETWEEN 1 AND 5),
                    description TEXT NOT NULL DEFAULT '',
                    source_label TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'open'
                        CHECK (status IN ('open', 'review', 'closed')),
                    origin TEXT NOT NULL CHECK (origin IN ('synthetic', 'submitted')),
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_observations_occurred
                    ON observations(occurred_at DESC, id DESC);
                CREATE INDEX IF NOT EXISTS idx_observations_status
                    ON observations(status);
                CREATE INDEX IF NOT EXISTS idx_observations_category
                    ON observations(category);
                """
            )
            count = connection.execute("SELECT COUNT(*) FROM observations").fetchone()[0]
            if seed_demo and count == 0:
                now = utc_now()
                rows = []
                for index, item in enumerate(DEMO_SCENARIOS):
                    sector, category, severity, confidence, exposure, description = item
                    occurred = now - timedelta(days=index * 2, hours=index * 3)
                    normalized = normalize_observation(
                        {
                            "occurred_at": timestamp_text(occurred),
                            "sector": sector,
                            "category": category,
                            "severity": severity,
                            "confidence": confidence,
                            "exposure": exposure,
                            "description": description,
                            "source_label": "Synthetic demo",
                        }
                    )
                    rows.append(self._insert_values(normalized, "synthetic", now))
                connection.executemany(
                    """
                    INSERT INTO observations (
                        occurred_at, sector, category, severity, confidence, exposure,
                        description, source_label, status, origin, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'open', ?, ?)
                    """,
                    rows,
                )

    @staticmethod
    def _insert_values(
        observation: dict[str, object], origin: str, created_at=None
    ) -> tuple[object, ...]:
        return (
            observation["occurred_at"],
            observation["sector"],
            observation["category"],
            observation["severity"],
            observation["confidence"],
            observation["exposure"],
            observation["description"],
            observation["source_label"],
            origin,
            timestamp_text(created_at or utc_now()),
        )

    def create(self, observation: dict[str, object]) -> dict[str, object]:
        values = self._insert_values(observation, "submitted")
        with self._connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO observations (
                    occurred_at, sector, category, severity, confidence, exposure,
                    description, source_label, status, origin, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'open', ?, ?)
                """,
                values,
            )
            record = connection.execute(
                "SELECT * FROM observations WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
        return dict(record)

    def list_observations(
        self,
        limit: int = 50,
        status: str | None = None,
        category: str | None = None,
    ) -> list[dict[str, object]]:
        if not 1 <= limit <= 100:
            raise ValueError("limit must be between 1 and 100")
        if status is not None and status not in STATUSES:
            raise ValueError("unsupported status")
        clauses: list[str] = []
        values: list[object] = []
        if status:
            clauses.append("status = ?")
            values.append(status)
        if category:
            clauses.append("category = ?")
            values.append(category)
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        values.append(limit)
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT * FROM observations" + where
                + " ORDER BY occurred_at DESC, id DESC LIMIT ?",
                values,
            ).fetchall()
        return [dict(row) for row in rows]

    def update_status(self, observation_id: int, status: str) -> dict[str, object] | None:
        if status not in STATUSES:
            raise ValueError("unsupported status")
        with self._connection() as connection:
            connection.execute(
                "UPDATE observations SET status = ? WHERE id = ?",
                (status, observation_id),
            )
            row = connection.execute(
                "SELECT * FROM observations WHERE id = ?", (observation_id,)
            ).fetchone()
        return dict(row) if row else None

    def get_summary(self) -> dict[str, object]:
        with self._connection() as connection:
            total = connection.execute(
                "SELECT COUNT(*) FROM observations"
            ).fetchone()[0]
            statuses = {
                row["status"]: row["amount"]
                for row in connection.execute(
                    "SELECT status, COUNT(*) AS amount FROM observations GROUP BY status"
                ).fetchall()
            }
            synthetic = connection.execute(
                "SELECT COUNT(*) FROM observations WHERE origin = 'synthetic'"
            ).fetchone()[0]
            active_rows = connection.execute(
                "SELECT * FROM observations WHERE status != 'closed'"
            )
            distribution = {"low": 0, "moderate": 0, "high": 0, "critical": 0}
            category_counts: dict[str, int] = {}
            sector_counts: dict[str, int] = {}
            scores: list[int] = []
            for row in active_rows:
                record = dict(row)
                risk = present_observation(record)["risk"]
                distribution[risk["band"]] += 1
                scores.append(risk["score"])
                category_counts[record["category"]] = (
                    category_counts.get(record["category"], 0) + 1
                )
                sector_counts[record["sector"]] = sector_counts.get(record["sector"], 0) + 1

        return {
            "total": total,
            "active": statuses.get("open", 0) + statuses.get("review", 0),
            "open": statuses.get("open", 0),
            "in_review": statuses.get("review", 0),
            "closed": statuses.get("closed", 0),
            "synthetic": synthetic,
            "average_risk": round(sum(scores) / len(scores)) if scores else 0,
            "risk_distribution": distribution,
            "categories": [
                {"name": name, "count": count}
                for name, count in sorted(
                    category_counts.items(), key=lambda pair: (-pair[1], pair[0])
                )
            ],
            "sectors": [
                {"name": name, "count": count}
                for name, count in sorted(
                    sector_counts.items(), key=lambda pair: (-pair[1], pair[0])
                )[:6]
            ],
        }
