import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from src.brain.server import create_server


class ServerIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.server = create_server(
            "127.0.0.1", 0, str(Path(self.temp.name) / "api.sqlite3"), seed_demo=False
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = "http://127.0.0.1:{}".format(self.server.server_address[1])

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.temp.cleanup()

    def request(self, path, method="GET", body=None, content_type="application/json"):
        data = None if body is None else body if isinstance(body, bytes) else json.dumps(body).encode()
        request = Request(
            self.base + path,
            data=data,
            method=method,
            headers={"Content-Type": content_type} if data is not None else {},
        )
        return urlopen(request, timeout=3)

    def test_health_and_security_headers(self):
        response = self.request("/api/v1/health")
        payload = json.loads(response.read())
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response.headers["X-Frame-Options"], "DENY")
        self.assertIn("default-src 'self'", response.headers["Content-Security-Policy"])

    def test_static_dashboard_is_served(self):
        response = self.request("/")
        self.assertEqual(response.status, 200)
        self.assertIn("text/html", response.headers["Content-Type"])
        self.assertIn(b"Situation overview", response.read())

    def test_create_list_summary_and_status_update(self):
        payload = {
            "sector": "South sector",
            "category": "public_safety",
            "severity": 3,
            "confidence": 0.75,
            "exposure": 2,
            "description": "Integration test observation.",
        }
        created = json.loads(self.request("/api/v1/observations", "POST", payload).read())
        item = created["item"]
        self.assertEqual(item["origin"], "submitted")
        self.assertIn("risk", item)
        listed = json.loads(self.request("/api/v1/observations?limit=10").read())
        self.assertEqual(listed["count"], 1)
        summary = json.loads(self.request("/api/v1/summary").read())
        self.assertEqual(summary["active"], 1)
        updated = json.loads(
            self.request(
                "/api/v1/observations/{}/status".format(item["id"]),
                "PATCH",
                {"status": "review"},
            ).read()
        )
        self.assertEqual(updated["item"]["status"], "review")

    def test_invalid_payload_and_wrong_content_type_are_rejected(self):
        with self.assertRaises(HTTPError) as invalid:
            self.request("/api/v1/observations", "POST", {"sector": ""})
        self.assertEqual(invalid.exception.code, 400)
        with self.assertRaises(HTTPError) as content_type:
            self.request(
                "/api/v1/observations",
                "POST",
                b'{"sector":"x"}',
                content_type="text/plain",
            )
        self.assertEqual(content_type.exception.code, 400)

    def test_oversized_payload_is_rejected(self):
        body = b" " * (16 * 1024 + 1)
        with self.assertRaises(HTTPError) as response:
            self.request("/api/v1/observations", "POST", body)
        self.assertEqual(response.exception.code, 413)

    def test_missing_observation_and_unknown_route_are_404(self):
        with self.assertRaises(HTTPError) as missing:
            self.request("/api/v1/observations/999/status", "PATCH", {"status": "closed"})
        self.assertEqual(missing.exception.code, 404)
        with self.assertRaises(HTTPError) as unknown:
            self.request("/not-a-route")
        self.assertEqual(unknown.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
