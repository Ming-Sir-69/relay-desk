window.STORY = {
  "inbox": [
    {
      "id": "TK-1042",
      "title": "Duplicate charge on November invoice",
      "customer": "Maya Chen",
      "message": "I see two identical charges on our November invoice. Could you check whether the second payment went through and confirm what I should do next?",
      "owner": null,
      "status": "Open",
      "version": 1,
      "activity": [
        {
          "label": "Maya Chen opened this ticket",
          "at": "2026-11-29T02:28:00Z"
        }
      ]
    },
    {
      "id": "TK-1041",
      "title": "Export fails for larger reports",
      "customer": "Jordan Bell",
      "message": "Exporting last quarter's activity returns an error. Exports for individual weeks complete successfully.",
      "owner": null,
      "status": "Open",
      "version": 1,
      "activity": [
        {
          "label": "Jordan Bell opened this ticket",
          "at": "2026-11-29T01:17:00Z"
        }
      ]
    },
    {
      "id": "TK-1038",
      "title": "Unable to invite a teammate",
      "customer": "Nora Patel",
      "message": "The teammate invitation went to an old email address. How can I update it and send a fresh invitation?",
      "owner": "Alex Morgan",
      "status": "Open",
      "version": 1,
      "activity": [
        {
          "label": "Nora Patel opened this ticket",
          "at": "2026-11-28T08:10:00Z"
        }
      ]
    },
    {
      "id": "TK-1036",
      "title": "Update the company billing address",
      "customer": "Evan Shaw",
      "message": "Please update the billing address for the next invoice. The new address is on our account profile.",
      "owner": "Jamie Rivera",
      "status": "Resolved",
      "version": 1,
      "activity": [
        {
          "label": "Jamie Rivera resolved this ticket",
          "at": "2026-11-28T06:21:00Z"
        },
        {
          "label": "Evan Shaw opened this ticket",
          "at": "2026-11-28T05:55:00Z"
        }
      ]
    },
    {
      "id": "TK-1034",
      "title": "Missing item in order confirmation",
      "customer": "Sam Rivera",
      "message": "The confirmation only shows two of the three items in my order. Can you check the third item?",
      "owner": null,
      "status": "Open",
      "version": 1,
      "activity": [
        {
          "label": "Sam Rivera opened this ticket",
          "at": "2026-11-25T03:42:00Z"
        }
      ]
    }
  ],
  "ticket": {
    "id": "TK-1042",
    "title": "Duplicate charge on November invoice",
    "customer": "Maya Chen",
    "message": "I see two identical charges on our November invoice. Could you check whether the second payment went through and confirm what I should do next?",
    "owner": null,
    "status": "Open",
    "version": 1,
    "activity": [
      {
        "label": "Maya Chen opened this ticket",
        "at": "2026-11-29T02:28:00Z"
      }
    ]
  },
  "workflow": {
    "ticketId": "TK-1042",
    "ticketVersion": 1,
    "latest": {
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
    },
    "history": [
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
    ],
    "tasks": []
  },
  "reviewed": {
    "ticketId": "TK-1042",
    "ticketVersion": 1,
    "latest": {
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
        "status": "approved",
        "at": "2026-11-29T13:18:20.702Z",
        "note": "Checked the ledger against the billing policy.",
        "actor": "Local operator"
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
          "summary": "An operator approved this recommendation."
        }
      ]
    },
    "history": [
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
          "status": "approved",
          "at": "2026-11-29T13:18:20.702Z",
          "note": "Checked the ledger against the billing policy.",
          "actor": "Local operator"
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
            "summary": "An operator approved this recommendation."
          }
        ]
      }
    ],
    "tasks": [
      {
        "id": "TASK-1",
        "sequence": 1,
        "kind": "handoff",
        "queue": "Billing operations",
        "status": "open",
        "createdAt": "2026-11-29T13:18:20.702Z",
        "updatedAt": "2026-11-29T13:18:20.702Z",
        "statusReason": "Operator approved the recommendation.",
        "payload": {
          "action": "Explain the pending authorization",
          "reason": "The synthetic ledger records one captured payment and one pending authorization for the same invoice.",
          "evidenceIds": [
            "POL-BILL-01",
            "BILL-1042"
          ],
          "note": "Checked the ledger against the billing policy."
        }
      }
    ]
  },
  "simulation": {
    "ticketId": "TK-1042",
    "ticketVersion": 1,
    "sequence": 1,
    "baselinePolicy": "standard",
    "policy": "strict_billing_review",
    "baseline": {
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
      "draft": "Hi,\n\nThe payment record for INV-DEMO-1042 shows one completed payment and a second entry marked as pending. The second entry is a pending authorization. If it later appears as a completed charge, please contact us so we can check it again.\n\nThanks,\nSupport"
    },
    "candidate": {
      "recommendation": {
        "queue": "Billing operations",
        "owner": "Jamie Rivera",
        "evidenceIds": [
          "POL-BILL-01",
          "BILL-1042"
        ],
        "outcome": "human_review",
        "risk": "medium",
        "action": "Send to mandatory billing review",
        "reason": "The shadow policy requires manual verification before communicating any billing finding."
      },
      "draft": "Hi,\n\nOur billing team will verify the payment record and follow up with confirmed findings.\n\nThanks,\nSupport"
    },
    "changes": [
      "outcome",
      "action",
      "reason",
      "risk",
      "draft"
    ],
    "summary": "The shadow policy requires manual verification before sharing this billing finding."
  },
  "closed": {
    "ticketId": "TK-1042",
    "ticketVersion": 4,
    "latest": {
      "sequence": 4,
      "ticketVersion": 4,
      "at": "2026-11-29T13:18:20.709Z",
      "event": "ticket_resolved",
      "stage": "closure",
      "detail": "Ticket marked resolved",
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
          "id": "POL-CLOSE-01",
          "kind": "policy",
          "title": "Closing a case",
          "excerpt": "Summarize verified facts and the next step. If the outcome remains unverified or a reviewer rejected the recommendation, flag the case for manual closure review.",
          "source": "Relay Desk policy handbook v1 / POL-CLOSE-01"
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
          "POL-CLOSE-01",
          "BILL-1042"
        ],
        "outcome": "suggested_action",
        "risk": "low",
        "action": "Summarize the verified payment findings",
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
          "summary": "Retrieved 3 local sources."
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
    },
    "history": [
      {
        "sequence": 4,
        "ticketVersion": 4,
        "at": "2026-11-29T13:18:20.709Z",
        "event": "ticket_resolved",
        "stage": "closure",
        "detail": "Ticket marked resolved",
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
            "id": "POL-CLOSE-01",
            "kind": "policy",
            "title": "Closing a case",
            "excerpt": "Summarize verified facts and the next step. If the outcome remains unverified or a reviewer rejected the recommendation, flag the case for manual closure review.",
            "source": "Relay Desk policy handbook v1 / POL-CLOSE-01"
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
            "POL-CLOSE-01",
            "BILL-1042"
          ],
          "outcome": "suggested_action",
          "risk": "low",
          "action": "Summarize the verified payment findings",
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
            "summary": "Retrieved 3 local sources."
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
      },
      {
        "sequence": 3,
        "ticketVersion": 3,
        "at": "2026-11-29T13:18:20.707Z",
        "event": "processing_started",
        "stage": "investigation",
        "detail": "Investigation started",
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
          "action": "Verify the pending authorization",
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
      },
      {
        "sequence": 2,
        "ticketVersion": 2,
        "at": "2026-11-29T13:18:20.706Z",
        "event": "owner_changed",
        "stage": "assignment",
        "detail": "Assigned to Jamie Rivera",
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
      },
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
          "status": "approved",
          "at": "2026-11-29T13:18:20.702Z",
          "note": "Checked the ledger against the billing policy.",
          "actor": "Local operator"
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
            "summary": "An operator approved this recommendation."
          }
        ]
      }
    ],
    "tasks": [
      {
        "id": "TASK-1",
        "sequence": 1,
        "kind": "handoff",
        "queue": "Billing operations",
        "status": "archived",
        "createdAt": "2026-11-29T13:18:20.702Z",
        "updatedAt": "2026-11-29T13:18:20.709Z",
        "statusReason": "Ticket was marked resolved.",
        "payload": {
          "action": "Explain the pending authorization",
          "reason": "The synthetic ledger records one captured payment and one pending authorization for the same invoice.",
          "evidenceIds": [
            "POL-BILL-01",
            "BILL-1042"
          ],
          "note": "Checked the ledger against the billing policy."
        }
      }
    ]
  }
};
