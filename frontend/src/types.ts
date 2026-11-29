export const STATUSES = ['Open', 'In progress', 'Resolved'] as const;
export const OWNERS = ['Alex Morgan', 'Jamie Rivera'] as const;
export const CURRENT_USER: Owner = 'Alex Morgan';

export const TEXT_LIMITS = { title: 200, customer: 120, message: 10_000 } as const;

export type Status = (typeof STATUSES)[number];
export type Owner = (typeof OWNERS)[number];

export interface ActivityEvent {
  label: string;
  at: string;
}

export interface Ticket {
  id: string;
  title: string;
  customer: string;
  message: string;
  owner: Owner | null;
  status: Status;
  version: number;
  activity: ActivityEvent[];
}

export interface NewTicket {
  title: string;
  customer: string;
  message: string;
}

export type TicketChange = Partial<Pick<Ticket, 'owner' | 'status'>>;

export type View = 'all' | 'mine';
export type StatusFilter = Status | 'all';

export const WORKFLOW_SHADOW_POLICY = 'strict_billing_review';

export type WorkflowEvent =
  | 'ticket_backfilled' | 'ticket_created' | 'ticket_updated' | 'owner_changed'
  | 'processing_started' | 'ticket_resolved' | 'ticket_reopened' | 'ticket_returned';
export type WorkflowStageKey = 'triage' | 'assignment' | 'investigation' | 'closure' | 'reopened';
export type Intent = 'billing' | 'technical' | 'account' | 'other';
export type Risk = 'low' | 'medium' | 'high';
export type Outcome = 'suggested_action' | 'human_review';
export type ReviewDecision = 'approved' | 'rejected';

export interface Classification {
  intent: Intent;
  confidence: number;
  engine: string;
  signals: string[];
}

export interface Evidence {
  id: string;
  kind: 'policy' | 'billing_fact';
  title: string;
  source: string;
  excerpt: string;
}

export interface Recommendation {
  outcome: Outcome;
  action: string;
  queue: string;
  owner: Owner | null;
  reason: string;
  risk: Risk;
  evidenceIds: string[];
}

export interface Review {
  status: 'pending' | ReviewDecision;
  at: string | null;
  note: string;
  actor: string | null;
}

export interface RunStage {
  key: string;
  label: string;
  summary: string;
}

export interface DecisionRun {
  sequence: number;
  ticketVersion: number;
  at: string;
  event: WorkflowEvent;
  stage: WorkflowStageKey;
  detail: string;
  policy: string;
  classification: Classification;
  evidence: Evidence[];
  recommendation: Recommendation;
  draft: string;
  review: Review;
  stages: RunStage[];
}

export interface WorkflowTask {
  id: string;
  sequence: number;
  kind: 'handoff' | 'evidence_review' | 'recheck';
  queue: string;
  status: 'open' | 'archived';
  createdAt: string;
  updatedAt: string;
  statusReason: string;
  payload: {
    action?: string;
    reason?: string;
    evidenceIds?: string[];
    note?: string;
  };
}

export interface Workflow {
  ticketId: string;
  ticketVersion: number;
  latest: DecisionRun | null;
  history: DecisionRun[];
  tasks?: WorkflowTask[];
}

export interface PolicyOutcome {
  recommendation: Recommendation;
  draft: string;
}

export type SimulationChange = 'outcome' | 'action' | 'queue' | 'owner' | 'reason' | 'risk' | 'draft';

export interface Simulation {
  ticketId: string;
  ticketVersion: number;
  sequence: number;
  baselinePolicy: string;
  policy: string;
  baseline: PolicyOutcome;
  candidate: PolicyOutcome;
  changes: SimulationChange[];
  summary: string;
}
