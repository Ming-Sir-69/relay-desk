import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path

from . import workflow

OWNERS = ("Alex Morgan", "Jamie Rivera")
STATUSES = ("Open", "In progress", "Resolved")
TEXT_LIMITS = {"title": 200, "customer": 120, "message": 10_000}
EDITABLE_FIELDS = (*TEXT_LIMITS, "owner", "status")

SCHEMA = (
    """
    CREATE TABLE tickets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        customer TEXT NOT NULL,
        message TEXT NOT NULL,
        owner TEXT CHECK (owner IN ('Alex Morgan', 'Jamie Rivera')),
        status TEXT NOT NULL DEFAULT 'Open'
            CHECK (status IN ('Open', 'In progress', 'Resolved')),
        version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0)
    )
    """,
    """
    CREATE TABLE activity (
        id INTEGER PRIMARY KEY,
        ticket_id INTEGER NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
        label TEXT NOT NULL,
        at TEXT NOT NULL
    )
    """,
    "CREATE INDEX activity_ticket_id ON activity(ticket_id)",
)

SAMPLE_TICKETS = (
    (
        1034, "Missing item in order confirmation", "Sam Rivera",
        "The confirmation only shows two of the three items in my order. Can you check the third item?",
        None, "Open", "2026-11-25T03:42:00Z",
    ),
    (
        1036, "Update the company billing address", "Evan Shaw",
        "Please update the billing address for the next invoice. The new address is on our account profile.",
        "Jamie Rivera", "Resolved", "2026-11-28T05:55:00Z",
    ),
    (
        1038, "Unable to invite a teammate", "Nora Patel",
        "The teammate invitation went to an old email address. How can I update it and send a fresh invitation?",
        "Alex Morgan", "Open", "2026-11-28T08:10:00Z",
    ),
    (
        1041, "Export fails for larger reports", "Jordan Bell",
        "Exporting last quarter's activity returns an error. Exports for individual weeks complete successfully.",
        None, "Open", "2026-11-29T01:17:00Z",
    ),
    (
        1042, "Duplicate charge on November invoice", "Maya Chen",
        "I see two identical charges on our November invoice. Could you check whether the second payment went through and confirm what I should do next?",
        None, "Open", "2026-11-29T02:28:00Z",
    ),
)


SAMPLE_BILLING_TICKET = next(sample for sample in SAMPLE_TICKETS if sample[0] == 1042)[:4]


def sample_reference(ticket_id, ticket):
    if (ticket_id, ticket["title"], ticket["customer"], ticket["message"]) == SAMPLE_BILLING_TICKET:
        return "INV-DEMO-1042"
    return None


class TicketNotFound(Exception):
    pass


class VersionConflict(Exception):
    pass


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def change_label(field, value):
    if field == "owner":
        return f"Assigned to {value}" if value is not None else "Unassigned ticket"
    if field == "status":
        return f"Status changed to {value}"
    return f"Updated {field}"


def as_ticket(row):
    return {
        "id": f"TK-{row['id']}",
        **{field: row[field] for field in EDITABLE_FIELDS},
        "version": row["version"],
        "activity": [],
    }


class TicketStore:
    def __init__(self, database):
        self.database = Path(database).expanduser().resolve()
        with self.transaction(write=True) as connection:
            schema_version = connection.execute("PRAGMA user_version").fetchone()[0]
            if schema_version not in (0, 1, 2):
                raise RuntimeError(f"Unsupported database schema version {schema_version}")
            if schema_version == 0:
                self.seed_tickets(connection)
            if schema_version < 2:
                self.initialize_workflow(connection, fresh=schema_version == 0)

    def seed_tickets(self, connection):
        for statement in SCHEMA:
            connection.execute(statement)
        for ticket_id, title, customer, message, owner, status, opened_at in SAMPLE_TICKETS:
            connection.execute(
                "INSERT INTO tickets (id, title, customer, message, owner, status) VALUES (?, ?, ?, ?, ?, ?)",
                (ticket_id, title, customer, message, owner, status),
            )
            self.add_activity(connection, ticket_id, f"{customer} opened this ticket", opened_at)
        self.add_activity(connection, 1036, "Jamie Rivera resolved this ticket", "2026-11-28T06:21:00Z")

    @staticmethod
    def initialize_workflow(connection, *, fresh):
        for statement in workflow.SCHEMA:
            connection.execute(statement)
        now = utc_now()
        creation_times = {
            ticket_id: opened_at
            for ticket_id, _, _, _, owner, status, opened_at in SAMPLE_TICKETS
            if fresh and owner is None and status == "Open"
        }
        for row in connection.execute("SELECT * FROM tickets ORDER BY id"):
            ticket_id = row["id"]
            ticket = as_ticket(row)
            event = "ticket_created" if ticket_id in creation_times else "ticket_backfilled"
            workflow.record_run(
                connection, ticket_id, ticket, event, creation_times.get(ticket_id, now),
                sample_reference(ticket_id, ticket),
            )
        connection.execute("PRAGMA user_version = 2")

    @contextmanager
    def transaction(self, *, write=False):
        with closing(sqlite3.connect(self.database, timeout=5, isolation_level=None)) as connection:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")
            with connection:
                connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                yield connection

    @staticmethod
    def add_activity(connection, ticket_id, label, at):
        connection.execute(
            "INSERT INTO activity (ticket_id, label, at) VALUES (?, ?, ?)",
            (ticket_id, label, at),
        )

    @staticmethod
    def load_ticket(connection, ticket_id):
        row = connection.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
        if row is None:
            raise TicketNotFound
        ticket = as_ticket(row)
        history = connection.execute(
            "SELECT label, at FROM activity WHERE ticket_id = ? ORDER BY id DESC", (ticket_id,)
        )
        ticket["activity"] = [dict(event) for event in history]
        return ticket

    @staticmethod
    def require_version(ticket, version):
        if ticket["version"] != version:
            raise VersionConflict

    def list_tickets(self):
        with self.transaction() as connection:
            rows = connection.execute("SELECT * FROM tickets ORDER BY id DESC")
            tickets = {row["id"]: as_ticket(row) for row in rows}
            history = connection.execute("SELECT ticket_id, label, at FROM activity ORDER BY id DESC")
            for event in history:
                tickets[event["ticket_id"]]["activity"].append(
                    {"label": event["label"], "at": event["at"]}
                )
            return list(tickets.values())

    def get_ticket(self, ticket_id):
        with self.transaction() as connection:
            return self.load_ticket(connection, ticket_id)

    def create_ticket(self, fields):
        with self.transaction(write=True) as connection:
            cursor = connection.execute(
                "INSERT INTO tickets (title, customer, message) VALUES (?, ?, ?)",
                tuple(fields[field] for field in TEXT_LIMITS),
            )
            ticket_id = cursor.lastrowid
            now = utc_now()
            self.add_activity(connection, ticket_id, f"{fields['customer']} opened this ticket", now)
            ticket = self.load_ticket(connection, ticket_id)
            workflow.record_run(connection, ticket_id, ticket, "ticket_created", now)
            return ticket

    def update_ticket(self, ticket_id, version, fields):
        with self.transaction(write=True) as connection:
            ticket = self.load_ticket(connection, ticket_id)
            self.require_version(ticket, version)
            changes = {field: value for field, value in fields.items() if ticket[field] != value}
            if not changes:
                return ticket

            events = workflow.events_for_update(ticket, changes)
            previous_review = None if "ticket_updated" in events else workflow.latest_review_basis(connection, ticket_id)
            ticket.update(changes)
            connection.execute(
                """
                UPDATE tickets
                SET title = ?, customer = ?, message = ?, owner = ?, status = ?, version = version + 1
                WHERE id = ?
                """,
                (*[ticket[field] for field in EDITABLE_FIELDS], ticket_id),
            )
            now = utc_now()
            for field, value in changes.items():
                self.add_activity(connection, ticket_id, change_label(field, value), now)
            ticket = self.load_ticket(connection, ticket_id)
            reference = sample_reference(ticket_id, ticket)
            for event in events:
                workflow.record_run(connection, ticket_id, ticket, event, now, reference, previous_review)
            return ticket

    def get_workflow(self, ticket_id):
        with self.transaction() as connection:
            ticket = self.load_ticket(connection, ticket_id)
            return workflow.load_workflow(connection, ticket_id, ticket["version"])

    def review_workflow(self, ticket_id, ticket_version, sequence, decision, note):
        with self.transaction(write=True) as connection:
            ticket = self.load_ticket(connection, ticket_id)
            self.require_version(ticket, ticket_version)
            return workflow.review_workflow(
                connection, ticket_id, ticket_version, sequence, decision, note, utc_now(),
            )

    def simulate_workflow(self, ticket_id, ticket_version, policy):
        with self.transaction() as connection:
            ticket = self.load_ticket(connection, ticket_id)
            self.require_version(ticket, ticket_version)
            return workflow.simulate_workflow(connection, ticket_id, ticket_version, policy)

    def delete_ticket(self, ticket_id, version):
        with self.transaction(write=True) as connection:
            ticket = self.load_ticket(connection, ticket_id)
            self.require_version(ticket, version)
            connection.execute("DELETE FROM tickets WHERE id = ?", (ticket_id,))
