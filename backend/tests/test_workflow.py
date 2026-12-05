import json
import sqlite3
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from backend.server import RelayDeskHandler, create_server
from backend.store import SCHEMA, TicketStore

SAMPLE = "/api/tickets/TK-1042"
SHADOW = {"ticketVersion": 1, "policy": "strict_billing_review"}
BILLING_TITLE = "Duplicate charge on my November invoice"
BILLING_MESSAGE = "I see two identical charges on the same invoice. Was the payment captured twice?"


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.database = Path(temp.name) / "relay.sqlite3"
        patched_logs = patch.object(RelayDeskHandler, "log_message", lambda handler, *args: None)
        patched_logs.start()
        self.addCleanup(patched_logs.stop)
        self.server = create_server(self.database, port=0)
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01})
        self.thread.start()
        self.addCleanup(self.shutdown)

    def shutdown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def request(self, method, path, expected, payload=None):
        body = json.dumps(payload) if payload is not None else None
        headers = {"Content-Type": "application/json"} if body is not None else {}
        with closing(HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)) as client:
            client.request(method, path, body, headers)
            response = client.getresponse()
            raw = response.read()
        result = json.loads(raw) if raw else None
        if expected is not None:
            self.assertEqual(response.status, expected, result)
            return result
        return response.status, result

    def workflow(self, path=SAMPLE):
        return self.request("GET", path + "/workflow", 200)["workflow"]

    def create(self, title=BILLING_TITLE, message=BILLING_MESSAGE):
        payload = {"title": title, "customer": "Dana Example", "message": message}
        ticket = self.request("POST", "/api/tickets", 201, payload)["ticket"]
        return "/api/tickets/" + ticket["id"], ticket

    def review(self, workflow, decision="approved", note="Checked the evidence.", path=SAMPLE, expected=200):
        body = {
            "ticketVersion": workflow["ticketVersion"],
            "sequence": workflow["latest"]["sequence"],
            "decision": decision,
            "note": note,
        }
        result = self.request("POST", path + "/workflow/review", expected, body)
        return result["workflow"] if expected == 200 else result

    def test_seeded_and_new_triage_with_traceable_payment_evidence(self):
        sample = self.workflow()
        latest = sample["latest"]
        self.assertEqual(latest["event"], "ticket_created")
        self.assertEqual(latest["stage"], "triage")
        self.assertEqual(latest["classification"]["intent"], "billing")
        self.assertEqual(latest["classification"]["engine"], "local-ngram-v1")
        self.assertEqual(latest["recommendation"]["outcome"], "suggested_action")
        self.assertEqual(latest["recommendation"]["owner"], "Jamie Rivera")
        self.assertEqual({item["id"] for item in latest["evidence"]}, {"POL-BILL-01", "BILL-1042"})
        self.assertIn("one completed payment", latest["draft"])
        self.assertEqual(
            [step["key"] for step in latest["stages"]], ["classification", "retrieval", "decision", "draft", "review"],
        )
        sample_ticket = self.request("GET", SAMPLE, 200)["ticket"]
        self.assertIsNone(sample_ticket["owner"])
        self.assertEqual(latest["at"], sample_ticket["activity"][0]["at"])
        resolved = self.workflow("/api/tickets/TK-1036")["latest"]
        self.assertEqual((resolved["event"], resolved["stage"]), ("ticket_backfilled", "closure"))

        path, ticket = self.create(message=BILLING_MESSAGE + " Invoice INV-1042.")
        run = self.workflow(path)["latest"]
        self.assertEqual((run["sequence"], run["ticketVersion"], run["event"]), (1, 1, "ticket_created"))
        self.assertEqual(run["recommendation"]["outcome"], "suggested_action")
        self.assertEqual(run["at"], ticket["activity"][0]["at"])
        self.assertEqual(run["draft"], latest["draft"])
        self.assertIsNone(ticket["owner"])
        self.assertEqual(ticket["status"], "Open")

        legacy_path, _ = self.create(message=BILLING_MESSAGE + " Invoice INV-DEMO-1042.")
        legacy_run = self.workflow(legacy_path)["latest"]
        self.assertEqual(legacy_run["recommendation"]["outcome"], "suggested_action")
        self.assertEqual(legacy_run["draft"], latest["draft"])

    def test_evidence_and_risk_gates_treat_reports_as_claims(self):
        cases = [
            (BILLING_MESSAGE, "medium", "Verify the invoice and payment record", {"policy"}),
            (BILLING_MESSAGE + " INV-1042 and INV-1043", "medium",
             "Verify the invoice and payment record", {"policy"}),
            (BILLING_MESSAGE + " INV-1043", "high",
             "Verify the two captured payments", {"policy", "billing_fact"}),
            (BILLING_MESSAGE + " The charge is unauthorized.", "high", "Escalate the risk report", {"policy"}),
        ]
        for message, risk, action, kinds in cases:
            with self.subTest(action=action, risk=risk):
                path, _ = self.create(message=message)
                run = self.workflow(path)["latest"]
                self.assertEqual(run["recommendation"]["outcome"], "human_review")
                self.assertEqual(run["recommendation"]["action"], action)
                self.assertEqual(run["recommendation"]["risk"], risk)
                self.assertEqual({evidence["kind"] for evidence in run["evidence"]}, kinds)
                self.assertNotIn("have refunded", run["draft"])
        path, _ = self.create("Help", "Something happened. Can someone get back to me?")
        self.assertEqual(self.workflow(path)["latest"]["recommendation"]["outcome"], "human_review")

    def test_reported_payment_risk_takes_priority_over_sufficient_billing_evidence(self):
        reports = (
            "I dispute this charge.",
            "This is a disputed payment.",
            "I'm disputing this transaction.",
            "My card was stolen.",
            "I did not authorize this payment.",
            "This payment was not authorized.",
            "This charge wasn't authorized.",
            "This payment wasn’t authorised.",
            "Someone used my card without my permission.",
            "My account has been compromised.",
            "How do I track the payment dispute I filed?",
            "I am not disputing this payment, but I am disputing the fee.",
        )
        for report in reports:
            with self.subTest(report=report):
                path, _ = self.create(message=f"{BILLING_MESSAGE} INV-1042. {report}")
                run = self.workflow(path)["latest"]
                decision = run["recommendation"]
                self.assertEqual(
                    (decision["outcome"], decision["risk"], decision["queue"]),
                    ("human_review", "high", "Risk review"),
                )
                self.assertTrue({"BILL-1042", "POL-RISK-01"} <= set(decision["evidenceIds"]))
                self.assertIn("team will review this report", run["draft"])
                self.assertNotIn("pending authorization", run["draft"])

    def test_a_denial_or_general_dispute_question_can_use_standard_payment_evidence(self):
        inquiries = (
            "I am not disputing this charge.",
            "This isn't a payment dispute.",
            "There is no payment dispute.",
            "There is no chargeback or fraud claim.",
            "How does a payment dispute work?",
            "Can I dispute a payment if it posts?",
            "Question about payment disputes. What does dispute mean?",
            "This charge was authorized.",
            "My card was used with my permission.",
            "My account has not been compromised.",
            "How can I better protect my account?",
        )
        for inquiry in inquiries:
            with self.subTest(inquiry=inquiry):
                path, _ = self.create(message=f"{BILLING_MESSAGE} INV-1042. {inquiry}")
                run = self.workflow(path)["latest"]
                decision = run["recommendation"]
                self.assertEqual(
                    (decision["outcome"], decision["risk"], decision["queue"]),
                    ("suggested_action", "low", "Billing operations"),
                )
                self.assertEqual(set(decision["evidenceIds"]), {"POL-BILL-01", "BILL-1042"})
                self.assertIn("pending authorization", run["draft"])

    def test_specific_account_security_question_prompts_verification(self):
        path, _ = self.create(message=f"{BILLING_MESSAGE} INV-1042. Was my account compromised?")
        run = self.workflow(path)["latest"]
        self.assertEqual(run["recommendation"]["outcome"], "human_review")
        self.assertIn("POL-RISK-01", run["recommendation"]["evidenceIds"])
        self.assertIn("potential", run["recommendation"]["reason"])
        self.assertNotIn("was compromised", run["draft"])

    def test_shadow_comparison_is_read_only_and_versioned(self):
        before = self.workflow()
        ticket = self.request("GET", SAMPLE, 200)
        backup = self.database.read_bytes()
        comparison = self.request("POST", SAMPLE + "/workflow/simulate", 200, SHADOW)["simulation"]
        self.assertEqual(comparison["baseline"]["recommendation"], before["latest"]["recommendation"])
        self.assertEqual(comparison["baseline"]["recommendation"]["outcome"], "suggested_action")
        self.assertEqual(comparison["candidate"]["recommendation"]["outcome"], "human_review")
        self.assertIn("outcome", comparison["changes"])
        self.assertIn("draft", comparison["changes"])
        self.assertEqual(self.workflow(), before)
        self.assertEqual(self.request("GET", SAMPLE, 200), ticket)
        self.assertEqual(self.database.read_bytes(), backup)
        self.request("POST", SAMPLE + "/workflow/simulate", 409, {**SHADOW, "ticketVersion": 2})
        self.request("POST", SAMPLE + "/workflow/simulate", 400, {**SHADOW, "policy": "unknown"})
        self.request("POST", SAMPLE + "/workflow", 405, {})

    def test_review_task_lifecycle_and_same_value_patch(self):
        before = self.workflow()
        approved = self.review(before)
        approval_task, = approved["tasks"]
        self.assertEqual(approved["latest"]["review"]["status"], "approved")
        self.assertEqual((approval_task["kind"], approval_task["queue"], approval_task["status"]),
                         ("handoff", "Billing operations", "open"))
        self.assertEqual(approval_task["sequence"], before["latest"]["sequence"])
        self.assertEqual(self.review(before), approved)
        self.review(before, "rejected", expected=409)
        approval_ticket = self.request("GET", SAMPLE, 200)["ticket"]
        self.assertEqual((approval_ticket["version"], approval_ticket["owner"]), (1, None))
        self.assertEqual(len(approval_ticket["activity"]), 1)

        change = {"version": 1, "owner": "Alex Morgan", "status": "In progress"}
        self.request("PATCH", SAMPLE, 200, change)
        investigating = self.workflow()
        self.assertEqual(
            [(run["event"], run["ticketVersion"]) for run in investigating["history"]],
            [("processing_started", 2), ("owner_changed", 2), ("ticket_created", 1)],
        )
        self.assertEqual(investigating["latest"]["stage"], "investigation")
        self.assertEqual(investigating["history"][-1]["review"]["status"], "approved")
        self.request("PATCH", SAMPLE, 200, {**change, "version": 2})
        self.assertEqual(self.workflow(), investigating)
        self.review(before, expected=409)
        self.request("POST", SAMPLE + "/workflow/review", 409, {
            "ticketVersion": 2, "sequence": investigating["history"][1]["sequence"], "decision": "approved",
        })

        rejected = self.review(investigating, "rejected", "Need evidence from settlement records.")
        self.assertEqual(rejected["tasks"][0]["kind"], "evidence_review")
        self.assertEqual(rejected["tasks"][0]["payload"]["note"], "Need evidence from settlement records.")
        self.assertEqual(rejected["tasks"][1]["status"], "archived")
        self.assertEqual(rejected["tasks"][1]["statusReason"], "Superseded by a newer operator review.")
        self.request("PATCH", SAMPLE, 200, {"version": 2, "status": "Resolved"})
        closed = self.workflow()
        self.assertEqual(closed["latest"]["stage"], "closure")
        self.assertEqual(closed["latest"]["recommendation"]["outcome"], "human_review")
        self.assertEqual({task["status"] for task in closed["tasks"]}, {"archived"})

        self.request("PATCH", SAMPLE, 200, {"version": 3, "status": "Open"})
        reopened = self.workflow()
        self.assertEqual(reopened["latest"]["event"], "ticket_reopened")
        self.assertEqual(reopened["latest"]["stage"], "reopened")
        self.assertEqual([(task["kind"], task["status"]) for task in reopened["tasks"]],
                         [("recheck", "open"), ("evidence_review", "archived"), ("handoff", "archived")])
        reviewed_reopen = self.review(reopened)
        self.assertEqual([(task["kind"], task["status"]) for task in reviewed_reopen["tasks"][:2]],
                         [("handoff", "open"), ("recheck", "archived")])
        self.assertEqual(TicketStore(self.database).get_workflow(1042), reviewed_reopen)

    def test_review_conflicts_and_retries_are_atomic_under_concurrency(self):
        path = SAMPLE + "/workflow/review"
        body = {"ticketVersion": 1, "sequence": 1, "decision": "approved"}
        gate = threading.Barrier(2)

        def submit(payload):
            gate.wait(timeout=5)
            return self.request("POST", path, None, payload)

        with ThreadPoolExecutor(max_workers=2) as executor:
            statuses = [response[0] for response in executor.map(submit, (body, {**body, "decision": "rejected"}))]
        self.assertEqual(sorted(statuses), [200, 409])
        workflow = self.workflow()
        task, = workflow["tasks"]
        review = workflow["latest"]["review"]
        self.assertEqual(task["kind"], "handoff" if review["status"] == "approved" else "evidence_review")
        self.assertEqual(self.review(workflow, review["status"], ""), workflow)
        self.review(workflow, review["status"], "Different note", expected=409)

    def test_migration_preserves_existing_ticket_and_does_not_duplicate_history(self):
        lower_version = self.database.with_name("legacy.sqlite3")
        with closing(sqlite3.connect(lower_version)) as connection, connection:
            for statement in SCHEMA:
                connection.execute(statement)
            connection.execute(
                "INSERT INTO tickets VALUES (1050, ?, 'Dana Example', ?, 'Alex Morgan', 'In progress', 7)",
                (BILLING_TITLE, BILLING_MESSAGE),
            )
            connection.execute("INSERT INTO activity VALUES (1, 1050, 'Existing activity', '2026-01-01T12:00:00Z')")
            connection.execute("PRAGMA user_version = 1")
        store = TicketStore(lower_version)
        ticket = store.get_ticket(1050)
        self.assertEqual((ticket["status"], ticket["owner"], ticket["version"]), ("In progress", "Alex Morgan", 7))
        self.assertEqual(ticket["activity"], [{"label": "Existing activity", "at": "2026-01-01T12:00:00Z"}])
        self.assertEqual(len(store.list_tickets()), 1)
        workflow = store.get_workflow(1050)
        self.assertEqual((workflow["latest"]["event"], workflow["latest"]["stage"]),
                         ("ticket_backfilled", "investigation"))
        self.assertEqual(workflow["ticketVersion"], 7)
        self.assertEqual(TicketStore(lower_version).get_workflow(1050), workflow)

    def test_failure_rolls_back_review_and_the_entire_patch(self):
        workflow = self.workflow()
        ticket = self.request("GET", SAMPLE, 200)
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.executescript(
                """
                CREATE TRIGGER abort_task BEFORE INSERT ON workflow_tasks
                    BEGIN SELECT RAISE(ABORT, 'test task failure'); END;
                CREATE TRIGGER abort_processing BEFORE INSERT ON workflow_runs
                    WHEN NEW.event = 'processing_started'
                    BEGIN SELECT RAISE(ABORT, 'test workflow failure'); END;
                """
            )
        self.review(workflow, expected=500)
        self.request("PATCH", SAMPLE, 500, {"version": 1, "owner": "Alex Morgan", "status": "In progress"})
        self.assertEqual(self.workflow(), workflow)
        self.assertEqual(self.request("GET", SAMPLE, 200), ticket)

    def test_edited_details_archive_old_task_and_deleted_ticket_cascades(self):
        sample = self.review(self.workflow())
        self.request("PATCH", SAMPLE, 200, {"version": 1, "message": BILLING_MESSAGE})
        edited = self.workflow()
        self.assertEqual(edited["latest"]["event"], "ticket_updated")
        self.assertEqual(edited["latest"]["recommendation"]["outcome"], "human_review")
        self.assertEqual(edited["tasks"][0]["id"], sample["tasks"][0]["id"])
        self.assertEqual(edited["tasks"][0]["statusReason"], "Ticket details changed.")
        self.assertEqual(edited["tasks"][0]["status"], "archived")
        self.request("DELETE", SAMPLE + "?version=2", 204)
        self.request("GET", SAMPLE + "/workflow", 404)
        with closing(sqlite3.connect(self.database)) as connection:
            for table in ("workflow_runs", "workflow_reviews", "workflow_tasks"):
                count = connection.execute(f"SELECT count(*) FROM {table} WHERE ticket_id = 1042").fetchone()
                self.assertEqual(count[0], 0)
