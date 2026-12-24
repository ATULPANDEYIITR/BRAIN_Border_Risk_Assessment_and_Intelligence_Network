"""BRAIN application entry point."""
from __future__ import annotations

import argparse
import os
import sys

from src.brain.server import create_server


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the local BRAIN border-risk review dashboard."
    )
    parser.add_argument("--host", default=os.getenv("BRAIN_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.getenv("BRAIN_PORT", "8000")))
    parser.add_argument(
        "--db",
        default=os.getenv("BRAIN_DB_PATH", "data/brain.sqlite3"),
        help="SQLite database path (default: data/brain.sqlite3).",
    )
    parser.add_argument(
        "--no-demo-data",
        action="store_true",
        help="Do not add synthetic examples to an empty database.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    seed_demo = _env_bool("BRAIN_SEED_DEMO", True) and not args.no_demo_data

    try:
        server = create_server(args.host, args.port, args.db, seed_demo=seed_demo)
    except OSError as exc:
        print("Unable to start BRAIN: " + str(exc), file=sys.stderr)
        return 1

    if args.host not in {"127.0.0.1", "localhost", "::1"}:
        print(
            "WARNING: non-loopback binding selected. BRAIN has no user authentication "
            "or TLS; do not expose this prototype to an untrusted network.",
            file=sys.stderr,
        )
    print("BRAIN is available at http://{}:{}/".format(args.host, server.server_address[1]))
    print("Database: {}".format(args.db))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down BRAIN.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
