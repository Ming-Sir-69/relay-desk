"""Exercise the Relay Desk API through its normal command-line entry point."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from http.client import HTTPConnection
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Barrier
import time
import unittest


PROJECT_ROOT = Path(__file__).resolve().parents[1]
TICKETS = "/api/tickets"
SAMPLE_ID = "TK-1042"
TICKET_INPUT = {
    "title": "Export missing invoice lines",
    "customer": "Rowan Parker",
    "message": "Two invoice lines are missing from the export.",
}


class TicketAPITest(unittest.TestCase):
    def setUp(self):
        workspace = TemporaryDirectory(prefix="relay-desk-test-")
        self.addCleanup(workspace.cleanup)
        self.db_path = Path(workspace.name) / "test.sqlite3"
        self.log_path = Path(workspace.name) / "server.log"
        self.process = None
        self.addCleanup(self.stop_server)
        self.start_server()

    def start_server(self):
        with self.log_path.open("wb") as log:
            self.process = subprocess.Popen(
                [
                    sys.executable, "-m", "backend.server", "--port", "0",
                    "--db", str(self.db_path),
                ],
                cwd=PROJECT_ROOT,
                stdout=log,
                stderr=subprocess.STDOUT,
            )

        deadline = time.monotonic() + 8
        while self.process.poll() is None and time.monotonic() < deadline:
            log = self.log_path.read_text(encoding="utf-8", errors="replace")
            address = re.search(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})\b", log)
            if address:
                self.port = int(address[1])
                return
            time.sleep(0.025)

        self.fail(f"Relay Desk did not start:\n{self.log_path.read_text(errors='replace')}")

    def stop_server(self):
        if self.process is None or self.process.poll() is not None:
            return
        self.process.terminate()
        try:
            self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait(timeout=5)

    def request(self, method, path=TICKETS, data=None, *, raw=None, content_type="application/json"):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8") if data is not None else raw
        headers = {"Content-Type": content_type} if body is not None else {}
        connection = HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            connection.request(method, path, body=body, headers=headers)
            response = connection.getresponse()
            payload = response.read()
        finally:
            connection.close()
        if response.status == 204:
            self.assertEqual(payload, b"")
            return response.status, None
        self.assertEqual(response.headers.get_content_type(), "application/json")
        return response.status, json.loads(payload)

    @staticmethod
    def ticket_path(ticket_id):
        return f"{TICKETS}/{ticket_id}"

    def assert_error(self, result, status):
        actual_status, body = result
        self.assertEqual(actual_status, status, body)
        self.assertIsInstance(body.get("error"), str)
        self.assertTrue(body["error"].strip())

    def assert_activity(self, activity, count):
        self.assertEqual(len(activity), count, activity)
        times = []
        for event in activity:
            self.assertIsInstance(event["label"], str)
            self.assertTrue(event["label"].strip())
            stamp = datetime.fromisoformat(event["at"].replace("Z", "+00:00"))
            self.assertEqual(stamp.utcoffset(), timedelta(0))
            times.append(stamp)
        self.assertEqual(times, sorted(times, reverse=True))

    def list_tickets(self):
        status, body = self.request("GET")
        self.assertEqual(status, 200, body)
        return body["tickets"]

    def get_ticket(self, ticket_id):
        status, body = self.request("GET", self.ticket_path(ticket_id))
        self.assertEqual(status, 200, body)
        return body["ticket"]

    def create_ticket(self, data=None):
        status, body = self.request("POST", data=TICKET_INPUT if data is None else data)
        self.assertEqual(status, 201, body)
        return body["ticket"]

    def update_ticket(self, ticket, **fields):
        payload = {"version": ticket["version"], **fields}
        status, body = self.request("PATCH", self.ticket_path(ticket["id"]), payload)
        self.assertEqual(status, 200, body)
        return body["ticket"]

    def delete_ticket(self, ticket):
        path = self.ticket_path(ticket["id"])
        return self.request("DELETE", f"{path}?version={ticket['version']}")

    def assert_readback(self, ticket):
        self.assertEqual(self.get_ticket(ticket["id"]), ticket)
        matches = [item for item in self.list_tickets() if item["id"] == ticket["id"]]
        self.assertEqual(matches, [ticket])

    def test_seed_lists_one_open_unassigned_demo_ticket(self):
        matches = [item for item in self.list_tickets() if item["id"] == SAMPLE_ID]
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0], self.get_ticket(SAMPLE_ID))
        self.assertEqual(matches[0]["status"], "Open")
        self.assertIsNone(matches[0]["owner"])
        self.assertTrue(matches[0]["activity"])

    def test_create_read_update_delete(self):
        ticket = self.create_ticket({key: f" \t{value}\n" for key, value in TICKET_INPUT.items()})
        for field, expected in TICKET_INPUT.items():
            self.assertEqual(ticket[field], expected)
        self.assertIsInstance(ticket["id"], str)
        self.assertTrue(ticket["id"])
        self.assertEqual(ticket["status"], "Open")
        self.assertIsNone(ticket["owner"])
        self.assertIs(type(ticket["version"]), int)
        self.assertEqual(ticket["version"], 1)
        self.assert_activity(ticket["activity"], 1)
        self.assert_readback(ticket)

        newer = self.create_ticket({**TICKET_INPUT, "title": "Restore the invoice attachment"})
        self.assertNotEqual(ticket["id"], newer["id"])
        self.assertEqual(self.list_tickets()[:2], [newer, ticket])

        changed = self.update_ticket(ticket, owner="Alex Morgan", status="In progress")
        for field in (*TICKET_INPUT, "id"):
            self.assertEqual(changed[field], ticket[field])
        self.assertEqual(changed["owner"], "Alex Morgan")
        self.assertEqual(changed["status"], "In progress")
        self.assertEqual(changed["version"], 2)
        self.assertEqual(changed["activity"][2:], ticket["activity"])
        self.assert_activity(changed["activity"], 3)
        self.assert_readback(changed)
        self.assertEqual(self.list_tickets()[:2], [newer, changed])

        self.assertEqual(self.delete_ticket(changed), (204, None))
        self.assert_error(self.request("GET", self.ticket_path(ticket["id"])), 404)
        self.assert_error(self.delete_ticket(changed), 404)
        self.assertNotIn(ticket["id"], {item["id"] for item in self.list_tickets()})
        self.assert_readback(newer)

    def test_patch_editable_fields_and_noop(self):
        ticket = self.create_ticket()
        assigned = self.update_ticket(ticket, owner="Jamie Rivera")
        self.assertEqual(assigned["owner"], "Jamie Rivera")
        self.assertEqual(assigned["version"], 2)
        self.assert_activity(assigned["activity"], 2)

        expected = {
            "title": "Invoice issue resolved",
            "customer": "Jun Lin",
            "message": "The corrected export includes both lines.",
            "owner": None,
            "status": "Resolved",
        }
        edits = {**expected, **{field: f"  {expected[field]}  " for field in TICKET_INPUT}}
        changed = self.update_ticket(assigned, **edits)
        self.assertEqual({field: changed[field] for field in edits}, expected)
        self.assertEqual(changed["version"], 3)
        self.assert_activity(changed["activity"], 7)
        self.assertEqual(changed["activity"][5:], assigned["activity"])
        self.assertEqual(self.update_ticket(changed, **edits), changed)
        self.assert_readback(changed)

    def test_text_limits_accept_unicode_at_the_documented_boundaries(self):
        limits = {"title": "帳" * 200, "customer": "林" * 120, "message": "款" * 10_000}
        ticket = self.create_ticket(limits)
        self.assertEqual({field: ticket[field] for field in limits}, limits)
        self.assert_readback(ticket)

    def test_invalid_requests_leave_existing_state_unchanged(self):
        ticket = self.create_ticket()
        path = self.ticket_path(ticket["id"])
        before = self.list_tickets()
        invalid_requests = [
            ("missing title", "POST", TICKETS, {"customer": "Rowan", "message": "Text"}),
            ("blank message", "POST", TICKETS, {**TICKET_INPUT, "message": " \n\t"}),
            ("non-string customer", "POST", TICKETS, {**TICKET_INPUT, "customer": 123}),
            ("long title", "POST", TICKETS, {**TICKET_INPUT, "title": "a" * 201}),
            ("long customer", "POST", TICKETS, {**TICKET_INPUT, "customer": "b" * 121}),
            ("long message", "POST", TICKETS, {**TICKET_INPUT, "message": "c" * 10_001}),
            ("missing version", "PATCH", path, {"status": "In progress"}),
            ("boolean version", "PATCH", path, {"version": True, "status": "In progress"}),
            ("no editable fields", "PATCH", path, {"version": 1}),
            ("invalid owner", "PATCH", path, {"version": 1, "owner": "Taylor", "status": "Resolved"}),
            ("invalid status", "PATCH", path, {"version": 1, "owner": "Alex Morgan", "status": "Pending"}),
            ("invalid title", "PATCH", path, {"version": 1, "title": "  ", "status": "Resolved"}),
            ("missing delete version", "DELETE", path, None),
            ("zero delete version", "DELETE", f"{path}?version=0", None),
        ]
        for name, method, endpoint, payload in invalid_requests:
            with self.subTest(name=name):
                self.assert_error(self.request(method, endpoint, payload), 400)
                self.assertEqual(self.get_ticket(ticket["id"]), ticket)
                self.assertEqual(self.list_tickets(), before)

    def test_invalid_body_and_missing_route_return_json_errors(self):
        before = self.list_tickets()
        self.assert_error(self.request("POST", raw=b"{"), 400)
        self.assert_error(self.request("POST", raw=b"[]"), 400)
        self.assert_error(self.request("POST", raw=b" " * (128 * 1024 + 1)), 413)
        self.assert_error(self.request("POST", data=TICKET_INPUT, content_type="text/plain"), 415)
        self.assert_error(self.request("GET", "/api/unknown-route"), 404)
        self.assertEqual(self.list_tickets(), before)

    def test_stale_patch_and_delete_preserve_the_newer_ticket(self):
        old = self.create_ticket()
        current = self.update_ticket(old, owner="Alex Morgan", status="Resolved")
        self.assert_error(
            self.request("PATCH", self.ticket_path(old["id"]), {"version": 1, "status": "Open"}),
            409,
        )
        self.assert_error(self.delete_ticket(old), 409)
        self.assert_readback(current)
        self.assertEqual(self.delete_ticket(current), (204, None))
        self.assert_error(self.request("GET", self.ticket_path(old["id"])), 404)

    def test_simultaneous_updates_save_one_winner_and_its_activity(self):
        start = Barrier(2)
        ticket = self.create_ticket()
        path = self.ticket_path(ticket["id"])

        def change_owner(owner):
            start.wait(timeout=5)
            result = self.request("PATCH", path, {"version": 1, "owner": owner})
            return owner, result

        with ThreadPoolExecutor(max_workers=2) as workers:
            outcomes = list(workers.map(change_owner, ["Alex Morgan", "Jamie Rivera"]))

        self.assertEqual(sorted(result[0] for _, result in outcomes), [200, 409], outcomes)
        winner, (_, body) = next(outcome for outcome in outcomes if outcome[1][0] == 200)
        self.assert_error(next(result for _, result in outcomes if result[0] == 409), 409)
        changed = body["ticket"]
        self.assertEqual(changed["owner"], winner)
        self.assertEqual(changed["version"], 2)
        self.assert_activity(changed["activity"], 2)
        self.assertEqual(changed["activity"][1:], ticket["activity"])
        self.assert_readback(changed)

    def test_simultaneous_creates_keep_both_tickets_and_their_activities(self):
        start = Barrier(2)

        def create_with_title(title):
            start.wait(timeout=5)
            return self.create_ticket({**TICKET_INPUT, "title": title})

        titles = ["PDF export is incomplete", "Email receipt did not arrive"]
        with ThreadPoolExecutor(max_workers=2) as workers:
            created = list(workers.map(create_with_title, titles))

        self.assertEqual([ticket["title"] for ticket in created], titles)
        self.assertNotEqual(created[0]["id"], created[1]["id"])
        for ticket in created:
            self.assertEqual(ticket["version"], 1)
            self.assert_activity(ticket["activity"], 1)
            self.assert_readback(ticket)

    def test_restart_keeps_updates_and_does_not_restore_deleted_samples(self):
        initial = self.list_tickets()
        demo = self.get_ticket(SAMPLE_ID)
        self.assertEqual(self.delete_ticket(demo), (204, None))
        created = self.create_ticket()
        changed = self.update_ticket(created, owner="Jamie Rivera", status="Resolved")
        expected = [changed] + [ticket for ticket in initial if ticket["id"] != SAMPLE_ID]

        self.stop_server()
        self.start_server()

        self.assertEqual(self.list_tickets(), expected)
        self.assertEqual(self.get_ticket(created["id"]), changed)
        self.assert_error(self.request("GET", self.ticket_path(SAMPLE_ID)), 404)

    def test_restart_after_every_ticket_is_deleted_keeps_the_list_empty(self):
        initial = self.list_tickets()
        self.assertTrue(initial)
        for ticket in initial:
            self.assertEqual(self.delete_ticket(ticket), (204, None))
        self.assertEqual(self.list_tickets(), [])

        self.stop_server()
        self.start_server()

        self.assertEqual(self.list_tickets(), [])
        created = self.create_ticket()
        self.assertEqual(self.list_tickets(), [created])
