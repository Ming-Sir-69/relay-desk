import { useEffect, useId, useRef, useState, type ReactNode } from 'react';
import { exactWhen, longWhen } from '../format';
import {
  WORKFLOW_SHADOW_POLICY,
  type DecisionRun, type Evidence, type Outcome, type PolicyOutcome, type Review, type Risk, type Simulation,
  type SimulationChange, type Ticket, type WorkflowEvent, type WorkflowStageKey, type WorkflowTask,
} from '../types';
import { useWorkflow } from '../useWorkflow';
import { Spinner } from './Bits';
import { AlertIcon, CheckIcon, ChevronDownIcon, CloseIcon, RefreshIcon } from './Icons';

const NOTE_LIMIT = 500;

const EVENT_LABEL: Record<WorkflowEvent, string> = {
  ticket_backfilled: 'Existing ticket backfilled',
  ticket_created: 'Ticket created',
  ticket_updated: 'Ticket edited',
  owner_changed: 'Owner changed',
  processing_started: 'Work started',
  ticket_resolved: 'Ticket resolved',
  ticket_reopened: 'Ticket reopened',
  ticket_returned: 'Ticket returned',
};

const STAGE_LABEL: Record<WorkflowStageKey, string> = {
  triage: 'Triage',
  assignment: 'Assignment',
  investigation: 'Investigation',
  closure: 'Closure audit',
  reopened: 'Reopened',
};

const OUTCOME_LABEL: Record<Outcome, string> = {
  suggested_action: 'Suggested action',
  human_review: 'Needs human review',
};

const INTENT_LABEL: Record<string, string> = { billing: 'Billing', technical: 'Technical', account: 'Account', other: 'Other' };

const STEP_SOURCE: Record<string, 'Model' | 'Rules' | 'Human'> = {
  classification: 'Model',
  retrieval: 'Rules',
  decision: 'Rules',
  draft: 'Rules',
  review: 'Human',
};

const CHANGE_ROWS: { key: SimulationChange; label: string }[] = [
  { key: 'outcome', label: 'Outcome' },
  { key: 'risk', label: 'Risk' },
  { key: 'action', label: 'Action' },
  { key: 'queue', label: 'Queue' },
  { key: 'owner', label: 'Owner' },
  { key: 'reason', label: 'Reason' },
  { key: 'draft', label: 'Reply draft' },
];

const TASK_LABEL: Record<string, string> = {
  handoff: 'Handoff',
  evidence_review: 'Evidence review',
  recheck: 'Recheck',
};

const taskTitle = (task: WorkflowTask) => `${TASK_LABEL[task.kind] ?? task.kind} → ${task.queue}`;

function TaskItem({ task, inline = false }: { task: WorkflowTask; inline?: boolean }) {
  return (
    <li className={`tasks__item tasks__item--${task.status}`} data-testid={inline ? undefined : `workflow-task-${task.id}`} data-kind={task.kind} data-status={task.status}>
      <span className="tasks__id">{task.id}</span>
      <span className="tasks__main">
        <span className="tasks__head">
          <strong>{TASK_LABEL[task.kind] ?? task.kind}</strong> → {task.queue}
          <span className="tasks__run">run #{task.sequence}</span>
        </span>
        {task.payload.action && <span className="tasks__action">{task.payload.action}</span>}
        {task.payload.reason && <span className="tasks__why">{task.payload.reason}</span>}
        {task.payload.note && <q className="tasks__note">{task.payload.note}</q>}
        {task.payload.evidenceIds && task.payload.evidenceIds.length > 0 && (
          <span className="tasks__cites">{task.payload.evidenceIds.join(', ')}</span>
        )}
        <span className="tasks__reason">
          {task.status === 'archived' ? 'Archived' : 'Opened'}: {task.statusReason}{' '}
          <time dateTime={task.updatedAt} title={exactWhen(task.updatedAt)}>{longWhen(task.updatedAt)}</time>
        </span>
      </span>
      <span className={`tasks__status tasks__status--${task.status}`}>{task.status === 'open' ? 'Open' : 'Archived'}</span>
    </li>
  );
}

function Tasks({ tasks }: { tasks: WorkflowTask[] }) {
  const open = tasks.filter(task => task.status === 'open');
  const archived = tasks.filter(task => task.status !== 'open');
  return (
    <div className="tasks-wrap" data-testid="workflow-tasks">
      {open.length > 0 ? (
        <ul className="tasks">{open.map(task => <TaskItem key={task.id} task={task} />)}</ul>
      ) : (
        <p className="decision__muted">
          {archived.length > 0 ? 'No open tasks.' : 'No internal tasks yet.'} Approving creates a handoff, rejecting opens an evidence review, and reopening adds a recheck.
        </p>
      )}
      {archived.length > 0 && (
        <details className="tasks__archive" data-testid="workflow-tasks-archived">
          <summary>Archived tasks <span className="activity__n">{archived.length}</span><ChevronDownIcon className="runs__chev" /></summary>
          <ul className="tasks">{archived.map(task => <TaskItem key={task.id} task={task} />)}</ul>
        </details>
      )}
    </div>
  );
}

const policyName = (policy: string) =>
  policy === 'standard' ? 'Standard policy'
    : policy === WORKFLOW_SHADOW_POLICY ? 'Strict billing review'
      : policy.replace(/_/g, ' ').replace(/^./, c => c.toUpperCase());

const eventName = (run: DecisionRun) => EVENT_LABEL[run.event] ?? run.detail ?? run.event;
const stageName = (run: DecisionRun) => STAGE_LABEL[run.stage] ?? run.stage;
const matchScore = (value: number) => Math.round(Math.max(0, Math.min(1, value)) * 100);
const SCORE_NOTE = 'Uncalibrated evidence score from a local model trained on synthetic tickets. Not a probability or accuracy.';

function RiskMark({ risk }: { risk: Risk }) {
  return <span className={`risk risk--${risk}`}><span className="risk__bar" aria-hidden="true" />{risk[0].toUpperCase() + risk.slice(1)} risk</span>;
}

function ReviewMark({ review }: { review: Review }) {
  if (review.status === 'pending') return <span className="verdict verdict--pending">Awaiting review</span>;
  return (
    <span className={`verdict verdict--${review.status}`}>
      {review.status === 'approved' ? <CheckIcon size={13} strokeWidth={2.4} /> : <CloseIcon size={13} strokeWidth={2.4} />}
      {review.status === 'approved' ? 'Approved' : 'Rejected'}
    </span>
  );
}

function EvidenceList({ evidence, cited }: { evidence: Evidence[]; cited: string[] }) {
  if (evidence.length === 0) return <p className="decision__none">No policy or billing record matched this request.</p>;
  return (
    <ul className="evidence">
      {evidence.map(item => (
        <li key={item.id} className={`evidence__item evidence__item--${item.kind}`}>
          <p className="evidence__top">
            <span className="evidence__kind">{item.kind === 'policy' ? 'Policy' : 'Billing record'}</span>
            <span className="evidence__id">{item.id}</span>
            {cited.includes(item.id) && <span className="evidence__cited">Cited</span>}
          </p>
          <p className="evidence__title">{item.title}</p>
          <p className="evidence__excerpt">{item.excerpt}</p>
          <p className="evidence__source">{item.source}</p>
        </li>
      ))}
    </ul>
  );
}

function RunBody({ run }: { run: DecisionRun }) {
  const rec = run.recommendation;
  return (
    <div className="run">
      <section className="run__cell run__cell--model" aria-label="Model triage">
        <h4 className="run__label"><span className="source source--model">Model</span> Triage</h4>
        <p className="intent">
          <span className="intent__name">{INTENT_LABEL[run.classification.intent] ?? run.classification.intent}</span>
          <span className="intent__conf" data-testid="workflow-match-score">Match score {matchScore(run.classification.confidence)}/100</span>
        </p>
        <span className="meter" aria-hidden="true"><span style={{ width: `${matchScore(run.classification.confidence)}%` }} /></span>
        <p className="run__fine">{SCORE_NOTE}</p>
        {run.classification.signals.length > 0 && (
          <ul className="signals" aria-label="Signals">
            {run.classification.signals.map(signal => <li key={signal}>{signal}</li>)}
          </ul>
        )}
        <p className="run__engine" title="Classifier implementation reported by the server">{run.classification.engine}</p>
      </section>

      <section className="run__cell run__cell--evidence" aria-label="Evidence">
        <h4 className="run__label"><span className="source source--rules">Rules</span> Evidence</h4>
        <EvidenceList evidence={run.evidence} cited={rec.evidenceIds} />
      </section>

      <section className="run__cell run__cell--route" aria-label="Risk route and recommendation">
        <h4 className="run__label"><span className="source source--rules">Rules</span> Route · {policyName(run.policy)}</h4>
        <p className="route__head">
          <span className={`outcome outcome--${rec.outcome}`}>{OUTCOME_LABEL[rec.outcome] ?? rec.outcome}</span>
          <RiskMark risk={rec.risk} />
        </p>
        <p className="route__action">{rec.action}</p>
        <dl className="route__facts">
          <div><dt>Queue</dt><dd>{rec.queue}</dd></div>
          <div><dt>Suggested owner</dt><dd>{rec.owner ?? 'None'}</dd></div>
        </dl>
        <p className="route__reason">{rec.reason}</p>
        {rec.evidenceIds.length > 0 && <p className="route__cites">Cites {rec.evidenceIds.join(', ')}</p>}
      </section>

      <section className="run__cell run__cell--draft" aria-label="Reply draft">
        <h4 className="run__label"><span className="source source--rules">Rules</span> Reply draft <span className="run__aside">template · not sent</span></h4>
        <blockquote className="draft">{run.draft || 'No draft for this run.'}</blockquote>
      </section>
    </div>
  );
}

function Flow({ run }: { run: DecisionRun }) {
  return (
    <ol className="flow" aria-label={`Run ${run.sequence} stages`}>
      <li className="flow__step flow__step--trigger">
        <span className="flow__pin" aria-hidden="true" />
        <span className="flow__name">{eventName(run)} <span className="source source--event">Trigger</span></span>
        <span className="flow__summary">{stageName(run)} · ticket v{run.ticketVersion} · <time dateTime={run.at} title={exactWhen(run.at)}>{longWhen(run.at)}</time></span>
      </li>
      {run.stages.map(step => {
        const source = STEP_SOURCE[step.key];
        const waiting = step.key === 'review' && run.review.status === 'pending';
        return (
          <li key={step.key} className={`flow__step${waiting ? ' flow__step--waiting' : ''}`}>
            <span className="flow__pin" aria-hidden="true" />
            <span className="flow__name">
              {step.label}
              {source && <span className={`source source--${source.toLowerCase()}`}>{source}</span>}
            </span>
            <span className="flow__summary">{step.summary}</span>
          </li>
        );
      })}
    </ol>
  );
}

function valueOf(outcome: PolicyOutcome, key: SimulationChange): string {
  if (key === 'draft') return outcome.draft;
  if (key === 'outcome') return OUTCOME_LABEL[outcome.recommendation.outcome] ?? outcome.recommendation.outcome;
  if (key === 'risk') return outcome.recommendation.risk[0].toUpperCase() + outcome.recommendation.risk.slice(1);
  const value = outcome.recommendation[key];
  return value ?? 'None';
}

function Comparison({ simulation }: { simulation: Simulation }) {
  const changed = new Set(simulation.changes);
  return (
    <div className="compare" data-testid="workflow-simulation" aria-live="polite">
      <p className="compare__summary">{simulation.summary}</p>
      <p className="compare__note">Read-only comparison on run #{simulation.sequence}. Same model result and evidence; nothing is saved.</p>
      <table className="compare__table">
        <thead>
          <tr>
            <th scope="col"><span className="sr-only">Field</span></th>
            <th scope="col">{policyName(simulation.baselinePolicy)} <span className="compare__tag">recorded</span></th>
            <th scope="col">{policyName(simulation.policy)} <span className="compare__tag">shadow</span></th>
          </tr>
        </thead>
        <tbody>
          {CHANGE_ROWS.map(row => {
            const isChanged = changed.has(row.key);
            return (
              <tr key={row.key} className={isChanged ? 'is-changed' : undefined}>
                <th scope="row">{row.label}{isChanged && <span className="compare__flag">changed</span>}</th>
                <td data-label={policyName(simulation.baselinePolicy)} className={row.key === 'draft' ? 'compare__draft' : undefined}>{valueOf(simulation.baseline, row.key)}</td>
                <td data-label={policyName(simulation.policy)} className={row.key === 'draft' ? 'compare__draft' : undefined}>{valueOf(simulation.candidate, row.key)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

interface Props {
  ticket: Ticket;
  open: boolean;
  onToggle: () => void;
  onTicketStale: () => void;
  onReviewed: (message: string) => void;
}

export function DecisionRecord({ ticket, open, onToggle, onTicketStale, onReviewed }: Props) {
  const wf = useWorkflow(ticket.id, ticket.version, onTicketStale);
  const [note, setNote] = useState('');
  const bodyId = useId();
  const noteId = useId();
  const run = wf.workflow?.latest ?? null;
  const history = wf.workflow?.history ?? [];
  const tasks = wf.workflow?.tasks ?? [];
  const openTasks = tasks.filter(task => task.status === 'open');
  const runTasks = run ? tasks.filter(task => task.sequence === run.sequence) : [];
  const resultRef = useRef<HTMLDivElement>(null);
  const [focusResult, setFocusResult] = useState(false);

  useEffect(() => {
    if (!focusResult || !resultRef.current) return;
    resultRef.current.focus();
    setFocusResult(false);
  }, [focusResult, run?.review.status]);
  const catchingUp = wf.refreshing || (wf.workflow !== null && wf.workflow.ticketVersion !== ticket.version);
  const canReview = run !== null && run.review.status === 'pending' && !catchingUp && !wf.reviewing;

  async function decide(decision: 'approved' | 'rejected') {
    const reviewedSeq = run?.sequence;
    const saved = await wf.review(decision, note);
    if (!saved) return;
    setNote('');
    const created = (saved.tasks ?? []).find(task => task.sequence === reviewedSeq && task.status === 'open');
    onReviewed(`${ticket.id} run #${reviewedSeq} ${decision}${created ? ` · ${created.id} ${taskTitle(created)}` : ''}`);
    setFocusResult(true);
  }

  let line: ReactNode;
  if (wf.load === 'loading') line = <span className="decision__muted"><Spinner /> Loading the decision record…</span>;
  else if (wf.load === 'gone') line = <span className="decision__muted">This ticket no longer exists.</span>;
  else if (wf.load === 'error' && !run) line = <span className="decision__muted">Decision record unavailable. {wf.loadError}</span>;
  else if (!run) line = <span className="decision__muted">No decision run recorded yet.</span>;
  else line = (
    <>
      <span className="decision__intent" title={SCORE_NOTE}>{INTENT_LABEL[run.classification.intent] ?? run.classification.intent} · match {matchScore(run.classification.confidence)}/100</span>
      <span className="decision__action">{run.recommendation.action}</span>
      <span className="decision__marks"><RiskMark risk={run.recommendation.risk} /><ReviewMark review={run.review} /></span>
      {openTasks[0] && (
        <span className="decision__task" data-testid="workflow-slip-task">
          <span className="tasks__status tasks__status--open">Open task</span>
          <span><strong>{openTasks[0].id}</strong> {taskTitle(openTasks[0])}{openTasks.length > 1 && <> · +{openTasks.length - 1} more</>}</span>
        </span>
      )}
    </>
  );

  return (
    <section
      className={`decision${open ? ' decision--open' : ''}`}
      aria-labelledby={`${bodyId}-title`}
      data-testid="workflow"
      data-sequence={run?.sequence}
      data-review={run?.review.status}
      aria-busy={wf.load === 'loading' || catchingUp || undefined}
    >
      <div className="decision__slip">
        <div className="decision__head">
          <h3 className="decision__title" id={`${bodyId}-title`}>Decision record</h3>
          {run && <span className="decision__run">Run #{run.sequence} · {stageName(run)}</span>}
          {catchingUp && wf.load === 'ready' && <span className="decision__sync"><Spinner /> Syncing</span>}
        </div>
        <p className="decision__line">{line}</p>
        <div className="decision__cta">
          {wf.load === 'error' && !run ? (
            <button type="button" className="btn btn--line btn--sm" data-testid="workflow-retry" onClick={wf.retry} disabled={wf.refreshing}>
              <RefreshIcon className={wf.refreshing ? 'spin' : undefined} /> Try again
            </button>
          ) : (
            <button
              type="button"
              className="btn btn--line btn--sm decision__toggle"
              data-testid="workflow-open"
              aria-expanded={open}
              aria-controls={bodyId}
              onClick={onToggle}
              disabled={wf.load === 'gone'}
            >
              {open ? 'Hide record' : run?.review.status === 'pending' ? 'Review decision' : 'Open record'}
              <ChevronDownIcon className="decision__chev" />
            </button>
          )}
        </div>
      </div>

      <div id={bodyId} className="decision__body" hidden={!open}>
        {open && wf.load === 'loading' && (
          <div className="decision__skeleton" aria-hidden="true"><span /><span /><span /></div>
        )}
        {open && wf.load === 'error' && !run && (
          <div className="banner banner--error" role="alert">
            <AlertIcon />
            <span className="banner__text">Couldn’t load the decision record. {wf.loadError}</span>
          </div>
        )}
        {open && wf.load === 'ready' && !run && (
          <p className="decision__none">No decision run has been recorded for {ticket.id} yet. One is created when the ticket is created or updated.</p>
        )}
        {open && run && (
          <>
            <p className="decision__legend">
              <span><span className="source source--model">Model</span> synthetic local classifier</span>
              <span><span className="source source--rules">Rules</span> evidence, risk route and reply template</span>
              <span><span className="source source--human">Human</span> your decision</span>
            </p>

            {wf.loadError && wf.load === 'ready' && (
              <div className="banner banner--warn" role="alert">
                <AlertIcon />
                <span className="banner__text">Couldn’t refresh the decision record. {wf.loadError} Showing the last loaded run.</span>
                <span className="banner__actions">
                  <button type="button" className="btn btn--line btn--sm" onClick={wf.retry} data-testid="workflow-retry">Retry</button>
                </span>
              </div>
            )}

            <Flow run={run} />
            <RunBody run={run} />

            <section className="verdict-box" aria-label="Human review">
              <h4 className="run__label"><span className="source source--human">Human</span> Review run #{run.sequence}</h4>
              {wf.notice && (
                <div className={`banner banner--${wf.notice.tone}`} role="alert">
                  <AlertIcon />
                  <span className="banner__text">{wf.notice.message}</span>
                  <span className="banner__actions">
                    <button type="button" className="icon-btn icon-btn--sm" onClick={wf.dismissNotice} aria-label="Dismiss message">
                      <CloseIcon size={14} />
                    </button>
                  </span>
                </div>
              )}
              {run.review.status === 'pending' ? (
                <>
                  <div className="form-field">
                    <div className="form-field__label-row">
                      <label htmlFor={noteId}>Note <span className="decision__muted">optional</span></label>
                      <span className="form-field__count" aria-hidden="true">{note.length} / {NOTE_LIMIT}</span>
                    </div>
                    <textarea
                      id={noteId}
                      data-testid="workflow-review-note"
                      rows={2}
                      maxLength={NOTE_LIMIT}
                      value={note}
                      placeholder="What did you verify?"
                      onChange={event => setNote(event.target.value)}
                    />
                  </div>
                  <div className="verdict-box__actions">
                    <button type="button" className="btn btn--ink" data-testid="workflow-review-approve" onClick={() => void decide('approved')} disabled={!canReview}>
                      {wf.reviewing === 'approved' ? <><Spinner /> Approving…</> : <><CheckIcon size={15} strokeWidth={2.4} /> Approve</>}
                    </button>
                    <button type="button" className="btn btn--danger-line" data-testid="workflow-review-reject" onClick={() => void decide('rejected')} disabled={!canReview}>
                      {wf.reviewing === 'rejected' ? <><Spinner /> Rejecting…</> : 'Reject'}
                    </button>
                  </div>
                  {runTasks.filter(task => task.kind === 'recheck' && task.status === 'open').map(task => (
                    <p key={task.id} className="verdict-box__fine">Your review replaces open recheck {task.id} with a handoff (approve) or an evidence review (reject) in {task.queue}.</p>
                  ))}
                  <p className="verdict-box__fine">Records your decision on this run only. Nothing is sent to the customer and no payment or account is changed.</p>
                </>
              ) : (
                <div className="verdict-box__result" ref={resultRef} tabIndex={-1} data-testid="workflow-review-result">
                  <p className="verdict-box__done">
                    <ReviewMark review={run.review} />
                    <span>{run.review.actor ?? 'Reviewer'}{run.review.at && <> · <time dateTime={run.review.at} title={exactWhen(run.review.at)}>{longWhen(run.review.at)}</time></>}</span>
                    {run.review.note && <q className="verdict-box__note">{run.review.note}</q>}
                  </p>
                  {runTasks.length > 0 && (
                    <>
                      <p className="verdict-box__created">Queued from this review</p>
                      <ul className="tasks tasks--inline">{runTasks.filter(task => task.kind !== 'recheck').map(task => <TaskItem key={task.id} task={task} inline />)}</ul>
                    </>
                  )}
                </div>
              )}
            </section>

            <section className="queue" aria-label="Internal tasks">
              <h4 className="run__label">Internal tasks <span className="activity__n">{openTasks.length} open · {tasks.length - openTasks.length} archived</span></h4>
              <Tasks tasks={tasks} />
            </section>

            <section className="counter" aria-label="Policy comparison">
              <div className="counter__head">
                <h4 className="run__label">What if · {policyName(WORKFLOW_SHADOW_POLICY)}</h4>
                <button
                  type="button"
                  className="btn btn--line btn--sm"
                  data-testid="workflow-simulate"
                  onClick={() => void wf.simulate(WORKFLOW_SHADOW_POLICY)}
                  disabled={wf.simulating || catchingUp}
                >
                  {wf.simulating ? <><Spinner /> Comparing…</> : wf.simulation ? 'Run again' : 'Compare policy'}
                </button>
              </div>
              {wf.simulation
                ? <Comparison simulation={wf.simulation} />
                : <p className="decision__muted">Replays this run under a shadow policy that sends every billing request to manual verification.</p>}
            </section>

            <section className="ledger-runs" aria-label="Decision history">
              <h4 className="run__label">History <span className="activity__n">{history.length}</span></h4>
              <ol className="runs" data-testid="workflow-history">
                {history.map(item => (
                  <li key={item.sequence}>
                    <details className="runs__item" data-testid={`workflow-run-${item.sequence}`}>
                      <summary>
                        <span className="runs__seq">#{item.sequence}</span>
                        <span className="runs__what">
                          <span className="runs__event">{eventName(item)}</span>
                          <span className="runs__meta">{stageName(item)} · v{item.ticketVersion} · {longWhen(item.at)}</span>
                        </span>
                        <span className="runs__marks">
                          <RiskMark risk={item.recommendation.risk} />
                          <ReviewMark review={item.review} />
                        </span>
                        <ChevronDownIcon className="runs__chev" />
                      </summary>
                      <div className="runs__body">
                        <p className="route__action">{item.recommendation.action}</p>
                        <p className="route__reason">{item.recommendation.reason}</p>
                        <dl className="route__facts">
                          <div><dt>Outcome</dt><dd>{OUTCOME_LABEL[item.recommendation.outcome]}</dd></div>
                          <div><dt>Model</dt><dd>{INTENT_LABEL[item.classification.intent] ?? item.classification.intent} · match {matchScore(item.classification.confidence)}/100</dd></div>
                          <div><dt>Queue</dt><dd>{item.recommendation.queue}</dd></div>
                          <div><dt>Policy</dt><dd>{policyName(item.policy)}</dd></div>
                        </dl>
                        {item.review.status !== 'pending' && (
                          <p className="runs__review">{item.review.actor ?? 'Reviewer'} {item.review.status}{item.review.at && <> {longWhen(item.review.at)}</>}{item.review.note && <>: “{item.review.note}”</>}</p>
                        )}
                        {item.sequence !== run.sequence && item.review.status === 'pending' && (
                          <p className="runs__review">Superseded by a newer run before review.</p>
                        )}
                        {tasks.some(task => task.sequence === item.sequence) && (
                          <ul className="tasks tasks--inline">
                            {tasks.filter(task => task.sequence === item.sequence).map(task => <TaskItem key={task.id} task={task} inline />)}
                          </ul>
                        )}
                      </div>
                    </details>
                  </li>
                ))}
              </ol>
            </section>
          </>
        )}
      </div>
    </section>
  );
}
