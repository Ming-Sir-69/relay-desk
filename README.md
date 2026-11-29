# Relay Desk

A local support desk that turns a ticket into a reviewable decision. Relay Desk classifies the request, retrieves supporting records, applies a policy, prepares a draft, and records the operator’s decision. Approved runs create internal handoffs. The original inbox, mobile layout and ticket history are available from the same app.

![Relay Desk billing review on desktop](evidence/automation/desktop.png)

[Watch the 44-second portfolio film](https://github.com/Ming-Sir-69/relay-desk/releases/download/v1.2.0/Relay-Desk-Edit-03.mp4) · [Read the case study](CASE-STUDY.md) · [View the mobile interface](evidence/automation/mobile.png)

## Run locally

Use Python 3.11 or later and Node.js 22.12 or later with npm. The API, SQLite store and classifier use the Python standard library. The bundled model runs offline. npm needs network access to install the dependencies in the lockfiles.

```sh
(cd frontend && npm ci && npm run build)
mkdir -p .runtime
python3 -m backend.server --port 8361 --db .runtime/relay.sqlite3
```

Open `http://127.0.0.1:8361`. The server binds to loopback. An empty database is seeded with five fictional cases. Existing version-one databases are upgraded on startup. To rehearse a clean demo, choose a fresh database filename.

## Try the decision workflow

1. Open Maya Chen’s November invoice ticket, TK-1042. Open its **Decision record**. The local model identifies billing language in the request. The workflow retrieves a handbook rule and a fictional payment ledger with one capture and one pending authorization.
2. Read the recommendation, evidence and English draft. Approve the run and inspect the internal handoff. An identical approval retry leaves the existing task in place. Rejection opens an evidence-review task.
3. Select **Compare policy**. The strict billing policy routes the same evidence to mandatory manual verification. Inspect the changed fields, then return to the live case. The simulation has no write side effects.
4. Assign the ticket, start the investigation and resolve it. Inspect the sequence history and archived task. Reopen it to trigger a fresh review task.

For a second path, create an English billing ticket referencing `INV-DEMO-1043`. Its synthetic ledger has two captured payments, so the standard policy calls for human verification. An unknown invoice, competing topics, and a reported stolen card exercise different fallback paths.

| Trigger | Work performed locally | Inspectable output |
|---|---|---|
| Create or change case details | Classify text, retrieve policy and available billing facts, route risk, compose a draft | Run snapshot, feature signals, evidence IDs, queue, suggested owner and draft |
| Change owner / start work | Re-evaluate the case at assignment or investigation time | A new run tied to that ticket version |
| Approve / reject the current run | Store review and create an internal queue task in the same transaction | Reviewer decision, note, task type and status |
| Resolve / reopen | Record the closure decision and archive active work; reopen triggers a recheck | Prior runs, task transitions and the current decision |
| Request a shadow comparison | Replay recorded classification and evidence under a stricter policy | Baseline and candidate recommendations, drafts and changed fields |

## Model, rules, and data

The text model uses learned word and character n-gram features. It can abstain on weak or conflicting evidence. Its score describes match strength; it is uncalibrated. Routing policy, evidence lookup and English draft composition use explicit rules and templates. All records and training examples in this project are synthetic. The application records local tasks. External email, CRM and payment systems are outside this workspace.

See the [model card and evaluation](backend/model_assets/MODEL_CARD.md), [ticket API](API.md), and [workflow contract](WORKFLOW-API.md).

## Verify

```sh
python3 -m unittest discover -s backend/tests
python3 -m unittest discover -s tests
python3 -m backend.model_assets.evaluate
(cd verification && npm ci && npm test && node workflow-browser.mjs)
```

Browser tests launch a private server and temporary SQLite database. On macOS they use installed Google Chrome. Elsewhere, set `CHROME_BIN` to a compatible Chromium executable. This demonstration runs as a single local operator. A hosted multi-user deployment would additionally need authentication, tenant isolation, operations monitoring and evaluation against representative data.

## License and credits

The project code is available under the [MIT License](LICENSE). The personal signature and EM brand artwork identify the author. The score uses CC0 samples from the [Versilian Community Sample Library](https://github.com/sgossner/VCSL). The [sample license](motion-automation/audio/edition-03/samples/VCSL-LICENSE) is included.
