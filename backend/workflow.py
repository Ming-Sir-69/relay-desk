"""Local, event-triggered support recommendations and operator review."""

import json
import re
from pathlib import Path

from . import semantic

STANDARD_POLICY = "standard"
SHADOW_POLICY = "strict_billing_review"
REVIEW_DECISIONS = ("approved", "rejected")
SHADOW_POLICIES = (SHADOW_POLICY,)

DATA = json.loads(Path(__file__).with_name("workflow_data.json").read_text(encoding="utf-8"))
POLICY_FOR_INTENT = {
    "billing": "POL-BILL-01",
    "technical": "POL-TECH-01",
    "account": "POL-ACCOUNT-01",
    "other": "POL-INTAKE-01",
}
ROUTES = {
    "billing": ("Billing operations", "Jamie Rivera"),
    "technical": ("Technical support", "Alex Morgan"),
    "account": ("Account support", "Alex Morgan"),
    "other": ("Support desk", None),
}
EVENTS = {
    "ticket_created": ("triage", "Ticket created"),
    "ticket_updated": ("triage", "Ticket details updated"),
    "owner_changed": ("assignment", "Assignment changed"),
    "processing_started": ("investigation", "Investigation started"),
    "ticket_resolved": ("closure", "Ticket marked resolved"),
    "ticket_reopened": ("reopened", "Resolved ticket reopened"),
    "ticket_returned": ("reopened", "Ticket returned to the open queue"),
}
# References written before 1.2.2 carry a DEMO- infix, as in INV-DEMO-1042.
INVOICE_REFERENCE = re.compile(r"(?<![\w-])INV-(?:DEMO-)?([0-9]+)(?![\w-])", re.IGNORECASE)
RISK_CLAIM = re.compile(
    r"\b(?:unauthori[sz]ed|fraud(?:ulent)?|chargeback|stolen (?:card|identity)|"
    r"(?:card|identity) (?:was |is |has been )?stolen|"
    r"(?:account|credentials|password) (?:is |are |was |were |(?:has|have) been )?(?:hacked|compromised)|"
    r"(?:i|we) (?:(?:did|do) not|(?:did|do)n['’]t|never) authori[sz]e|"
    r"(?:charge|payment|transaction) (?:(?:(?:was|is) )?not|(?:was|is)n['’]t) authori[sz]ed|"
    r"(?:someone|somebody) (?:else )?(?:has )?used (?:my|our) card without (?:my|our) permission)\b",
    re.IGNORECASE,
)
PAYMENT_CONTEXT = re.compile(
    r"\b(?:payment|billing|invoice|charge|transaction|refund|fee|bank|card)s?\b", re.IGNORECASE,
)
DISPUTE_WORD = re.compile(r"\bdisput(?:e[ds]?|ing)\b", re.IGNORECASE)
CLAUSE_BOUNDARIES = re.compile(r"[\n,;.!?]+|\b(?:but|however)\b", re.IGNORECASE)
RISK_DENIAL = re.compile(
    r"\b(?:no|not|never|without|[a-z]+n['’]t)"
    r"(?:\s+(?:a|an|any|the|yet|already|currently|asking|trying|want|need|intend|plan|to|"
    r"open|file|have|raise|start|suspect|payment|billing|card|bank|charge|chargeback|fraud|dispute|or)){0,5}\s*$",
    re.IGNORECASE,
)
DISPUTE_QUESTION = re.compile(
    r"^\s*(?:(?:what|how|when|where) (?:is|are|does|do|happens|can|could|would)|"
    r"(?:can|could) (?:i|we|you)|what['’]s|(?:a )?(?:general )?(?:question|information) (?:about|on|regarding))\b",
    re.IGNORECASE,
)
ACTIVE_DISPUTE = re.compile(
    r"\b(?:(?:my|our|open|existing|active) (?:card |billing |payment )?dispute|"
    r"(?:was|were|have|has|already) (?:already |been )?disputed|"
    r"(?:filed|lodged|submitted|opened|raised) (?:[a-z]+ ){0,3}dispute|"
    r"dispute (?:that )?(?:i|we) (?:filed|lodged|submitted|opened|raised))\b",
    re.IGNORECASE,
)


SCHEMA = (
    """
    CREATE TABLE workflow_runs (
        ticket_id INTEGER NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
        sequence INTEGER NOT NULL CHECK (sequence > 0),
        ticket_version INTEGER NOT NULL CHECK (ticket_version > 0),
        event TEXT NOT NULL,
        stage TEXT NOT NULL,
        detail TEXT NOT NULL,
        at TEXT NOT NULL,
        snapshot TEXT NOT NULL,
        PRIMARY KEY (ticket_id, sequence),
        UNIQUE (ticket_id, ticket_version, event)
    )
    """,
    """
    CREATE TABLE workflow_reviews (
        ticket_id INTEGER NOT NULL,
        sequence INTEGER NOT NULL,
        decision TEXT NOT NULL CHECK (decision IN ('approved', 'rejected')),
        note TEXT NOT NULL,
        at TEXT NOT NULL,
        actor TEXT NOT NULL,
        PRIMARY KEY (ticket_id, sequence),
        FOREIGN KEY (ticket_id, sequence)
            REFERENCES workflow_runs(ticket_id, sequence) ON DELETE CASCADE
    )
    """,
    """
    CREATE TABLE workflow_tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ticket_id INTEGER NOT NULL,
        sequence INTEGER NOT NULL,
        kind TEXT NOT NULL CHECK (kind IN ('handoff', 'evidence_review', 'recheck')),
        queue TEXT NOT NULL,
        status TEXT NOT NULL CHECK (status IN ('open', 'archived')),
        status_reason TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        payload TEXT NOT NULL,
        UNIQUE (ticket_id, sequence, kind),
        FOREIGN KEY (ticket_id, sequence)
            REFERENCES workflow_runs(ticket_id, sequence) ON DELETE CASCADE
    )
    """,
)


class WorkflowConflict(Exception):
    pass


def events_for_update(before, changes):
    events = []
    if any(field in changes for field in ("title", "customer", "message")):
        events.append("ticket_updated")
    if "owner" in changes:
        events.append("owner_changed")
    if "status" in changes:
        if changes["status"] == "Resolved":
            events.append("ticket_resolved")
        elif before["status"] == "Resolved":
            events.append("ticket_reopened")
        elif changes["status"] == "In progress":
            events.append("processing_started")
        else:
            events.append("ticket_returned")
    return events


def event_details(event, ticket):
    if event == "ticket_backfilled":
        stage = {"Open": "triage", "In progress": "investigation", "Resolved": "closure"}[ticket["status"]]
        return stage, "Decision initialized for an existing ticket"
    if event == "owner_changed":
        owner = ticket["owner"]
        return "assignment", f"Assigned to {owner}" if owner else "Ticket unassigned"
    return EVENTS[event]


def policy_source(policy_id):
    return {
        "id": policy_id,
        "kind": "policy",
        **DATA["policies"][policy_id],
        "source": f"Relay Desk policy handbook v1 / {policy_id}",
    }


def find_ledger(text, sample_reference):
    references = {f"INV-{match.group(1)}" for match in INVOICE_REFERENCE.finditer(text)}
    if len(references) > 1:
        return None
    reference = next(iter(references), sample_reference)
    if reference not in DATA["billing"]:
        return None
    return {"reference": reference, **DATA["billing"][reference]}


def payment_label(payment, ledger):
    amount = ledger["amountCents"] / 100
    return f'{payment["id"]} {payment["status"]} ({ledger["currency"]} {amount:.2f})'


def billing_source(ledger):
    reference = ledger["reference"]
    payment_details = ", ".join(payment_label(payment, ledger) for payment in ledger["payments"])
    return {
        "id": ledger["id"],
        "kind": "billing_fact",
        "title": f"Payment ledger · {reference}",
        "source": f"Billing ledger / {reference}",
        "excerpt": f"{payment_details}.",
    }


def has_asserted_risk(clause, pattern):
    return any(
        not RISK_DENIAL.search(clause[:match.start()])
        for match in pattern.finditer(clause)
    )


def assess_risk(text, intent):
    clauses = CLAUSE_BOUNDARIES.split(text)
    payment_context = intent == "billing" or PAYMENT_CONTEXT.search(text) or INVOICE_REFERENCE.search(text)
    has_dispute_claim = bool(payment_context) and any(
        has_asserted_risk(clause, DISPUTE_WORD)
        and (not DISPUTE_QUESTION.match(clause) or has_asserted_risk(clause, ACTIVE_DISPUTE))
        for clause in clauses
    )
    has_risk_claim = has_dispute_claim or any(has_asserted_risk(clause, RISK_CLAIM) for clause in clauses)
    return has_risk_claim, has_dispute_claim


def retrieve(ticket, stage, sample_reference, previous_review):
    classification = semantic.classify(ticket["title"], ticket["message"])
    intent = classification["intent"]
    text = f'{ticket["title"]}\n{ticket["message"]}'
    has_risk_claim, has_dispute_claim = assess_risk(text, intent)
    ledger = find_ledger(text, sample_reference) if intent == "billing" or has_dispute_claim else None
    policies = [POLICY_FOR_INTENT[intent]]
    if has_dispute_claim and intent != "billing":
        policies.append("POL-BILL-01")
    if has_risk_claim:
        policies.append("POL-RISK-01")
    if stage == "closure":
        policies.append("POL-CLOSE-01")
    elif stage == "reopened":
        policies.append("POL-REOPEN-01")

    evidence = [policy_source(policy_id) for policy_id in policies]
    if ledger:
        evidence.append(billing_source(ledger))
    return {
        "classification": classification,
        "evidence": evidence,
        "ledger": ledger,
        "hasRiskClaim": has_risk_claim,
        "hasDisputeClaim": has_dispute_claim,
        "stage": stage,
        "previousReview": previous_review,
        "actualOwner": ticket["owner"],
    }


def apply_policy(context, policy):
    intent = context["classification"]["intent"]
    stage = context["stage"]
    queue, owner = ROUTES[intent]
    route = {
        "queue": queue,
        "owner": owner,
        "evidenceIds": [item["id"] for item in context["evidence"]],
    }

    def decision(outcome, risk, action, reason, draft):
        return {
            "recommendation": {
                **route,
                "outcome": outcome,
                "risk": risk,
                "action": action,
                "reason": reason,
            },
            "draft": f"Hi,\n\n{draft}\n\nThanks,\nSupport",
        }

    def manual(risk, action, reason, draft):
        return decision("human_review", risk, action, reason, draft)

    def suggest(action, reason, draft):
        if stage == "assignment" and context["actualOwner"] and context["actualOwner"] != owner:
            reason += f' The current assignee can coordinate with {queue}.'
        return decision("suggested_action", "low", action, reason, draft)

    if context["hasRiskClaim"]:
        route["queue"] = "Risk review"
        route["owner"] = None
        if context.get("hasDisputeClaim"):
            risk_reason = "The customer reported a payment dispute. An operator should verify the report before communicating a finding."
        else:
            risk_reason = "The request contains a potential fraud, dispute, or account compromise claim. An operator should verify the report."
        return manual(
            "high", "Escalate the risk report", risk_reason,
            "Thanks for alerting us. Our team will review this report and follow up through the support thread.",
        )

    ledger = context["ledger"]
    captures = sum(payment["status"] == "captured" for payment in ledger["payments"]) if ledger else 0
    if captures > 1:
        return manual(
            "high", "Verify the two captured payments",
            "The ledger shows two captured payments. Billing operations must reconcile both payment records.",
            "The payment record shows two captured payments for the same invoice. Our billing team will verify both records and follow up with the next step.",
        )
    if stage == "reopened":
        return manual(
            "medium", "Recheck the unresolved issue",
            "The ticket returned to the active queue. The current issue needs a fresh operator check.",
            "Thanks for following up. Could you tell us what is still happening and when you last saw it?",
        )
    if context["previousReview"] == "rejected":
        return manual(
            "medium", "Recheck the rejected recommendation",
            "An operator rejected a previous recommendation for these ticket details.",
            "Thanks for your patience. Our support team will review the details again and follow up.",
        )

    if intent == "billing":
        if not ledger or captures == 0:
            return manual(
                "medium", "Verify the invoice and payment record",
                "The workflow did not find enough matched payment evidence to confirm what happened.",
                "Could you share the invoice reference or approximate payment date? Please redact sensitive payment details.",
            )
        if policy == SHADOW_POLICY:
            return manual(
                "medium", "Send to mandatory billing review",
                "The shadow policy requires manual verification before communicating any billing finding.",
                "Our billing team will verify the payment record and follow up with confirmed findings.",
            )
        pending = sum(payment["status"] == "pending" for payment in ledger["payments"])
        if pending != 1:
            return manual(
                "medium", "Verify the authorization record",
                "The workflow found a captured payment. The authorization record needs further verification.",
                "Our billing team will check the authorization record and follow up with the next step.",
            )
        action = "Explain the pending authorization"
        if stage == "investigation":
            action = "Verify the pending authorization"
        elif stage == "closure":
            action = "Summarize the verified payment findings"
        return suggest(
            action,
            "The ledger records one captured payment and one pending authorization for the same invoice.",
            f'The payment record for {ledger["reference"]} shows one completed payment and a second entry marked as pending. '
            "The second entry is a pending authorization. If it later appears as a completed charge, please contact us so we can check it again.",
        )

    if stage == "closure":
        return manual(
            "medium", "Verify the outcome before replying",
            "The workflow has a support policy but no evidence of a completed investigation.",
            "Thanks for your patience. Our team will confirm the outcome and follow up with the next step.",
        )
    if intent == "technical":
        return suggest(
            "Collect reproduction details",
            "The technical support policy calls for a reproducible example before diagnosing the reported issue.",
            "Could you send the exact error, the approximate time, and the steps that led to it? Please redact sensitive details.",
        )
    if intent == "account":
        return manual(
            "medium", "Verify the account request",
            "The account support policy requires an operator to verify the requester before recommending account changes.",
            "Could you confirm which account or workspace the request concerns? Please omit passwords and authentication codes.",
        )
    return manual(
        "medium", "Clarify the support request",
        "The classifier did not find enough evidence to choose a specialist queue.",
        "Could you tell us what you were trying to do and what happened? Any details you can share would help.",
    )


def create_task(connection, ticket_id, sequence, kind, recommendation, at, status_reason, note=""):
    action = recommendation["action"]
    reason = recommendation["reason"]
    if kind == "evidence_review":
        action = "Collect evidence and reassess the recommendation"
        reason = f"The operator rejected this recommendation: {recommendation['action']}."
    payload = {
        "action": action,
        "reason": reason,
        "evidenceIds": recommendation["evidenceIds"],
        "note": note,
    }
    connection.execute(
        """
        INSERT INTO workflow_tasks
            (ticket_id, sequence, kind, queue, status, status_reason, created_at, updated_at, payload)
        VALUES (?, ?, ?, ?, 'open', ?, ?, ?, ?)
        """,
        (ticket_id, sequence, kind, recommendation["queue"], status_reason, at, at, json.dumps(payload)),
    )


def archive_tasks(connection, ticket_id, at, reason):
    connection.execute(
        """
        UPDATE workflow_tasks
        SET status = 'archived', status_reason = ?, updated_at = ?
        WHERE ticket_id = ? AND status = 'open'
        """,
        (reason, at, ticket_id),
    )


def record_run(connection, ticket_id, ticket, event, at, sample_reference=None, previous_review=None):
    stage, detail = event_details(event, ticket)
    context = retrieve(ticket, stage, sample_reference, previous_review)
    result = apply_policy(context, STANDARD_POLICY)
    snapshot = {"context": context, "result": result}
    sequence = connection.execute(
        "SELECT COALESCE(MAX(sequence), 0) + 1 FROM workflow_runs WHERE ticket_id = ?",
        (ticket_id,),
    ).fetchone()[0]
    connection.execute(
        """
        INSERT INTO workflow_runs (ticket_id, sequence, ticket_version, event, stage, detail, at, snapshot)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (ticket_id, sequence, ticket["version"], event, stage, detail, at, json.dumps(snapshot)),
    )
    if event == "ticket_resolved":
        archive_tasks(connection, ticket_id, at, "Ticket was marked resolved.")
    elif event == "ticket_updated":
        archive_tasks(connection, ticket_id, at, "Ticket details changed.")
    elif event in ("ticket_reopened", "ticket_returned"):
        archive_tasks(connection, ticket_id, at, "Ticket returned to the active queue for a fresh check.")
        create_task(
            connection, ticket_id, sequence, "recheck", result["recommendation"],
            at, "Ticket returned to the active queue.",
        )


def latest_review_basis(connection, ticket_id):
    row = connection.execute(
        """
        SELECT workflow_reviews.decision, workflow_runs.snapshot
        FROM workflow_runs
        LEFT JOIN workflow_reviews USING (ticket_id, sequence)
        WHERE workflow_runs.ticket_id = ?
        ORDER BY workflow_runs.sequence DESC
        LIMIT 1
        """,
        (ticket_id,),
    ).fetchone()
    if row is None:
        return None
    return row["decision"] or json.loads(row["snapshot"])["context"]["previousReview"]


def steps_for(context, result, review):
    classification = context["classification"]
    count = len(context["evidence"])
    evidence_word = "source" if count == 1 else "sources"
    review_state = {
        "pending": "Awaiting operator review.",
        "approved": "An operator approved this recommendation.",
        "rejected": "An operator rejected this recommendation.",
    }
    if result["recommendation"]["outcome"] == "human_review" and review["status"] == "pending":
        review_summary = "Manual verification required."
    else:
        review_summary = review_state[review["status"]]
    return [
        {"key": "classification", "label": "Classify request",
         "summary": f'The classifier selected {classification["intent"]}.'},
        {"key": "retrieval", "label": "Retrieve evidence",
         "summary": f"Retrieved {count} local {evidence_word}."},
        {"key": "decision", "label": "Apply policy", "summary": result["recommendation"]["reason"]},
        {"key": "draft", "label": "Prepare reply", "summary": "Prepared an English draft for the operator."},
        {"key": "review", "label": "Human review", "summary": review_summary},
    ]


def as_run(row):
    snapshot = json.loads(row["snapshot"])
    context = snapshot["context"]
    result = snapshot["result"]
    review = {
        "status": row["decision"] or "pending",
        "at": row["reviewed_at"],
        "note": row["note"] or "",
        "actor": row["actor"],
    }
    return {
        "sequence": row["sequence"],
        "ticketVersion": row["ticket_version"],
        "at": row["at"],
        "event": row["event"],
        "stage": row["stage"],
        "detail": row["detail"],
        "policy": STANDARD_POLICY,
        "classification": context["classification"],
        "evidence": context["evidence"],
        **result,
        "review": review,
        "stages": steps_for(context, result, review),
    }


def load_tasks(connection, ticket_id):
    rows = connection.execute(
        """
        SELECT id, sequence, kind, queue, status, status_reason, created_at, updated_at, payload
        FROM workflow_tasks
        WHERE ticket_id = ?
        ORDER BY id DESC
        """,
        (ticket_id,),
    )
    return [
        {
            "id": f'TASK-{row["id"]}',
            "sequence": row["sequence"],
            "kind": row["kind"],
            "queue": row["queue"],
            "status": row["status"],
            "createdAt": row["created_at"],
            "updatedAt": row["updated_at"],
            "statusReason": row["status_reason"],
            "payload": json.loads(row["payload"]),
        }
        for row in rows
    ]


def load_workflow(connection, ticket_id, version):
    rows = connection.execute(
        """
        SELECT workflow_runs.*, workflow_reviews.decision, workflow_reviews.note,
               workflow_reviews.at AS reviewed_at, workflow_reviews.actor
        FROM workflow_runs
        LEFT JOIN workflow_reviews USING (ticket_id, sequence)
        WHERE workflow_runs.ticket_id = ?
        ORDER BY workflow_runs.sequence DESC
        """,
        (ticket_id,),
    )
    history = [as_run(row) for row in rows]
    return {
        "ticketId": f"TK-{ticket_id}",
        "ticketVersion": version,
        "latest": history[0],
        "history": history,
        "tasks": load_tasks(connection, ticket_id),
    }


def review_workflow(connection, ticket_id, ticket_version, sequence, decision, note, at):
    latest = connection.execute(
        """
        SELECT workflow_runs.sequence, workflow_runs.snapshot,
               workflow_reviews.decision, workflow_reviews.note
        FROM workflow_runs
        LEFT JOIN workflow_reviews USING (ticket_id, sequence)
        WHERE workflow_runs.ticket_id = ?
        ORDER BY workflow_runs.sequence DESC
        LIMIT 1
        """,
        (ticket_id,),
    ).fetchone()
    if latest["sequence"] != sequence:
        raise WorkflowConflict("The workflow has changed. Reload it and review the latest recommendation.")
    if latest["decision"] is None:
        connection.execute(
            """
            INSERT INTO workflow_reviews (ticket_id, sequence, decision, note, at, actor)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (ticket_id, sequence, decision, note, at, "Local operator"),
        )
        snapshot = json.loads(latest["snapshot"])
        archive_tasks(connection, ticket_id, at, "Superseded by a newer operator review.")
        kind = "handoff" if decision == "approved" else "evidence_review"
        create_task(
            connection, ticket_id, sequence, kind, snapshot["result"]["recommendation"],
            at, f"Operator {decision} the recommendation.", note,
        )
    elif (latest["decision"], latest["note"]) != (decision, note):
        raise WorkflowConflict("A review has already been recorded for this recommendation.")
    return load_workflow(connection, ticket_id, ticket_version)


def simulate_workflow(connection, ticket_id, ticket_version, policy):
    row = connection.execute(
        """
        SELECT sequence, snapshot FROM workflow_runs
        WHERE ticket_id = ?
        ORDER BY sequence DESC
        LIMIT 1
        """,
        (ticket_id,),
    ).fetchone()
    snapshot = json.loads(row["snapshot"])
    baseline = snapshot["result"]
    candidate = apply_policy(snapshot["context"], policy)
    changes = [
        field for field in ("outcome", "action", "queue", "owner", "reason", "risk")
        if baseline["recommendation"][field] != candidate["recommendation"][field]
    ]
    if baseline["draft"] != candidate["draft"]:
        changes.append("draft")
    summary = {
        "suggested_action": "The shadow policy still recommends the same action.",
        "human_review": "The shadow policy still calls for manual verification.",
    }
    if changes:
        description = "The shadow policy requires manual verification before sharing this billing finding."
    else:
        description = summary[baseline["recommendation"]["outcome"]]
    return {
        "ticketId": f"TK-{ticket_id}",
        "ticketVersion": ticket_version,
        "sequence": row["sequence"],
        "baselinePolicy": STANDARD_POLICY,
        "policy": policy,
        "baseline": baseline,
        "candidate": candidate,
        "changes": changes,
        "summary": description,
    }
