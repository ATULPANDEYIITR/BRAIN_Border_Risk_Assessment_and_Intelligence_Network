"""HTTP server for the BRAIN dashboard and versioned JSON API."""
from __future__ import annotations

import json
import re
import sqlite3
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import __version__
from .domain import CATEGORIES, STATUSES, ValidationError, normalize_observation, present_observation
from .health import check_database
from .repository import ObservationRepository

WEB_ROOT = Path(__file__).parent / "web"
MAX_BODY_BYTES = 16 * 1024
STATUS_PATH = re.compile(r"^/api/v1/observations/([1-9][0-9]*)/status$")


class BRAINHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def create_server(host="127.0.0.1", port=8000, database_path="data/brain.sqlite3", seed_demo=True):
    repository = ObservationRepository(database_path, seed_demo=seed_demo)

    class Handler(BaseHTTPRequestHandler):
        server_version = "BRAIN"
        sys_version = ""

        def _send_json(self, status, payload):
            body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self._security_headers()
            self.end_headers()
            self.wfile.write(body)
            self.close_connection = True

        def _security_headers(self):
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
                "connect-src 'self'; object-src 'none'; base-uri 'none'; "
                "frame-ancestors 'none'; form-action 'self'",
            )
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")

        def _error(self, status, code, message):
            self._send_json(status, {"error": {"code": code, "message": message}})

        def send_error(self, code, message=None, explain=None):
            status = int(code)
            self._error(status, "http_error", message or HTTPStatus(status).phrase)

        def _serve_static(self, name):
            allowed = {
                "index.html": ("text/html; charset=utf-8", "index.html"),
                "app.css": ("text/css; charset=utf-8", "app.css"),
                "app.js": ("text/javascript; charset=utf-8", "app.js"),
            }
            if name not in allowed:
                self._error(404, "not_found", "Resource not found.")
                return
            content_type, filename = allowed[name]
            try:
                body = (WEB_ROOT / filename).read_bytes()
            except OSError:
                self._error(500, "static_unavailable", "The dashboard asset is unavailable.")
                return
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self._security_headers()
            self.end_headers()
            self.wfile.write(body)
            self.close_connection = True

        def _read_json(self):
            if not self.headers.get("Content-Type", "").lower().startswith("application/json"):
                raise ValidationError("Content-Type must be application/json.")
            raw_length = self.headers.get("Content-Length")
            if raw_length is None:
                raise ValidationError("Content-Length is required.")
            try:
                length = int(raw_length)
            except ValueError as exc:
                raise ValidationError("Content-Length is invalid.") from exc
            if length < 1:
                raise ValidationError("A JSON request body is required.")
            if length > MAX_BODY_BYTES:
                raise OverflowError("Request body exceeds the 16 KB limit.")
            try:
                payload = json.loads(self.rfile.read(length).decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise ValidationError("Request body must contain valid UTF-8 JSON.") from exc
            if not isinstance(payload, dict):
                raise ValidationError("Request body must be a JSON object.")
            return payload

        def do_GET(self):
            parsed = urlsplit(self.path)
            path = parsed.path
            query = parse_qs(parsed.query, keep_blank_values=True)
            if path in {"/", "/index.html"}:
                self._serve_static("index.html")
                return
            if path == "/app.css":
                self._serve_static("app.css")
                return
            if path == "/app.js":
                self._serve_static("app.js")
                return
            if path == "/api/v1/health":
                try:
                    database_health = check_database(repository.database_path)
                except (OSError, sqlite3.Error):
                    self._send_json(503, {
                        "status": "degraded",
                        "service": "BRAIN",
                        "version": __version__,
                        "database": "unavailable",
                    })
                    return
                self._send_json(200, {
                    "status": "ok",
                    "service": "BRAIN",
                    "version": __version__,
                    **database_health,
                })
                return
            if path == "/api/v1/summary":
                self._send_json(200, repository.get_summary())
                return
            if path == "/api/v1/analytics/trends":
                raw_days = query.get("days", ["30"])[0]
                if not raw_days.isdigit():
                    self._error(400, "invalid_days", "days must be an integer from 7 to 90.")
                    return
                try:
                    result = repository.get_trends(int(raw_days))
                except ValueError:
                    self._error(400, "invalid_days", "days must be an integer from 7 to 90.")
                    return
                self._send_json(200, result)
                return
            if path == "/api/v1/analytics/quality":
                self._send_json(200, repository.get_data_quality())
                return
            if path == "/api/v1/audit":
                raw_limit = query.get("limit", ["25"])[0]
                if not raw_limit.isdigit() or not 1 <= int(raw_limit) <= 100:
                    self._error(400, "invalid_limit", "limit must be an integer from 1 to 100.")
                    return
                self._send_json(200, {"items": repository.get_audit_events(int(raw_limit)), "limit": int(raw_limit)})
                return
            if path == "/api/v1/observations":
                raw_limit = query.get("limit", ["50"])[0]
                if not raw_limit.isdigit() or not 1 <= int(raw_limit) <= 100:
                    self._error(400, "invalid_limit", "limit must be an integer from 1 to 100.")
                    return
                status = query.get("status", [None])[0]
                category = query.get("category", [None])[0]
                if status not in (None, "") and status not in STATUSES:
                    self._error(400, "invalid_status", "Unsupported status filter.")
                    return
                if category not in (None, "") and category not in CATEGORIES:
                    self._error(400, "invalid_category", "Unsupported category filter.")
                    return
                rows = repository.list_observations(int(raw_limit), status=status or None, category=category or None)
                items = [present_observation(row) for row in rows]
                self._send_json(200, {"items": items, "count": len(items), "limit": int(raw_limit)})
                return
            self._error(404, "not_found", "Route not found.")

        def do_POST(self):
            if urlsplit(self.path).path != "/api/v1/observations":
                self._error(404, "not_found", "Route not found.")
                return
            try:
                normalized = normalize_observation(self._read_json())
                record = repository.create(normalized)
            except OverflowError as exc:
                self._error(413, "payload_too_large", str(exc))
                return
            except ValidationError as exc:
                self._error(400, "invalid_observation", str(exc))
                return
            except sqlite3.Error:
                self._error(500, "storage_error", "The observation could not be saved.")
                return
            self._send_json(201, {"item": present_observation(record)})

        def do_PATCH(self):
            match = STATUS_PATH.fullmatch(urlsplit(self.path).path)
            if not match:
                self._error(404, "not_found", "Route not found.")
                return
            try:
                payload = self._read_json()
                if set(payload) != {"status"}:
                    raise ValidationError("The status update must contain only the status field.")
                status = payload["status"]
                if not isinstance(status, str) or status not in STATUSES:
                    raise ValidationError("status must be open, review, or closed.")
                record = repository.update_status(int(match.group(1)), status)
            except OverflowError as exc:
                self._error(413, "payload_too_large", str(exc))
                return
            except ValidationError as exc:
                self._error(400, "invalid_status", str(exc))
                return
            except sqlite3.Error:
                self._error(500, "storage_error", "The observation status could not be updated.")
                return
            if record is None:
                self._error(404, "not_found", "Observation not found.")
                return
            self._send_json(200, {"item": present_observation(record)})

        def log_message(self, format, *args):
            super().log_message(format, *args)

    server = BRAINHTTPServer((host, port), Handler)
    server.repository = repository
    return server
