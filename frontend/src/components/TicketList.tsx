import { useRef, type KeyboardEvent } from 'react';
import type { ApiError } from '../api';
import { openedAt, shortWhen } from '../format';
import { CURRENT_USER, STATUSES, type StatusFilter, type Ticket, type View } from '../types';
import { DoorGlyph, OwnerStamp, Spinner, StageMark } from './Bits';
import { AlertIcon, ChevronDownIcon, PlusIcon, RefreshIcon, SearchIcon } from './Icons';

interface Props {
  tickets: Ticket[] | null;
  visible: Ticket[];
  view: View;
  onViewChange: (view: View) => void;
  statusFilter: StatusFilter;
  onStatusFilterChange: (status: StatusFilter) => void;
  query: string;
  onQueryChange: (query: string) => void;
  selectedId: string | null;
  onOpen: (id: string) => void;
  pending: Record<string, string>;
  loadError: ApiError | null;
  refreshing: boolean;
  syncedAt: Date | null;
  onRefresh: () => void;
  onClearFilters: () => void;
  onCreate: () => void;
}

const syncedFormat = new Intl.DateTimeFormat('en-US', { hour: 'numeric', minute: '2-digit' });

function Highlight({ text, query }: { text: string; query: string }) {
  const needle = query.trim().toLowerCase();
  if (!needle) return <>{text}</>;
  const haystack = text.toLowerCase();
  const parts: { text: string; hit: boolean }[] = [];
  let cursor = 0;
  for (let at = haystack.indexOf(needle); at !== -1; at = haystack.indexOf(needle, cursor)) {
    if (at > cursor) parts.push({ text: text.slice(cursor, at), hit: false });
    parts.push({ text: text.slice(at, at + needle.length), hit: true });
    cursor = at + needle.length;
  }
  if (cursor < text.length) parts.push({ text: text.slice(cursor), hit: false });
  return <>{parts.map((part, i) => (part.hit ? <mark key={i}>{part.text}</mark> : <span key={i}>{part.text}</span>))}</>;
}

export function TicketList(props: Props) {
  const { tickets, visible, view, statusFilter, query, selectedId, pending, loadError } = props;
  const listRef = useRef<HTMLUListElement>(null);
  const total = tickets?.length ?? 0;
  const mine = tickets?.filter(t => t.owner === CURRENT_USER).length ?? 0;
  const filtered = statusFilter !== 'all' || query.trim() !== '';

  function onRowKey(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    const keys: Record<string, number> = { ArrowDown: index + 1, ArrowUp: index - 1, Home: 0, End: visible.length - 1 };
    if (!(event.key in keys)) return;
    event.preventDefault();
    const target = Math.max(0, Math.min(visible.length - 1, keys[event.key]));
    listRef.current?.querySelectorAll<HTMLButtonElement>('.row')[target]?.focus();
  }

  return (
    <section className="ledger" aria-labelledby="inbox-title">
      <div className="ledger__head">
        <div className="ledger__title-row">
          <h1 id="inbox-title" className="ledger__title">Inbox</h1>
          <p className="ledger__meta" aria-live="polite">
            {tickets === null
              ? loadError ? 'Not loaded' : 'Loading…'
              : `${visible.length} of ${total}`}
            {props.syncedAt && <> · synced {syncedFormat.format(props.syncedAt)}</>}
          </p>
          <button
            type="button"
            className="icon-btn"
            onClick={props.onRefresh}
            disabled={props.refreshing}
            aria-label={props.refreshing ? 'Refreshing tickets' : 'Refresh tickets'}
            title="Refresh"
          >
            <RefreshIcon className={props.refreshing ? 'spin' : undefined} />
          </button>
        </div>

        <div className="tabs" role="group" aria-label="Ticket view">
          <button type="button" className="tabs__tab" aria-pressed={view === 'all'} onClick={() => props.onViewChange('all')}>
            All tickets <span className="tabs__n">{total}</span>
          </button>
          <button type="button" className="tabs__tab" aria-pressed={view === 'mine'} onClick={() => props.onViewChange('mine')}>
            Assigned to me <span className="tabs__n">{mine}</span>
          </button>
        </div>

        <div className="filters">
          <label className="search">
            <SearchIcon className="search__icon" />
            <span className="sr-only">Search tickets</span>
            <input
              type="search"
              data-testid="ticket-search"
              placeholder="Search tickets"
              title="Search by ID, subject, customer, message or owner"
              value={query}
              onChange={event => props.onQueryChange(event.target.value)}
              autoComplete="off"
              spellCheck={false}
            />
          </label>
          <label className="picker picker--filter">
            <span className="sr-only">Filter by status</span>
            <select
              data-testid="status-filter"
              value={statusFilter}
              onChange={event => props.onStatusFilterChange(event.target.value as StatusFilter)}
            >
              <option value="all">All statuses</option>
              {STATUSES.map(status => <option key={status} value={status}>{status}</option>)}
            </select>
            <ChevronDownIcon className="picker__chevron" />
          </label>
        </div>
      </div>

      <div className="ledger__body">
        {loadError && tickets !== null && (
          <div className="banner banner--warn" role="alert">
            <AlertIcon />
            <span>Couldn’t refresh. {loadError.message} Showing the last synced data.</span>
            <button type="button" className="link" onClick={props.onRefresh}>Retry</button>
          </div>
        )}

        {tickets === null && !loadError && (
          <ul className="skeleton" aria-hidden="true">
            {[0, 1, 2, 3].map(i => <li key={i}><span /><span /></li>)}
          </ul>
        )}

        {tickets === null && loadError && (
          <div className="empty" role="alert">
            <h2>Couldn’t load tickets</h2>
            <p>{loadError.message} Check that the Relay Desk server is running, then try again.</p>
            <button type="button" className="btn btn--line" onClick={props.onRefresh} disabled={props.refreshing}>
              {props.refreshing ? 'Trying…' : 'Try again'}
            </button>
          </div>
        )}

        {tickets !== null && visible.length === 0 && (
          <div className="empty">
            <DoorGlyph status="Open" size={34} />
            {total === 0 ? (
              <>
                <h2>No tickets yet</h2>
                <p>New requests will appear here.</p>
                <button type="button" className="btn btn--line" onClick={props.onCreate}><PlusIcon /> New ticket</button>
              </>
            ) : filtered ? (
              <>
                <h2>No matching tickets</h2>
                <p>
                  {query.trim() ? <>Nothing matches “{query.trim()}”</> : <>No tickets are {statusFilter === 'all' ? 'here' : statusFilter.toLowerCase()}</>}
                  {view === 'mine' ? ' in your assigned tickets.' : '.'}
                </p>
                <button type="button" className="btn btn--line" onClick={props.onClearFilters}>Clear search and filters</button>
              </>
            ) : (
              <>
                <h2>Nothing assigned to you</h2>
                <p>Tickets assigned to {CURRENT_USER} will show up here.</p>
                <button type="button" className="btn btn--line" onClick={() => props.onViewChange('all')}>View all tickets</button>
              </>
            )}
          </div>
        )}

        {visible.length > 0 && (
          <>
            <div className="ledger__cols" aria-hidden="true">
              <span>No.</span><span>Request</span><span>Owner</span><span>Stage</span>
            </div>
            <ul className="rows" ref={listRef} aria-label="Tickets">
              {visible.map((ticket, index) => (
                <li key={ticket.id}>
                  <button
                    type="button"
                    className={`row row--${ticket.status === 'Resolved' ? 'closed' : 'live'}`}
                    data-testid={`ticket-${ticket.id}`}
                    aria-current={ticket.id === selectedId ? 'true' : undefined}
                    onClick={() => props.onOpen(ticket.id)}
                    onKeyDown={event => onRowKey(event, index)}
                  >
                    <span className="row__door"><DoorGlyph status={ticket.status} size={22} /></span>
                    <span className="row__id"><Highlight text={ticket.id} query={query} />{pending[ticket.id] && <Spinner />}</span>
                    <span className="row__main">
                      <span className="row__title"><Highlight text={ticket.title} query={query} /></span>
                      <span className="row__sub">
                        <span className="row__customer"><Highlight text={ticket.customer} query={query} /></span>
                        <span className="row__excerpt">{ticket.message}</span>
                      </span>
                    </span>
                    <span className="row__owner">
                      <OwnerStamp owner={ticket.owner} />
                      <span className="row__owner-name">{ticket.owner ?? 'Unassigned'}</span>
                    </span>
                    <span className="row__stage"><StageMark status={ticket.status} /></span>
                    <span className="row__time">{shortWhen(openedAt(ticket))}</span>
                  </button>
                </li>
              ))}
            </ul>
          </>
        )}
      </div>
    </section>
  );
}
