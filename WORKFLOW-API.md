# Relay Desk decision workflow API

The existing ticket object, statuses, owner choices, activity log, and version semantics are documented in [API.md](API.md). These endpoints use the same loopback service, same-origin JSON, and `{"error":"…"}` error format.

| Method and path | JSON body | 200 response |
| --- | --- | --- |
| `GET /api/tickets/:id/workflow` | — | `{"workflow": workflow}` |
| `POST /api/tickets/:id/workflow/review` | `{"ticketVersion":1,"sequence":1,"decision":"approved","note":"Verified the payment record."}` | `{"workflow": workflow}` |
| `POST /api/tickets/:id/workflow/simulate` | `{"ticketVersion":1,"policy":"strict_billing_review"}` | `{"simulation": simulation}` |

`workflow` contains `ticketId`, `ticketVersion`, `latest`, `history`, and `tasks`. `latest` is the newest decision run. `history` is an array of decision runs in reverse sequence order, including `latest`. A fresh database records the original creation of new, unassigned samples such as TK-1042. Other existing tickets receive a backfill run corresponding to their current status.

### Decision run

```json
{
  "sequence": 1,
  "ticketVersion": 1,
  "at": "2026-11-29T02:28:00Z",
  "event": "ticket_created",
  "stage": "triage",
  "detail": "Ticket created",
  "policy": "standard",
  "classification": {
    "intent": "billing",
    "confidence": 0.793,
    "engine": "local-ngram-v1",
    "signals": [
      "invoice",
      "payment",
      "charge"
    ]
  },
  "evidence": [
    {
      "id": "POL-BILL-01",
      "kind": "policy",
      "title": "Duplicate payment checks",
      "excerpt": "Compare captured payments with pending authorizations. Explain a pending authorization if only one payment was captured. Send multiple captures or a missing ledger to Billing Operations for verification before discussing a refund.",
      "source": "Relay Desk policy handbook v1 / POL-BILL-01"
    },
    {
      "id": "BILL-1042",
      "kind": "billing_fact",
      "title": "Payment ledger · INV-DEMO-1042",
      "source": "Synthetic billing ledger / INV-DEMO-1042",
      "excerpt": "PAY-DEMO-1042-A captured (USD 49.00), PAY-DEMO-1042-B pending (USD 49.00)."
    }
  ],
  "recommendation": {
    "queue": "Billing operations",
    "owner": "Jamie Rivera",
    "evidenceIds": [
      "POL-BILL-01",
      "BILL-1042"
    ],
    "outcome": "suggested_action",
    "risk": "low",
    "action": "Explain the pending authorization",
    "reason": "The synthetic ledger records one captured payment and one pending authorization for the same invoice."
  },
  "draft": "Hi,\n\nThe payment record for INV-DEMO-1042 shows one completed payment and a second entry marked as pending. The second entry is a pending authorization. If it later appears as a completed charge, please contact us so we can check it again.\n\nThanks,\nSupport",
  "review": {
    "status": "pending",
    "at": null,
    "note": "",
    "actor": null
  },
  "stages": [
    {
      "key": "classification",
      "label": "Classify request",
      "summary": "The classifier selected billing."
    },
    {
      "key": "retrieval",
      "label": "Retrieve evidence",
      "summary": "Retrieved 2 local sources."
    },
    {
      "key": "decision",
      "label": "Apply policy",
      "summary": "The synthetic ledger records one captured payment and one pending authorization for the same invoice."
    },
    {
      "key": "draft",
      "label": "Prepare reply",
      "summary": "Prepared an English draft for the operator."
    },
    {
      "key": "review",
      "label": "Human review",
      "summary": "Awaiting operator review."
    }
  ]
}
```

- `event` is `ticket_backfilled`, `ticket_created`, `ticket_updated`, `owner_changed`, `processing_started`, `ticket_resolved`, `ticket_reopened`, or `ticket_returned`. A PATCH can create multiple runs with the same ticket version. An unchanged PATCH creates no run.
- `stage` is `triage`, `assignment`, `investigation`, `closure`, or `reopened`. The stage describes the event that triggered the run.
- Classification intent is `billing`, `technical`, `account`, or `other`. Confidence is an uncalibrated evidence score on a 0–1 scale. The classifier engine identifies its implementation.
- Evidence kinds are `policy` and `billing_fact`. Sources refer to versioned, local synthetic data. The draft is an English template produced from workflow facts.
- Recommendation outcome is `suggested_action` or `human_review`. Risk is `low`, `medium`, or `high`. Queue is a recommendation for internal handling. Recommended owner is an existing ticket owner or null.
- The risk gate uses a finite set of English patterns for reports of payment disputes, unauthorized payments, lost or misused cards, fraud, and compromised accounts. It can miss other wording. A matching report or a question about a particular account can trigger specialist review to verify what happened.
- A review decision must be `approved` or `rejected`. The optional note is trimmed and limited to 500 characters. A saved review sets `at` and the local demo reviewer `actor`, and is attached to the decision run. Review applies only to the latest sequence at the given ticket version. An exact retry for the current run returns the existing review. A conflicting second review or a stale target returns `409`. The operator can continue to use the original ticket lifecycle.
- Acceptance is a record of the operator's decision. Draft delivery, account changes and payment actions are outside this demo.

### Internal tasks

`workflow.tasks` is an array in reverse creation order. Tasks are local queue records with the following shape.

```json
{
  "id": "TASK-1",
  "sequence": 1,
  "kind": "handoff",
  "queue": "Billing operations",
  "status": "open",
  "createdAt": "2026-11-29T02:29:00.000Z",
  "updatedAt": "2026-11-29T02:29:00.000Z",
  "statusReason": "Operator approved the recommendation.",
  "payload": {
    "action": "Explain the pending authorization",
    "reason": "The synthetic ledger records one captured payment and one pending authorization for the same invoice.",
    "evidenceIds": ["POL-BILL-01", "BILL-1042"],
    "note": "Verified the payment record."
  }
}
```

- Approval creates a `handoff` task in the recommended queue. Rejection creates an `evidence_review` task with the operator's note and evidence for follow-up.
- Reopening or returning a ticket to the open queue archives previous open tasks and creates a `recheck` task. A newer operator review archives the preceding open task and creates its approved or rejected follow-up.
- Resolution archives the ticket's open tasks. Changes to the title, customer, or message archive open tasks built on the old details. A review can create a new follow-up at the current stage.
- Task status is `open` or `archived`. Task creation, review, and lifecycle changes commit with their triggering operation. Exact review retries return the existing task. Task history stays attached to the ticket until the ticket is deleted.

### Read-only policy comparison

`simulation` contains `ticketId`, `ticketVersion`, `sequence`, `baselinePolicy`, `policy`, `baseline`, `candidate`, `changes`, and `summary`. A stale ticket version returns `409`.

- `baselinePolicy` is `standard`. The available shadow policy `strict_billing_review` requires manual verification for all billing requests, including rows that have sufficient evidence under the standard policy.
- `baseline` and `candidate` each contain `recommendation` and `draft`. `changes` lists changed keys from `outcome`, `action`, `queue`, `owner`, `reason`, `risk`, and `draft`. `summary` is an English description of the comparison.
- The shadow policy reuses the recorded run's classifier result and evidence. The response has no write side effect. Operating on `TK-1042` from a fresh database demonstrates a change from `suggested_action` to `human_review`. A new fictional billing ticket can use the reference `INV-DEMO-1042` in its title or message to retrieve the same synthetic payment record.

A missing ticket returns `404`. Invalid review input or an unsupported policy returns `400`.
