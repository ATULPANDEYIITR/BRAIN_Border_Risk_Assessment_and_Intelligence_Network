"""SQLite persistence and aggregate analytics for BRAIN."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta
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
            Path(self.database_path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)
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

    @staticmethod
    def _append_audit(connection, observation_id, event_type, previous_status, new_status, actor, event_at=None):
        connection.execute(
            """INSERT INTO audit_events
               (event_at, observation_id, event_type, previous_status, new_status, actor)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (timestamp_text(event_at or utc_now()), observation_id, event_type,
             previous_status, new_status, actor),
        )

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
                CREATE INDEX IF NOT EXISTS idx_observations_status ON observations(status);
                CREATE INDEX IF NOT EXISTS idx_observations_category ON observations(category);
                CREATE INDEX IF NOT EXISTS idx_observations_sector_date ON observations(sector, occurred_at);

                CREATE TABLE IF NOT EXISTS audit_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_at TEXT NOT NULL,
                    observation_id INTEGER NOT NULL,
                    event_type TEXT NOT NULL CHECK (event_type IN ('seeded', 'created', 'status_changed')),
                    previous_status TEXT CHECK (previous_status IS NULL OR previous_status IN ('open', 'review', 'closed')),
                    new_status TEXT CHECK (new_status IS NULL OR new_status IN ('open', 'review', 'closed')),
                    actor TEXT NOT NULL,
                    FOREIGN KEY (observation_id) REFERENCES observations(id) ON DELETE RESTRICT
                );
                CREATE INDEX IF NOT EXISTS idx_audit_event_time ON audit_events(event_at DESC, id DESC);
                CREATE INDEX IF NOT EXISTS idx_audit_observation ON audit_events(observation_id, id DESC);
                CREATE TRIGGER IF NOT EXISTS audit_events_no_update
                BEFORE UPDATE ON audit_events
                BEGIN SELECT RAISE(ABORT, 'audit events are append-only'); END;
                CREATE TRIGGER IF NOT EXISTS audit_events_no_delete
                BEFORE DELETE ON audit_events
                BEGIN SELECT RAISE(ABORT, 'audit events are append-only'); END;
                """
            )
            connection.execute("PRAGMA user_version = 2")
            count = connection.execute("SELECT COUNT(*) FROM observations").fetchone()[0]
            if seed_demo and count == 0:
                now = utc_now()
                for index, item in enumerate(DEMO_SCENARIOS):
                    sector, category, severity, confidence, exposure, description = item
                    normalized = normalize_observation({
                        "occurred_at": timestamp_text(now - timedelta(days=index * 2, hours=index * 3)),
                        "sector": sector, "category": category, "severity": severity,
                        "confidence": confidence, "exposure": exposure,
                        "description": description, "source_label": "Synthetic demo",
                    })
                    cursor = connection.execute(
                        """INSERT INTO observations (
                           occurred_at, sector, category, severity, confidence, exposure,
                           description, source_label, status, origin, created_at
                           ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'open', 'synthetic', ?)""",
                        (normalized["occurred_at"], normalized["sector"], normalized["category"],
                         normalized["severity"], normalized["confidence"], normalized["exposure"],
                         normalized["description"], normalized["source_label"], timestamp_text(now)),
                    )
                    self._append_audit(connection, int(cursor.lastrowid), "seeded", None, "open",
                                       "system:synthetic-seed", now)

    def create(self, observation: dict[str, object]) -> dict[str, object]:
        with self._connection() as connection:
            cursor = connection.execute(
                """INSERT INTO observations (
                   occurred_at, sector, category, severity, confidence, exposure,
                   description, source_label, status, origin, created_at
                   ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'open', 'submitted', ?)""",
                (observation["occurred_at"], observation["sector"], observation["category"],
                 observation["severity"], observation["confidence"], observation["exposure"],
                 observation["description"], observation["source_label"], timestamp_text(utc_now())),
            )
            observation_id = int(cursor.lastrowid)
            self._append_audit(connection, observation_id, "created", None, "open",
                               "local-operator:unattributed")
            record = connection.execute("SELECT * FROM observations WHERE id = ?", (observation_id,)).fetchone()
        return dict(record)

    def list_observations(self, limit=50, status=None, category=None):
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("limit must be between 1 and 100")
        if status is not None and status not in STATUSES:
            raise ValueError("unsupported status")
        clauses, values = [], []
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
                "SELECT * FROM observations" + where + " ORDER BY occurred_at DESC, id DESC LIMIT ?",
                values,
            ).fetchall()
        return [dict(row) for row in rows]

    def update_status(self, observation_id: int, status: str):
        if status not in STATUSES:
            raise ValueError("unsupported status")
        with self._connection() as connection:
            existing = connection.execute("SELECT * FROM observations WHERE id = ?", (observation_id,)).fetchone()
            if existing is None:
                return None
            previous = str(existing["status"])
            if previous != status:
                connection.execute("UPDATE observations SET status = ? WHERE id = ?", (status, observation_id))
                self._append_audit(connection, observation_id, "status_changed", previous, status,
                                   "local-operator:unattributed")
            row = connection.execute("SELECT * FROM observations WHERE id = ?", (observation_id,)).fetchone()
        return dict(row) if row else None

    def get_audit_events(self, limit=25):
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("limit must be between 1 and 100")
        with self._connection() as connection:
            rows = connection.execute(
                """SELECT a.id, a.event_at, a.observation_id, a.event_type,
                          a.previous_status, a.new_status, a.actor,
                          o.sector, o.category, o.origin
                   FROM audit_events a INNER JOIN observations o ON o.id = a.observation_id
                   ORDER BY a.event_at DESC, a.id DESC LIMIT ?""",
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_trends(self, days=30, now=None):
        if isinstance(days, bool) or not isinstance(days, int) or not 7 <= days <= 90:
            raise ValueError("days must be an integer from 7 to 90")
        moment = now or utc_now()
        if moment.tzinfo is None:
            raise ValueError("now must be timezone-aware")
        today = moment.date()
        first_day = today - timedelta(days=days - 1)
        after_last = today + timedelta(days=1)
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT * FROM observations WHERE occurred_at >= ? AND occurred_at < ? ORDER BY occurred_at",
                (first_day.isoformat() + "T00:00:00Z", after_last.isoformat() + "T00:00:00Z"),
            ).fetchall()
        buckets, category_counts = {}, {}
        for row in rows:
            record = dict(row)
            day = str(record["occurred_at"])[:10]
            buckets.setdefault(day, []).append(record)
            category_counts[record["category"]] = category_counts.get(record["category"], 0) + 1
        points, active_total = [], 0
        for offset in range(days):
            day = (first_day + timedelta(days=offset)).isoformat()
            records = buckets.get(day, [])
            active = sum(1 for item in records if item["status"] != "closed")
            scores = [present_observation(item, now=moment)["risk"]["score"] for item in records]
            active_total += active
            points.append({
                "date": day, "total": len(records), "active": active,
                "closed": len(records) - active,
                "average_risk": round(sum(scores) / len(scores)) if scores else 0,
            })
        return {
            "days": days, "from": first_day.isoformat(), "to": today.isoformat(),
            "observations": len(rows), "active_observations": active_total, "points": points,
            "categories": [{"name": name, "count": count} for name, count in
                           sorted(category_counts.items(), key=lambda pair: (-pair[1], pair[0]))],
            "disclaimer": "Counts describe recorded observations, not incident probability or forecast.",
        }

    def get_data_quality(self, now=None):
        moment = now or utc_now()
        if moment.tzinfo is None:
            raise ValueError("now must be timezone-aware")
        cutoff = moment - timedelta(days=30)
        with self._connection() as connection:
            rows = connection.execute("SELECT * FROM observations WHERE status != 'closed'").fetchall()
        active = [dict(row) for row in rows]
        duplicate_groups = {}
        for record in active:
            key = (str(record["sector"]).strip().casefold(), str(record["category"]),
                   str(record["occurred_at"])[:10])
            duplicate_groups[key] = duplicate_groups.get(key, 0) + 1
        repeated = [count for count in duplicate_groups.values() if count > 1]
        flags = {
            "stale_active": sum(1 for item in active if
                datetime.fromisoformat(str(item["occurred_at"]).replace("Z", "+00:00")) < cutoff),
            "low_confidence": sum(1 for item in active if float(item["confidence"]) < 0.5),
            "missing_source_label": sum(1 for item in active if not str(item["source_label"]).strip()),
            "duplicate_candidate_groups": len(repeated),
            "duplicate_candidate_extra_records": sum(count - 1 for count in repeated),
        }
        return {
            "checked_active": len(active), "flags": flags,
            "guidance": {
                "stale_active": "Open or in-review records older than 30 days; confirm whether they remain current.",
                "low_confidence": "Records below 0.50 confidence; seek corroboration before relying on them.",
                "missing_source_label": "Records without a non-identifying source category; add provenance where appropriate.",
                "duplicate_candidate_groups": "Same sector, category, and UTC occurrence day; review manually because these may be separate observations.",
            },
            "disclaimer": "Quality flags are review prompts, not proof of error or misconduct.",
        }

    def get_summary(self):
        with self._connection() as connection:
            total = connection.execute("SELECT COUNT(*) FROM observations").fetchone()[0]
            statuses = {row["status"]: row["amount"] for row in connection.execute(
                "SELECT status, COUNT(*) AS amount FROM observations GROUP BY status").fetchall()}
            synthetic = connection.execute(
                "SELECT COUNT(*) FROM observations WHERE origin = 'synthetic'").fetchone()[0]
            active_rows = connection.execute("SELECT * FROM observations WHERE status != 'closed'")
            distribution = {"low": 0, "moderate": 0, "high": 0, "critical": 0}
            category_counts, sector_counts, scores = {}, {}, []
            for row in active_rows:
                record = dict(row)
                risk = present_observation(record)["risk"]
                distribution[risk["band"]] += 1
                scores.append(risk["score"])
                category_counts[record["category"]] = category_counts.get(record["category"], 0) + 1
                sector_counts[record["sector"]] = sector_counts.get(record["sector"], 0) + 1
        return {
            "total": total, "active": statuses.get("open", 0) + statuses.get("review", 0),
            "open": statuses.get("open", 0), "in_review": statuses.get("review", 0),
            "closed": statuses.get("closed", 0), "synthetic": synthetic,
            "average_risk": round(sum(scores) / len(scores)) if scores else 0,
            "risk_distribution": distribution,
            "categories": [{"name": name, "count": count} for name, count in
                           sorted(category_counts.items(), key=lambda pair: (-pair[1], pair[0]))],
            "sectors": [{"name": name, "count": count} for name, count in
                        sorted(sector_counts.items(), key=lambda pair: (-pair[1], pair[0]))[:6]],
        }
