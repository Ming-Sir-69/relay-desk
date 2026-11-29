import argparse
import json
import mimetypes
import re
import sqlite3
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from .store import EDITABLE_FIELDS, OWNERS, STATUSES, TEXT_LIMITS, TicketNotFound, TicketStore, VersionConflict
from .workflow import REVIEW_DECISIONS, SHADOW_POLICIES, WorkflowConflict

HOST = "127.0.0.1"
FRONTEND_DIST = Path(__file__).resolve().parents[1] / "frontend" / "dist"
TICKETS_PATH = "/api/tickets"
MAX_BODY_BYTES = 128 * 1024
MAX_SQLITE_INTEGER = 2**63 - 1
POSITIVE_INTEGER = re.compile(r"[1-9][0-9]{0,18}")
TICKET_ID = re.compile(r"TK-([1-9][0-9]{0,18})")


class RequestError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def validate_version(version):
    if type(version) is not int or not 1 <= version <= MAX_SQLITE_INTEGER:
        raise RequestError(400, "Version must be a positive integer")
    return version


def deletion_version(query):
    values = parse_qs(query, keep_blank_values=True)
    versions = values.get("version", [])
    if len(versions) != 1 or not POSITIVE_INTEGER.fullmatch(versions[0]):
        raise RequestError(400, "Provide one positive integer version")
    return validate_version(int(versions[0]))


def validate_text(field, value):
    limit = TEXT_LIMITS[field]
    if isinstance(value, str):
        value = value.strip()
        if 1 <= len(value) <= limit:
            try:
                value.encode("utf-8")
                return value
            except UnicodeEncodeError:
                pass
    raise RequestError(400, f"{field.capitalize()} must contain 1 to {limit} characters of text")


def create_fields(payload):
    if set(payload) != set(TEXT_LIMITS):
        raise RequestError(400, "Provide title, customer, and message")
    return {field: validate_text(field, payload[field]) for field in TEXT_LIMITS}


def update_fields(payload):
    version = validate_version(payload.pop("version", None))
    if not payload or set(payload).difference(EDITABLE_FIELDS):
        raise RequestError(400, "Provide at least one editable ticket field")
    if "owner" in payload and payload["owner"] is not None and payload["owner"] not in OWNERS:
        raise RequestError(400, "Owner must be Alex Morgan, Jamie Rivera, or null")
    if "status" in payload and payload["status"] not in STATUSES:
        raise RequestError(400, "Status must be Open, In progress, or Resolved")
    fields = {
        field: validate_text(field, payload[field]) if field in TEXT_LIMITS else payload[field]
        for field in EDITABLE_FIELDS
        if field in payload
    }
    return version, fields


def review_fields(payload):
    if set(payload).difference(("ticketVersion", "sequence", "decision", "note")):
        raise RequestError(400, "Provide ticketVersion, sequence, decision, and an optional note")
    version = validate_version(payload.get("ticketVersion"))
    sequence = payload.get("sequence")
    if type(sequence) is not int or not 1 <= sequence <= MAX_SQLITE_INTEGER:
        raise RequestError(400, "Workflow sequence must be a positive integer")
    decision = payload.get("decision")
    if decision not in REVIEW_DECISIONS:
        raise RequestError(400, "Decision must be approved or rejected")
    note = payload.get("note", "")
    if isinstance(note, str):
        note = note.strip()
        if len(note) <= 500:
            try:
                note.encode("utf-8")
                return version, sequence, decision, note
            except UnicodeEncodeError:
                pass
    raise RequestError(400, "Note must be text of at most 500 characters")


def simulation_fields(payload):
    if set(payload) != {"ticketVersion", "policy"}:
        raise RequestError(400, "Provide ticketVersion and a shadow policy")
    version = validate_version(payload["ticketVersion"])
    policy = payload["policy"]
    if policy not in SHADOW_POLICIES:
        raise RequestError(400, "Unsupported shadow policy")
    return version, policy


class RelayDeskHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.dispatch()

    do_HEAD = do_POST = do_PATCH = do_DELETE = do_GET

    def dispatch(self):
        try:
            try:
                url = urlsplit(self.path)
                path = unquote(url.path, errors="strict")
            except ValueError:
                raise RequestError(400, "Invalid request path") from None
            if path == "/api" or path.startswith("/api/"):
                self.handle_api(path, url.query)
            elif self.command in ("GET", "HEAD"):
                self.serve_static(path)
            else:
                raise RequestError(404, "Route not found")
        except RequestError as error:
            self.send_error(error.status, str(error))
        except TicketNotFound:
            self.send_error(404, "Ticket not found")
        except VersionConflict:
            self.send_error(409, "Ticket has changed. Reload it and try again.")
        except WorkflowConflict as error:
            self.send_error(409, str(error))
        except sqlite3.Error as error:
            self.log_error("Database operation failed: %s", error)
            self.send_error(500, "Database operation failed")

    def handle_api(self, path, query):
        store = self.server.store
        method = self.command
        if path == TICKETS_PATH:
            if method == "GET":
                self.send_json(200, {"tickets": store.list_tickets()})
            elif method == "POST":
                ticket = store.create_ticket(create_fields(self.read_json()))
                self.send_json(201, {"ticket": ticket})
            else:
                self.method_not_allowed("GET, POST")
            return

        if not path.startswith(TICKETS_PATH + "/"):
            raise RequestError(404, "Route not found")
        segment, separator, subpath = path.removeprefix(TICKETS_PATH + "/").partition("/")
        match = TICKET_ID.fullmatch(segment)
        if match is None or int(match[1]) > MAX_SQLITE_INTEGER:
            raise TicketNotFound
        ticket_id = int(match[1])
        if separator:
            self.handle_workflow(ticket_id, subpath)
            return
        if method == "GET":
            self.send_json(200, {"ticket": store.get_ticket(ticket_id)})
        elif method == "PATCH":
            version, fields = update_fields(self.read_json())
            ticket = store.update_ticket(ticket_id, version, fields)
            self.send_json(200, {"ticket": ticket})
        elif method == "DELETE":
            store.delete_ticket(ticket_id, deletion_version(query))
            self.send_response(204)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
        else:
            self.method_not_allowed("GET, PATCH, DELETE")

    def handle_workflow(self, ticket_id, subpath):
        store = self.server.store
        if subpath == "workflow":
            if self.command != "GET":
                self.method_not_allowed("GET")
                return
            self.send_json(200, {"workflow": store.get_workflow(ticket_id)})
        elif subpath == "workflow/review":
            if self.command != "POST":
                self.method_not_allowed("POST")
                return
            review = store.review_workflow(ticket_id, *review_fields(self.read_json()))
            self.send_json(200, {"workflow": review})
        elif subpath == "workflow/simulate":
            if self.command != "POST":
                self.method_not_allowed("POST")
                return
            simulation = store.simulate_workflow(ticket_id, *simulation_fields(self.read_json()))
            self.send_json(200, {"simulation": simulation})
        else:
            raise TicketNotFound

    def read_json(self):
        if self.headers.get_content_type() != "application/json":
            raise RequestError(415, "Content-Type must be application/json")
        lengths = self.headers.get_all("Content-Length", [])
        if len(lengths) != 1 or not re.fullmatch(r"[0-9]+", lengths[0]):
            raise RequestError(400, "Provide a valid Content-Length")
        length = lengths[0].lstrip("0") or "0"
        if len(length) > len(str(MAX_BODY_BYTES)) or int(length) > MAX_BODY_BYTES:
            raise RequestError(413, "Request body exceeds 128 KiB")
        byte_count = int(length)
        content = self.rfile.read(byte_count)
        if len(content) != byte_count:
            raise RequestError(400, "Request body is shorter than Content-Length")
        try:
            body = json.loads(content.decode("utf-8"))
        except (ValueError, RecursionError):
            raise RequestError(400, "Request body must be valid JSON") from None
        if not isinstance(body, dict):
            raise RequestError(400, "Request body must be a JSON object")
        return body

    def serve_static(self, path):
        parts = path.split("/")
        if ".." in parts or "\\" in path or any(ord(char) < 32 for char in path):
            raise RequestError(404, "File not found")
        root = self.server.static_dir
        relative = path.lstrip("/") or "index.html"
        try:
            asset = (root / relative).resolve()
            if not asset.is_relative_to(root) or not asset.is_file():
                raise RequestError(404, "File not found")
            content = asset.read_bytes()
        except (OSError, RuntimeError):
            raise RequestError(404, "File not found") from None
        content_type = mimetypes.guess_type(asset.name)[0] or "application/octet-stream"
        self.send_content(200, content, content_type)

    def method_not_allowed(self, allowed):
        self.send_json(405, {"error": "Method not allowed"}, headers={"Allow": allowed})

    def send_error(self, code, message=None, explain=None):
        if message is None:
            message = self.responses.get(code, (HTTPStatus.INTERNAL_SERVER_ERROR.phrase,))[0]
        self.send_json(code, {"error": message})

    def send_json(self, code, payload, *, headers=None):
        headers = {"Cache-Control": "no-store", **(headers or {})}
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_content(code, body, "application/json; charset=utf-8", headers=headers)

    def send_content(self, code, content, content_type, *, headers=None):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("X-Content-Type-Options", "nosniff")
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(content)


class RelayDeskServer(ThreadingHTTPServer):
    def __init__(self, database, port, static_dir):
        self.store = TicketStore(database)
        self.static_dir = Path(static_dir).resolve()
        super().__init__((HOST, port), RelayDeskHandler)


def create_server(database, *, port=8000, static_dir=FRONTEND_DIST):
    return RelayDeskServer(database, port, static_dir)


def main():
    parser = argparse.ArgumentParser(description="Serve Relay Desk and its ticket API on loopback")
    parser.add_argument("--port", type=int, default=8000, help="Listen port (0 chooses an available port)")
    parser.add_argument("--db", type=Path, default=Path("relay-desk.sqlite3"), help="SQLite database file")
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("--port must be in the range 0–65535")
    with create_server(args.db, port=args.port) as server:
        print(f"Relay Desk listening on http://{HOST}:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
