import { useCallback, useEffect, useRef, useState } from 'react';
import { api, ApiError } from './api';
import type { NewTicket, Ticket, TicketChange } from './types';

export type PendingKind = 'update' | 'delete';

export type MutationResult =
  | { ok: true; ticket?: Ticket }
  | { ok: false; reason: 'conflict' | 'stale' | 'gone' | 'error'; message: string; latest?: Ticket };

export type ReloadResult =
  | { kind: 'fresh'; ticket: Ticket }
  | { kind: 'gone' }
  | { kind: 'unavailable'; error: ApiError };

type LogEntry = { epoch: number; kind: 'upsert' | 'delete'; id: string };

const numericId = (id: string) => Number(id.replace(/\D/g, '')) || 0;
const byNewest = (a: Ticket, b: Ticket) => numericId(b.id) - numericId(a.id);

function upsert(list: Ticket[], ticket: Ticket): Ticket[] {
  const index = list.findIndex(item => item.id === ticket.id);
  if (index === -1) return [...list, ticket].sort(byNewest);
  if (list[index].version > ticket.version) return list;
  const next = list.slice();
  next[index] = ticket;
  return next;
}

function asApiError(error: unknown): ApiError {
  return error instanceof ApiError ? error : new ApiError(0, 'Something went wrong. Please try again.');
}

export function useTickets() {
  const [tickets, setTickets] = useState<Ticket[] | null>(null);
  const [loadError, setLoadError] = useState<ApiError | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [syncedAt, setSyncedAt] = useState<Date | null>(null);
  const [pending, setPending] = useState<Record<string, PendingKind>>({});

  const ticketsRef = useRef<Ticket[]>([]);
  const pendingRef = useRef<Record<string, PendingKind>>({});
  const epoch = useRef(0);
  const log = useRef<LogEntry[]>([]);
  const refreshSeq = useRef(0);

  useEffect(() => {
    ticketsRef.current = tickets ?? [];
  }, [tickets]);

  const commit = useCallback((updater: (list: Ticket[]) => Ticket[]) => {
    setTickets(current => {
      const next = updater(current ?? []);
      ticketsRef.current = next;
      return next;
    });
  }, []);

  const record = useCallback((kind: LogEntry['kind'], id: string) => {
    epoch.current += 1;
    log.current.push({ epoch: epoch.current, kind, id });
    if (log.current.length > 200) log.current.splice(0, log.current.length - 200);
  }, []);

  const applyTicket = useCallback((ticket: Ticket) => {
    record('upsert', ticket.id);
    commit(list => upsert(list, ticket));
  }, [commit, record]);

  const dropTicket = useCallback((id: string) => {
    record('delete', id);
    commit(list => list.filter(item => item.id !== id));
  }, [commit, record]);

  const setPendingFor = useCallback((id: string, kind: PendingKind | null) => {
    const next = { ...pendingRef.current };
    if (kind) next[id] = kind;
    else delete next[id];
    pendingRef.current = next;
    setPending(next);
  }, []);

  const refresh = useCallback(async (): Promise<ApiError | null> => {
    const seq = ++refreshSeq.current;
    const startEpoch = epoch.current;
    setRefreshing(true);
    try {
      const incoming = await api.list();
      if (seq !== refreshSeq.current) return null;
      const changedSince = log.current.filter(entry => entry.epoch > startEpoch);
      if (changedSince.length === 0) {
        commit(() => incoming.slice().sort(byNewest));
      } else {
        const deleted = new Set(changedSince.filter(e => e.kind === 'delete').map(e => e.id));
        const touched = new Set(changedSince.filter(e => e.kind === 'upsert').map(e => e.id));
        commit(local => {
          const localById = new Map(local.map(t => [t.id, t]));
          let merged = incoming.filter(t => !deleted.has(t.id)).map(t => {
            const mine = localById.get(t.id);
            return mine && mine.version > t.version ? mine : t;
          });
          for (const id of touched) {
            const mine = localById.get(id);
            if (mine && !merged.some(t => t.id === id)) merged = [...merged, mine];
          }
          return merged.sort(byNewest);
        });
      }
      setLoadError(null);
      setSyncedAt(new Date());
      return null;
    } catch (error) {
      const failure = asApiError(error);
      if (seq === refreshSeq.current) setLoadError(failure);
      return failure;
    } finally {
      if (seq === refreshSeq.current) setRefreshing(false);
    }
  }, [commit]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const reload = useCallback(async (id: string): Promise<ReloadResult> => {
    try {
      const latest = await api.get(id);
      applyTicket(latest);
      return { kind: 'fresh', ticket: latest };
    } catch (error) {
      const apiError = asApiError(error);
      if (apiError.isNotFound) {
        dropTicket(id);
        return { kind: 'gone' };
      }
      return { kind: 'unavailable', error: apiError };
    }
  }, [applyTicket, dropTicket]);

  const failure = useCallback(async (id: string, error: unknown, action: string): Promise<MutationResult> => {
    const apiError = asApiError(error);
    if (apiError.isConflict) {
      const latest = await reload(id);
      if (latest.kind === 'gone') {
        return { ok: false, reason: 'gone', message: `${id} was deleted in another session.` };
      }
      if (latest.kind === 'unavailable') {
        return {
          ok: false,
          reason: 'stale',
          message: `${id} changed in another session, so your ${action} wasn’t applied, and the latest version couldn’t be loaded: ${latest.error.message} Reload the ticket before making more changes.`,
        };
      }
      return {
        ok: false,
        reason: 'conflict',
        latest: latest.ticket,
        message: `${id} changed in another session, so your ${action} wasn’t applied. The latest version is now shown.`,
      };
    }
    if (apiError.isNotFound) {
      dropTicket(id);
      return { ok: false, reason: 'gone', message: `${id} no longer exists. It may have been deleted in another session.` };
    }
    return { ok: false, reason: 'error', message: `Couldn’t save your ${action}. ${apiError.message}` };
  }, [dropTicket, reload]);

  const update = useCallback(async (id: string, change: TicketChange, action: string): Promise<MutationResult> => {
    if (pendingRef.current[id]) return { ok: false, reason: 'error', message: 'Another change to this ticket is still saving.' };
    const current = ticketsRef.current.find(t => t.id === id);
    if (!current) return { ok: false, reason: 'gone', message: `${id} is no longer available.` };
    setPendingFor(id, 'update');
    try {
      const saved = await api.update(id, current.version, change);
      applyTicket(saved);
      return { ok: true, ticket: saved };
    } catch (error) {
      return await failure(id, error, action);
    } finally {
      setPendingFor(id, null);
    }
  }, [applyTicket, failure, setPendingFor]);

  const remove = useCallback(async (id: string): Promise<MutationResult> => {
    if (pendingRef.current[id]) return { ok: false, reason: 'error', message: 'This ticket is still saving. Try again in a moment.' };
    const current = ticketsRef.current.find(t => t.id === id);
    if (!current) return { ok: false, reason: 'gone', message: `${id} is no longer available.` };
    setPendingFor(id, 'delete');
    try {
      await api.remove(id, current.version);
      dropTicket(id);
      return { ok: true };
    } catch (error) {
      return await failure(id, error, 'deletion');
    } finally {
      setPendingFor(id, null);
    }
  }, [dropTicket, failure, setPendingFor]);

  const create = useCallback(async (fields: NewTicket): Promise<{ ok: true; ticket: Ticket } | { ok: false; message: string }> => {
    try {
      const ticket = await api.create(fields);
      applyTicket(ticket);
      return { ok: true, ticket };
    } catch (error) {
      return { ok: false, message: asApiError(error).message };
    }
  }, [applyTicket]);

  return { tickets, loadError, refreshing, syncedAt, pending, refresh, reload, update, remove, create };
}
