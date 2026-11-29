import json
import sqlite3
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch

from backend.server import RelayDeskHandler, create_server

SAMPLE_PATH = "/api/tickets/TK-1042"
NEW_TICKET = {
    "title": "Refund confirmation",
    "customer": "Avery Brooks",
    "message": "Please confirm that my refund was sent.",
}


class RelayDeskTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.database = root / "relay.sqlite3"
        self.dist = root / "dist"
        self.dist.mkdir()
        self.index = self.dist / "index.html"
        self.index.write_text("<h1>Relay Desk</h1>", encoding="utf-8")
        self.outside = root / "secret.txt"
        self.outside.write_text("outside the frontend", encoding="utf-8")
        log = patch.object(RelayDeskHandler, "log_message")
        log.start()
        self.addCleanup(log.stop)
        self.start_server()
        self.addCleanup(self.stop_server)

    def start_server(self):
        self.server = create_server(self.database, port=0, static_dir=self.dist)
        self.thread = threading.Thread(target=self.server.serve_forever, args=(0.01,))
        self.thread.start()

    def stop_server(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)

    def request(self, method, path, payload=None, *, body=None, headers=None):
        headers = {} if headers is None else headers.copy()
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
            headers.setdefault("Content-Type", "application/json")
        connection = HTTPConnection(*self.server.server_address, timeout=5)
        try:
            connection.request(method, path, body=body, headers=headers)
            response = connection.getresponse()
            content = response.read()
            content_type = response.getheader("Content-Type", "")
            if content and content_type.startswith("application/json"):
                content = json.loads(content)
            return response.status, content, content_type
        finally:
            connection.close()

    def request_json(self, method, path, expected_status, payload=None, **kwargs):
        status, content, content_type = self.request(method, path, payload, **kwargs)
        self.assertEqual(status, expected_status, content)
        self.assertTrue(content_type.startswith("application/json"))
        if status >= 400:
            self.assertEqual(set(content), {"error"})
            self.assertIsInstance(content["error"], str)
        return content

    def get_sample(self):
        return self.request_json("GET", SAMPLE_PATH, 200)["ticket"]

    def test_demo_assignment_status_and_list_share_persisted_ticket(self):
        sample = self.get_sample()
        self.assertEqual(sample["title"], "Duplicate charge on November invoice")
        self.assertEqual((sample["owner"], sample["status"], sample["version"]), (None, "Open", 1))
        assigned = self.request_json(
            "PATCH", SAMPLE_PATH, 200, {"version": 1, "owner": "Alex Morgan"}
        )["ticket"]
        self.assertEqual(assigned["version"], 2)
        investigating = self.request_json(
            "PATCH", SAMPLE_PATH, 200, {"version": 2, "status": "In progress"}
        )["ticket"]
        resolved = self.request_json(
            "PATCH", SAMPLE_PATH, 200, {"version": 3, "status": "Resolved"}
        )["ticket"]
        self.assertEqual((resolved["owner"], resolved["status"], resolved["version"]),
                         ("Alex Morgan", "Resolved", 4))
        self.assertEqual(len(resolved["activity"]), len(sample["activity"]) + 3)
        self.assertIn("Resolved", resolved["activity"][0]["label"])
        self.assertEqual(resolved["activity"][1:], investigating["activity"])
        dates = [datetime.fromisoformat(event["at"].replace("Z", "+00:00"))
                 for event in resolved["activity"]]
        self.assertTrue(all(event["at"].endswith("Z") for event in resolved["activity"]))
        self.assertEqual(sorted(dates, reverse=True), dates)
        tickets = self.request_json("GET", "/api/tickets", 200)["tickets"]
        self.assertEqual(tickets[0], resolved)
        self.assertEqual(self.get_sample(), resolved)

    def test_create_edit_unassign_and_delete(self):
        ticket = self.request_json("POST", "/api/tickets", 201, NEW_TICKET)["ticket"]
        path = "/api/tickets/" + ticket["id"]
        self.assertTrue(ticket["id"].startswith("TK-"))
        self.assertEqual({key: ticket[key] for key in NEW_TICKET}, NEW_TICKET)
        self.assertEqual((ticket["owner"], ticket["status"], ticket["version"]), (None, "Open", 1))
        self.assertEqual(len(ticket["activity"]), 1)
        self.assertEqual(self.request_json("GET", path, 200)["ticket"], ticket)

        changed = self.request_json(
            "PATCH", path, 200, {"version": 1, "title": "  Refund received ", "owner": "Jamie Rivera"}
        )["ticket"]
        self.assertEqual((changed["title"], changed["owner"], changed["version"]),
                         ("Refund received", "Jamie Rivera", 2))
        self.assertEqual(len(changed["activity"]), 3)
        unassigned = self.request_json("PATCH", path, 200, {"version": 2, "owner": None})["ticket"]
        self.assertIsNone(unassigned["owner"])
        same = self.request_json("PATCH", path, 200, {"version": 3, "owner": None})["ticket"]
        self.assertEqual(same, unassigned)

        status, content, _ = self.request("DELETE", path + "?version=3")
        self.assertEqual((status, content), (204, b""))
        self.request_json("GET", path, 404)
        self.assertNotIn(ticket["id"], [item["id"] for item in
                                       self.request_json("GET", "/api/tickets", 200)["tickets"]])
        with closing(sqlite3.connect(self.database)) as connection, connection:
            count = connection.execute(
                "SELECT COUNT(*) FROM activity WHERE ticket_id = ?", (int(ticket["id"][3:]),)
            ).fetchone()[0]
        self.assertEqual(count, 0)

    def test_simultaneous_edits_and_stale_deletion(self):
        start = threading.Barrier(2)

        def edit(status):
            start.wait(timeout=5)
            return self.request("PATCH", SAMPLE_PATH, {"version": 1, "status": status})

        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(edit, ("In progress", "Resolved")))
        self.assertEqual(sorted(response[0] for response in responses), [200, 409])
        saved = next(content["ticket"] for code, content, _ in responses if code == 200)
        self.assertEqual(saved["version"], 2)
        self.assertEqual(len(saved["activity"]), 2)
        self.request_json("DELETE", SAMPLE_PATH + "?version=1", 409)
        self.assertEqual(self.get_sample(), saved)

    def test_activity_failure_rolls_back_ticket_and_version(self):
        before = self.get_sample()
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute("""
                CREATE TRIGGER fail_activity BEFORE INSERT ON activity
                WHEN NEW.label = 'Status changed to Resolved'
                BEGIN
                    SELECT RAISE(ABORT, 'simulated activity failure');
                END
            """)
        self.request_json(
            "PATCH", SAMPLE_PATH, 500, {"version": 1, "owner": "Alex Morgan", "status": "Resolved"}
        )
        self.assertEqual(self.get_sample(), before)

    def test_restart_preserves_edits_and_does_not_reseed(self):
        original = self.request_json("GET", "/api/tickets", 200)["tickets"]
        changed = self.request_json("PATCH", SAMPLE_PATH, 200, {"version": 1, "status": "Resolved"})["ticket"]
        removed = original[-1]
        self.assertEqual(self.request("DELETE", f"/api/tickets/{removed['id']}?version=1")[0], 204)
        created = self.request_json("POST", "/api/tickets", 201, NEW_TICKET)["ticket"]

        self.stop_server()
        self.start_server()
        tickets = self.request_json("GET", "/api/tickets", 200)["tickets"]
        self.assertEqual(len(tickets), len(original))
        self.assertEqual(tickets[0], created)
        self.assertEqual(self.get_sample(), changed)
        self.request_json("GET", "/api/tickets/" + removed["id"], 404)

    def test_database_files_are_isolated(self):
        self.assertEqual(self.request_json("POST", "/api/tickets", 201, NEW_TICKET)["ticket"]["title"],
                         NEW_TICKET["title"])
        temp_database = self.database
        self.stop_server()
        self.database = self.database.with_name("other.sqlite3")
        self.start_server()
        self.assertNotIn(NEW_TICKET["title"], [ticket["title"] for ticket in
                                             self.request_json("GET", "/api/tickets", 200)["tickets"]])
        self.stop_server()
        self.database = temp_database
        self.start_server()
        self.assertEqual(self.request_json("GET", "/api/tickets", 200)["tickets"][0]["title"],
                         NEW_TICKET["title"])

    def test_invalid_requests_do_not_change_ticket(self):
        before = self.get_sample()
        for payload in (
            {"version": True, "status": "Resolved"},
            {"version": 0, "status": "Resolved"},
            {"version": 1},
            {"version": 1, "owner": "Unassigned"},
            {"version": 1, "status": "Done"},
            {"version": 1, "title": "  "},
            {"version": 1, "title": "x" * 201},
            {"version": 1, "unexpected": "hello"},
        ):
            with self.subTest(payload=payload):
                self.request_json("PATCH", SAMPLE_PATH, 400, payload)
        self.request_json("POST", "/api/tickets", 400, {"title": "missing fields"})
        self.request_json("POST", "/api/tickets", 415, body=b"{}")
        self.request_json("POST", "/api/tickets", 400, body=b"{",
                          headers={"Content-Type": "application/json"})
        self.request_json("POST", "/api/tickets", 413, body=b"x" * (128 * 1024 + 1),
                          headers={"Content-Type": "application/json"})
        self.request_json("DELETE", SAMPLE_PATH, 400)
        self.request_json("DELETE", SAMPLE_PATH + "?version=1&version=2", 400)
        self.request_json("PATCH", "/api/tickets/TK-1", 404, {"version": 1, "status": "Resolved"})
        self.assertEqual(self.get_sample(), before)

    def test_static_assets_stay_inside_frontend_dist(self):
        assets = self.dist / "assets"
        assets.mkdir()
        (assets / "app.js").write_text("void 0", encoding="utf-8")
        (self.dist / "leak.txt").symlink_to(self.outside)
        (self.dist / "outside").symlink_to(self.outside.parent, target_is_directory=True)
        self.assertEqual(self.request("GET", "/")[:2], (200, self.index.read_bytes()))
        self.assertEqual(self.request("HEAD", "/")[:2], (200, b""))
        self.assertEqual(self.request("GET", "/assets/app.js?v=1")[:2], (200, b"void 0"))
        for path in ("/../secret.txt", "/%2e%2e/secret.txt", "/%2e%2e%2fsecret.txt",
                     "/..%5csecret.txt", "/leak.txt", "/outside/secret.txt", "/assets/",
                     "/api/absent"):
            with self.subTest(path=path):
                self.request_json("GET", path, 404)


if __name__ == "__main__":
    unittest.main()
