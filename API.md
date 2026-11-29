# Relay Desk API

The server binds to loopback and serves the API and built frontend from the same origin. Requests with a body use `Content-Type: application/json`. Responses are JSON except for a successful deletion, which has an empty body.

| Method and path | Request | Success |
| --- | --- | --- |
| `GET /api/tickets` | — | `200 {"tickets":[ticket]}` |
| `GET /api/tickets/:id` | — | `200 {"ticket":ticket}` |
| `POST /api/tickets` | `{"title":"…","customer":"…","message":"…"}` | `201 {"ticket":ticket}` |
| `PATCH /api/tickets/:id` | `{"version":1,"owner":"Alex Morgan","status":"In progress"}` | `200 {"ticket":ticket}` |
| `DELETE /api/tickets/:id?version=2` | — | `204` |

A ticket has the same shape in the list and detail endpoints.

```json
{
  "id": "TK-1042",
  "title": "Duplicate charge on November invoice",
  "customer": "Maya Chen",
  "message": "I see two identical charges on our November invoice. Could you check whether the second payment went through and confirm what I should do next?",
  "owner": null,
  "status": "Open",
  "version": 1,
  "activity": [
    {"label": "Maya Chen opened this ticket", "at": "2026-11-29T02:28:00Z"}
  ]
}
```

- The list orders tickets by newest creation ID first, and each activity array orders events newest first. Activity timestamps use ISO 8601 UTC. The frontend handles filtering and search.
- Text fields are trimmed and must be nonempty. Title supports up to 200 characters, customer up to 120, and message up to 10,000. Creation starts at version 1 with no owner and status `Open`.
- PATCH requires the last observed positive integer version and at least one editable field. Editable fields are `title`, `customer`, `message`, `owner`, and `status`. Owner is `"Alex Morgan"`, `"Jamie Rivera"`, or `null` (Unassigned). Status is `"Open"`, `"In progress"`, or `"Resolved"`. A saved change increments the version once and adds activity entries for the changed fields in the same transaction. A PATCH with current values returns the current ticket.
- DELETE takes the last observed positive integer version in the query string. A stale version on PATCH or DELETE returns `409`. Reload the ticket to obtain the current version before retrying.
- Errors return `{"error":"…"}`. Common responses include `400` for invalid input, `404` for a missing ticket or route, `409` for a stale version, `413` for a request body over 128 KiB, and `415` for a non-JSON request content type.

From the project root, start the service with `python3 -m backend.server --port 8000 --db ./relay-desk.sqlite3`. Use `--port 0` to choose an available port and read the bound address from the startup line. The database is initialized on first start with fictional sample tickets, including `TK-1042` in the Open, Unassigned state.

See [decision workflow API](WORKFLOW-API.md) for automatic triage, evidence, operator reviews and read-only policy comparisons.
