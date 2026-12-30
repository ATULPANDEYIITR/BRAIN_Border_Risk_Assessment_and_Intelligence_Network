"""Read-only readiness checks for the local SQLite store."""
from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 2
REQUIRED_TABLES = frozenset({"observations", "audit_events"})


def check_database(database_path: str) -> dict[str, Any]:
    """Return database readiness metadata without creating or changing the DB.

    A missing database is deliberately not opened with SQLite's default
    create-on-connect behaviour. The health endpoint must not make an absent
    or replaced database look healthy by creating an empty file.
    """
    if database_path == ":memory:":
        raise sqlite3.OperationalError(
            "In-memory databases are not supported by the multi-connection repository."
        )

    path = Path(database_path).expanduser()
    if not path.is_file():
        raise sqlite3.OperationalError("The configured database file is unavailable.")

    read_only_uri = path.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(read_only_uri, uri=True, timeout=2.0)) as connection:
        version_row = connection.execute("PRAGMA user_version").fetchone()
        schema_version = int(version_row[0]) if version_row else 0
        if schema_version != SCHEMA_VERSION:
            raise sqlite3.DatabaseError(
                "Database schema version {} is not supported.".format(schema_version)
            )

        rows = connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' "
            "AND name IN ('observations', 'audit_events')"
        ).fetchall()
        available_tables = {str(row[0]) for row in rows}
        missing_tables = REQUIRED_TABLES - available_tables
        if missing_tables:
            raise sqlite3.DatabaseError(
                "Required database tables are unavailable."
            )

        # Execute fixed, read-only queries against the tables used by the app.
        connection.execute("SELECT 1 FROM observations LIMIT 1").fetchone()
        connection.execute("SELECT 1 FROM audit_events LIMIT 1").fetchone()

    return {"database": "ok", "schema_version": schema_version}
