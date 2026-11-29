import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react';
import { DoorGlyph, OwnerStamp } from './components/Bits';
import { CreateTicketDialog, DeleteTicketDialog } from './components/Dialogs';
import { AlertIcon, CheckIcon, PlusIcon } from './components/Icons';
import { TicketDetail, type DetailNotice, type SavingField } from './components/TicketDetail';
import { TicketList } from './components/TicketList';
import { useTickets, type MutationResult } from './useTickets';
import { CURRENT_USER, STATUSES, type NewTicket, type Owner, type Status, type StatusFilter, type Ticket, type View } from './types';

const MOBILE_QUERY = '(max-width: 899px)';
const SHOWCASE_TICKET = 'TK-1042';
const EMPTY_DRAFT: NewTicket = { title: '', customer: '', message: '' };

function useMediaQuery(query: string) {
  return useSyncExternalStore(
    notify => {
      const list = window.matchMedia(query);
      list.addEventListener('change', notify);
      return () => list.removeEventListener('change', notify);
    },
    () => window.matchMedia(query).matches,
  );
}

interface Toast {
  id: number;
  tone: 'success' | 'error';
  text: string;
}

function useToasts() {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const next = useRef(1);
  const dismiss = useCallback((id: number) => setToasts(list => list.filter(t => t.id !== id)), []);
  const push = useCallback((tone: Toast['tone'], text: string) => {
    const id = next.current++;
    setToasts(list => [...list.slice(-1), { id, tone, text }]);
    window.setTimeout(() => dismiss(id), tone === 'error' ? 7000 : 3600);
  }, [dismiss]);
  return { toasts, push, dismiss };
}

function matches(ticket: Ticket, view: View, status: StatusFilter, query: string) {
  if (view === 'mine' && ticket.owner !== CURRENT_USER) return false;
  if (status !== 'all' && ticket.status !== status) return false;
  const needle = query.trim().toLowerCase();
  if (!needle) return true;
  return [ticket.id, ticket.title, ticket.customer, ticket.message, ticket.owner ?? 'unassigned']
    .some(text => text.toLowerCase().includes(needle));
}

type DetailState = { relayDetail?: string } | null;

export function App() {
  const store = useTickets();
  const { tickets, pending } = store;
  const isMobile = useMediaQuery(MOBILE_QUERY);
  const { toasts, push, dismiss } = useToasts();

  const [view, setView] = useState<View>('all');
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('all');
  const [query, setQuery] = useState('');
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [hasChosen, setHasChosen] = useState(false);
  const [mobileDetail, setMobileDetail] = useState(false);
  const [createOpen, setCreateOpen] = useState(false);
  const [draft, setDraft] = useState<NewTicket>(EMPTY_DRAFT);
  const [deleteId, setDeleteId] = useState<string | null>(null);
  const [saving, setSaving] = useState<{ id: string; change: SavingField } | null>(null);
  const [justSaved, setJustSaved] = useState<{ id: string; field: 'status' | 'owner' } | null>(null);
  const [notices, setNotices] = useState<Record<string, DetailNotice>>({});
  const [reloadingId, setReloadingId] = useState<string | null>(null);
  const [decisionOpen, setDecisionOpen] = useState(false);

  const headingRef = useRef<HTMLHeadingElement>(null);
  const listScroll = useRef(0);
  const ticketsRef = useRef<Ticket[]>([]);
  ticketsRef.current = tickets ?? [];
  const savedTimer = useRef<number | undefined>(undefined);

  const visible = useMemo(
    () => (tickets ?? []).filter(t => matches(t, view, statusFilter, query)),
    [tickets, view, statusFilter, query],
  );
  const chosen = tickets?.find(t => t.id === selectedId) ?? null;
  const selected = chosen ?? (isMobile || !tickets ? null
    : (!hasChosen && tickets.find(t => t.id === SHOWCASE_TICKET)) || visible[0] || null);
  const activeId = selected?.id ?? null;
  const counts = useMemo(() => {
    const result: Record<Status, number> = { Open: 0, 'In progress': 0, Resolved: 0 };
    for (const t of tickets ?? []) result[t.status] += 1;
    return result;
  }, [tickets]);

  useEffect(() => {
    if ('scrollRestoration' in history) history.scrollRestoration = 'manual';
    if ((history.state as DetailState)?.relayDetail) history.replaceState(null, '');
    const onPop = (event: PopStateEvent) => {
      const id = (event.state as DetailState)?.relayDetail;
      if (id && ticketsRef.current.some(t => t.id === id)) {
        setSelectedId(id);
        setMobileDetail(true);
      } else {
        setMobileDetail(false);
      }
    };
    window.addEventListener('popstate', onPop);
    return () => window.removeEventListener('popstate', onPop);
  }, []);

  useEffect(() => {
    if (isMobile && mobileDetail && tickets && !chosen) setMobileDetail(false);
  }, [isMobile, mobileDetail, tickets, chosen]);

  const previousDetail = useRef(mobileDetail);
  useLayoutEffect(() => {
    const was = previousDetail.current;
    previousDetail.current = mobileDetail;
    if (!isMobile || was === mobileDetail) return;
    if (mobileDetail) {
      window.scrollTo(0, 0);
      headingRef.current?.focus({ preventScroll: true });
    } else {
      window.scrollTo(0, listScroll.current);
      const row = activeId ? document.querySelector<HTMLElement>(`[data-testid="ticket-${CSS.escape(activeId)}"]`) : null;
      row?.focus({ preventScroll: true });
    }
  }, [mobileDetail, isMobile, activeId]);

  useEffect(() => () => window.clearTimeout(savedTimer.current), []);

  const openTicket = useCallback((id: string) => {
    setSelectedId(id);
    setHasChosen(true);
    if (!isMobile) return;
    listScroll.current = window.scrollY;
    setMobileDetail(true);
    history.pushState({ relayDetail: id } satisfies DetailState, '');
  }, [isMobile]);

  const closeDetail = useCallback(() => {
    if ((history.state as DetailState)?.relayDetail) history.back();
    else setMobileDetail(false);
  }, []);

  const setNotice = useCallback((id: string, notice: DetailNotice | null) => {
    setNotices(current => {
      const next = { ...current };
      if (notice) next[id] = notice;
      else delete next[id];
      return next;
    });
  }, []);

  const reportFailure = useCallback((id: string, result: Extract<MutationResult, { ok: false }>) => {
    if (result.reason === 'gone') {
      setNotice(id, null);
      push('error', result.message);
    } else if (result.reason === 'conflict') {
      setNotice(id, { tone: 'warn', message: result.message });
    } else {
      setNotice(id, { tone: 'error', message: result.message, canReload: result.reason === 'stale' });
    }
  }, [push, setNotice]);

  async function changeField(ticket: Ticket, change: SavingField) {
    if (pending[ticket.id] || ticket[change.field] === change.value) return;
    window.clearTimeout(savedTimer.current);
    setJustSaved(null);
    setSaving({ id: ticket.id, change });
    setNotice(ticket.id, null);
    const result = change.field === 'status'
      ? await store.update(ticket.id, { status: change.value }, 'status change')
      : await store.update(ticket.id, { owner: change.value }, 'assignment');
    setSaving(null);
    if (!result.ok) {
      reportFailure(ticket.id, result);
      return;
    }
    setJustSaved({ id: ticket.id, field: change.field });
    savedTimer.current = window.setTimeout(() => setJustSaved(null), 2400);
    if (change.field === 'status') push('success', `${ticket.id} moved to ${change.value}`);
    else push('success', change.value ? `${ticket.id} assigned to ${change.value}` : `${ticket.id} is now unassigned`);
  }

  async function reloadTicket(id: string) {
    setReloadingId(id);
    const result = await store.reload(id);
    setReloadingId(null);
    if (result.kind === 'fresh') {
      setNotice(id, null);
      push('success', `Loaded the latest version of ${id}`);
    } else if (result.kind === 'gone') {
      setNotice(id, null);
      push('error', `${id} was deleted in another session.`);
    } else {
      setNotice(id, {
        tone: 'error',
        canReload: true,
        message: `Still couldn’t load the latest version of ${id}: ${result.error.message} Your earlier change wasn’t saved.`,
      });
    }
  }

  async function refreshAll() {
    const failure = await store.refresh();
    if (!failure) setNotices(current => Object.fromEntries(Object.entries(current).filter(([, n]) => !n.canReload)));
  }

  async function confirmDelete() {
    const id = deleteId;
    if (!id) return;
    const index = visible.findIndex(t => t.id === id);
    const neighbor = index === -1 ? undefined : (visible[index + 1] ?? visible[index - 1])?.id;
    const result = await store.remove(id);
    setDeleteId(null);
    if (!result.ok) {
      reportFailure(id, result);
      return;
    }
    setNotice(id, null);
    push('success', `${id} deleted`);
    if (activeId === id) {
      setHasChosen(true);
      if (isMobile) {
        setSelectedId(null);
        closeDetail();
      } else {
        setSelectedId(neighbor ?? null);
      }
    }
  }

  async function submitCreate(fields: NewTicket): Promise<string | null> {
    const result = await store.create(fields);
    if (!result.ok) return result.message;
    setCreateOpen(false);
    setDraft(EMPTY_DRAFT);
    if (view === 'mine') setView('all');
    if (statusFilter !== 'all' && statusFilter !== result.ticket.status) setStatusFilter('all');
    if (query && !matches(result.ticket, 'all', 'all', query)) setQuery('');
    openTicket(result.ticket.id);
    push('success', `${result.ticket.id} created`);
    return null;
  }

  function clearFilters() {
    setQuery('');
    setStatusFilter('all');
  }

  function changeView(next: View) {
    setView(next);
    if (isMobile && mobileDetail) closeDetail();
  }

  const deleteTarget = deleteId ? tickets?.find(t => t.id === deleteId) ?? null : null;
  const selectedSaving = saving && selected && saving.id === selected.id ? saving.change : null;

  const screen = isMobile ? (mobileDetail && selected ? 'detail' : 'list') : 'split';

  return (
    <div className="app" data-screen={screen}>
      <header className="mast">
        <div className="mast__brand">
          <span className="wordmark">Relay<span className="wordmark__desk">Desk</span></span>
          <img className="mast__maker" src="/brand/em-door.svg" alt="by Eric Mingle" width="30" height="22" />
          <span className="mast__team">Customer support</span>
        </div>
        {tickets && (
          <ul className="tally" aria-label="Workload">
            {STATUSES.map(status => (
              <li key={status} className="tally__item">
                <DoorGlyph status={status} size={14} />
                <strong>{counts[status]}</strong> <span>{status.toLowerCase()}</span>
              </li>
            ))}
          </ul>
        )}
        <div className="mast__actions">
          <button type="button" className="btn btn--ink btn--new" data-testid="new-ticket" onClick={() => setCreateOpen(true)}>
            <PlusIcon size={16} strokeWidth={2.2} /> <span>New ticket</span>
          </button>
          <span className="me" title={`Signed in as ${CURRENT_USER}`}>
            <OwnerStamp owner={CURRENT_USER} size="md" />
            <span className="me__name">{CURRENT_USER}</span>
          </span>
        </div>
      </header>

      <main className="desk">
        <div className="desk__ledger">
          <TicketList
            tickets={tickets}
            visible={visible}
            view={view}
            onViewChange={changeView}
            statusFilter={statusFilter}
            onStatusFilterChange={setStatusFilter}
            query={query}
            onQueryChange={setQuery}
            selectedId={activeId}
            onOpen={openTicket}
            pending={pending}
            loadError={store.loadError}
            refreshing={store.refreshing}
            syncedAt={store.syncedAt}
            onRefresh={() => void refreshAll()}
            onClearFilters={clearFilters}
            onCreate={() => setCreateOpen(true)}
          />
          <footer className="colophon">
            <span className="colophon__label">Designed &amp; built by</span>
            <img className="colophon__sign" src="/brand/em-eric-mingle.svg" alt="Eric Mingle" width="128" height="60" />
          </footer>
        </div>

        <section className="desk__docket" aria-label="Ticket details">
          {selected ? (
            <TicketDetail
              key={selected.id}
              ticket={selected}
              saving={selectedSaving}
              justSaved={justSaved?.id === selected.id ? justSaved.field : null}
              busy={Boolean(pending[selected.id])}
              deleting={pending[selected.id] === 'delete'}
              notice={notices[selected.id] ?? null}
              reloading={reloadingId === selected.id}
              hiddenByFilters={!visible.some(t => t.id === selected.id)}
              isMobile={isMobile}
              headingRef={headingRef}
              onStatusChange={status => void changeField(selected, { field: 'status', value: status })}
              onOwnerChange={(owner: Owner | null) => void changeField(selected, { field: 'owner', value: owner })}
              onDelete={() => setDeleteId(selected.id)}
              onBack={closeDetail}
              onReload={() => void reloadTicket(selected.id)}
              onDismissNotice={() => setNotice(selected.id, null)}
              decisionOpen={decisionOpen}
              onToggleDecision={() => setDecisionOpen(open => !open)}
              onTicketStale={() => void store.reload(selected.id)}
              onReviewed={message => push('success', message)}
            />
          ) : (
            <div className="empty empty--docket">
              <DoorGlyph status="Open" size={44} />
              {tickets === null ? (
                <h2>{store.loadError ? 'Tickets unavailable' : 'Loading…'}</h2>
              ) : (
                <>
                  <h2>{tickets.length ? 'Select a ticket' : 'Your inbox is empty'}</h2>
                  <p>{tickets.length ? 'Pick a request from the inbox to see the customer’s message, owner and history.' : 'Create a ticket to start tracking a customer request.'}</p>
                </>
              )}
            </div>
          )}
        </section>
      </main>

      <div className="toasts" role="status" aria-live="polite">
        {toasts.map(toast => (
          <div key={toast.id} className={`toast toast--${toast.tone}`}>
            {toast.tone === 'success' ? <CheckIcon size={15} strokeWidth={2.4} /> : <AlertIcon size={15} />}
            <span>{toast.text}</span>
            <button type="button" className="toast__close" onClick={() => dismiss(toast.id)} aria-label="Dismiss notification">×</button>
          </div>
        ))}
      </div>

      <CreateTicketDialog
        open={createOpen}
        draft={draft}
        onDraftChange={setDraft}
        onClose={() => setCreateOpen(false)}
        onSubmit={submitCreate}
      />
      <DeleteTicketDialog
        ticket={deleteTarget}
        deleting={deleteId ? pending[deleteId] === 'delete' : false}
        onCancel={() => setDeleteId(null)}
        onConfirm={() => void confirmDelete()}
      />
    </div>
  );
}
