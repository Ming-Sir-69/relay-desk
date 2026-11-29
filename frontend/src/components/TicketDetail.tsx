import type { Ref } from 'react';
import { exactWhen, longWhen, openedAt, relativeWhen, updatedAt } from '../format';
import { CURRENT_USER, OWNERS, STATUSES, type Owner, type Status, type Ticket } from '../types';
import { DoorGlyph, OwnerStamp, Spinner, StageTrack, statusClass } from './Bits';
import { DecisionRecord } from './DecisionRecord';
import { AlertIcon, ArrowLeftIcon, CheckIcon, ChevronDownIcon, CloseIcon, RefreshIcon, TrashIcon } from './Icons';

export interface DetailNotice {
  tone: 'error' | 'warn' | 'info';
  message: string;
  canReload?: boolean;
}

export type SavingField = { field: 'status'; value: Status } | { field: 'owner'; value: Owner | null };

interface Props {
  ticket: Ticket;
  saving: SavingField | null;
  justSaved: 'status' | 'owner' | null;
  busy: boolean;
  deleting: boolean;
  notice: DetailNotice | null;
  reloading: boolean;
  hiddenByFilters: boolean;
  isMobile: boolean;
  headingRef: Ref<HTMLHeadingElement>;
  onStatusChange: (status: Status) => void;
  onOwnerChange: (owner: Owner | null) => void;
  onDelete: () => void;
  onBack: () => void;
  onReload: () => void;
  onDismissNotice: () => void;
  decisionOpen: boolean;
  onToggleDecision: () => void;
  onTicketStale: () => void;
  onReviewed: (message: string) => void;
}

function eventMark(label: string) {
  const status = /^Status changed to (.+)$/.exec(label)?.[1];
  if (status && (STATUSES as readonly string[]).includes(status)) return <DoorGlyph status={status as Status} size={12} />;
  const owner = /^Assigned to (.+)$/.exec(label)?.[1];
  if (owner && (OWNERS as readonly string[]).includes(owner)) return <OwnerStamp owner={owner as Owner} size="xs" />;
  if (/^Unassigned/.test(label)) return <OwnerStamp owner={null} size="xs" />;
  return <span className="log__dot" />;
}

function FieldState({ saving, saved }: { saving: boolean; saved: boolean }) {
  if (saving) return <span className="field__state"><Spinner /> Saving</span>;
  if (saved) return <span className="field__state field__state--ok"><CheckIcon size={13} strokeWidth={2.4} /> Saved</span>;
  return null;
}

export function TicketDetail(props: Props) {
  const { ticket, saving, busy, notice, isMobile } = props;
  const status = saving?.field === 'status' ? saving.value : ticket.status;
  const owner = saving?.field === 'owner' ? saving.value : ticket.owner;
  const opened = openedAt(ticket);
  const updated = updatedAt(ticket);

  const deleteButton = (
    <button
      type="button"
      className={isMobile ? 'btn btn--danger-line btn--wide' : 'btn btn--danger-text'}
      data-testid="delete-ticket"
      onClick={props.onDelete}
      disabled={busy}
    >
      <TrashIcon /> {props.deleting ? 'Deleting…' : isMobile ? 'Delete ticket' : 'Delete'}
    </button>
  );

  return (
    <article className={`docket${props.decisionOpen ? ' docket--deciding' : ''}`} aria-labelledby="detail-title" aria-busy={busy || undefined}>
      {isMobile ? (
        <div className="docket__bar">
          <button type="button" className="back" data-testid="mobile-back" onClick={props.onBack}>
            <ArrowLeftIcon /> Inbox
          </button>
          <span className="docket__bar-id">{ticket.id}</span>
        </div>
      ) : (
        <div className="docket__bar">
          <span className="docket__no">{ticket.id}</span>
          {opened && <span className="docket__opened" title={exactWhen(opened)}>Opened {longWhen(opened)}</span>}
          <span className="docket__spacer" />
          {deleteButton}
        </div>
      )}

      <header className="docket__head">
        {isMobile && opened && <p className="docket__opened" title={exactWhen(opened)}>Opened {longWhen(opened)}</p>}
        <h2 id="detail-title" className="docket__title" tabIndex={-1} ref={props.headingRef}>{ticket.title}</h2>
        <StageTrack status={ticket.status} />
      </header>

      <section className="routing" aria-label="Routing">
        <div className="field">
          <div className="field__label">
            <label htmlFor="ticket-status">Status</label>
            <FieldState saving={saving?.field === 'status'} saved={props.justSaved === 'status'} />
          </div>
          <div className={`picker picker--status picker--${statusClass(status)}`} data-busy={busy || undefined}>
            <span className="picker__lead"><DoorGlyph status={status} size={16} /></span>
            <select
              id="ticket-status"
              data-testid="ticket-status"
              value={status}
              onChange={event => props.onStatusChange(event.target.value as Status)}
            >
              {STATUSES.map(option => <option key={option} value={option}>{option}</option>)}
            </select>
            <ChevronDownIcon className="picker__chevron" />
          </div>
        </div>

        <div className="field">
          <div className="field__label">
            <label htmlFor="ticket-owner">Owner</label>
            <FieldState saving={saving?.field === 'owner'} saved={props.justSaved === 'owner'} />
          </div>
          <div className={`picker picker--owner${owner ? '' : ' picker--empty'}`} data-busy={busy || undefined}>
            <span className="picker__lead"><OwnerStamp owner={owner} size="xs" /></span>
            <select
              id="ticket-owner"
              data-testid="ticket-owner"
              value={owner ?? ''}
              onChange={event => props.onOwnerChange((event.target.value || null) as Owner | null)}
            >
              {OWNERS.map(option => <option key={option} value={option}>{option}</option>)}
              <option value="">Unassigned</option>
            </select>
            <ChevronDownIcon className="picker__chevron" />
          </div>
          {owner !== CURRENT_USER && (
            <button type="button" className="link field__shortcut" onClick={() => props.onOwnerChange(CURRENT_USER)} disabled={busy}>
              Assign to me
            </button>
          )}
        </div>

        {notice && (
          <div className={`banner banner--${notice.tone}`} role="alert">
            <AlertIcon />
            <span className="banner__text">{notice.message}</span>
            <span className="banner__actions">
              {notice.canReload && (
                <button type="button" className="btn btn--line btn--sm" onClick={props.onReload} disabled={props.reloading}>
                  <RefreshIcon className={props.reloading ? 'spin' : undefined} /> {props.reloading ? 'Reloading…' : 'Reload ticket'}
                </button>
              )}
              <button type="button" className="icon-btn icon-btn--sm" onClick={props.onDismissNotice} aria-label="Dismiss message">
                <CloseIcon size={14} />
              </button>
            </span>
          </div>
        )}

        {props.hiddenByFilters && !notice && (
          <p className="hint" role="status">Hidden by the current list filters. It stays open here until you pick another ticket.</p>
        )}

        {!isMobile && (
          <dl className="facts">
            <div><dt>Customer</dt><dd>{ticket.customer}</dd></div>
            {updated && <div><dt>Last activity</dt><dd title={exactWhen(updated)}>{relativeWhen(updated)}</dd></div>}
          </dl>
        )}
      </section>

      <section className="letter" aria-labelledby="letter-from">
        <p className="letter__from" id="letter-from">
          <span className="letter__name">{ticket.customer}</span>
          <span className="letter__when">wrote{opened && <> · {longWhen(opened)}</>}</span>
        </p>
        <blockquote className="letter__body">{ticket.message}</blockquote>
      </section>

      <DecisionRecord
        ticket={ticket}
        open={props.decisionOpen}
        onToggle={props.onToggleDecision}
        onTicketStale={props.onTicketStale}
        onReviewed={props.onReviewed}
      />

      <section className="activity" aria-labelledby="activity-title">
        <h3 id="activity-title" className="activity__title">
          Activity <span className="activity__n">{ticket.activity.length}</span>
        </h3>
        {ticket.activity.length === 0 ? (
          <p className="hint">No activity recorded yet.</p>
        ) : (
          <ol className="log">
            {ticket.activity.map((event, index) => (
              <li key={`${event.at}-${index}`} className="log__item">
                <time className="log__time" dateTime={event.at} title={exactWhen(event.at)}>{longWhen(event.at)}</time>
                <span className="log__mark" aria-hidden="true">{eventMark(event.label)}</span>
                <span className="log__text">{event.label}</span>
              </li>
            ))}
          </ol>
        )}
      </section>

      {isMobile && <div className="docket__foot">{deleteButton}</div>}
    </article>
  );
}
