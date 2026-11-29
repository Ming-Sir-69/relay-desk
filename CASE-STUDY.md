# Relay Desk · Evidence-led support triage

Maya reports two charges on her November invoice. A support operator needs to know whether two payments actually settled, who should take the case, and what can safely be said to the customer.

## From request to internal handoff

The local text classifier selects a specialty. Relay Desk retrieves the matching policy and, when available, a fictional invoice ledger. In this case the ledger shows one capture and one pending authorization. The standard policy suggests an explanation and prepares an English draft. The operator can inspect the cited records, approve the run, and see the resulting internal handoff. A second captured payment or missing evidence follows a different review path.

![Decision record in the desktop inbox](evidence/automation/desktop.png)

## Rehearse a policy change

Replay the same run under a stricter billing policy. The comparison shows which recommendations, risks and draft text would change. It uses the stored evidence and leaves live decisions and tasks intact.

![An internal task after human review on mobile](evidence/automation/mobile.png)

## Close, audit and reopen

Resolution archives open tasks. Reopening the case generates a recheck. Run snapshots retain the triggering event, evidence, recommendation and human decision. The audit connects the original request to the internal work performed. Retrying an identical approval preserves a single task.

[Watch the 44-second product film](https://github.com/Ming-Sir-69/relay-desk/releases/download/v1.2.0/Relay-Desk-Edit-03.mp4) · [Workflow API](WORKFLOW-API.md) · [Model card](backend/model_assets/MODEL_CARD.md)

## What this demonstrates

This is a runnable single-operator portfolio project with fictional English tickets, local policies and synthetic payment records. A trained offline classifier supports triage. Explicit policy rules and templates drive evidence selection, risk handling and reply drafts. Actions are local to the workspace. Classifier evaluation and workflow tests cover the published synthetic cases. Production customer outcomes and time savings have not been measured.
