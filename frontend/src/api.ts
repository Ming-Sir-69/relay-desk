import type { NewTicket, ReviewDecision, Simulation, Ticket, TicketChange, Workflow } from './types';

const BASE = '/api/tickets';
const TIMEOUT_MS = 15_000;

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }

  get isConflict() {
    return this.status === 409;
  }

  get isNotFound() {
    return this.status === 404;
  }

  get isNetwork() {
    return this.status === 0;
  }

  get isCancelled() {
    return this.status === -1;
  }
}

async function request<T>(path: string, init: RequestInit = {}, outer?: AbortSignal): Promise<T> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), TIMEOUT_MS);
  const forward = () => controller.abort();
  outer?.addEventListener('abort', forward);
  let response: Response;
  try {
    response = await fetch(path, {
      ...init,
      headers: init.body ? { 'Content-Type': 'application/json', ...init.headers } : init.headers,
      signal: controller.signal,
      cache: 'no-store',
    });
  } catch {
    if (outer?.aborted) throw new ApiError(-1, 'Request cancelled.');
    throw new ApiError(0, controller.signal.aborted
      ? 'The server took too long to respond.'
      : 'Couldn’t reach the Relay Desk server.');
  } finally {
    window.clearTimeout(timer);
    outer?.removeEventListener('abort', forward);
  }

  if (response.status === 204) return undefined as T;

  let payload: unknown = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }

  if (!response.ok) {
    const message = payload && typeof payload === 'object' && 'error' in payload && typeof payload.error === 'string'
      ? payload.error
      : `Request failed with status ${response.status}.`;
    throw new ApiError(response.status, message);
  }
  if (payload === null) throw new ApiError(response.status, 'The server returned an unreadable response.');
  return payload as T;
}

const ticketPath = (id: string) => `${BASE}/${encodeURIComponent(id)}`;

export const api = {
  async list(): Promise<Ticket[]> {
    return (await request<{ tickets: Ticket[] }>(BASE)).tickets;
  },
  async get(id: string): Promise<Ticket> {
    return (await request<{ ticket: Ticket }>(ticketPath(id))).ticket;
  },
  async create(fields: NewTicket): Promise<Ticket> {
    return (await request<{ ticket: Ticket }>(BASE, { method: 'POST', body: JSON.stringify(fields) })).ticket;
  },
  async update(id: string, version: number, change: TicketChange): Promise<Ticket> {
    return (await request<{ ticket: Ticket }>(ticketPath(id), {
      method: 'PATCH',
      body: JSON.stringify({ version, ...change }),
    })).ticket;
  },
  async remove(id: string, version: number): Promise<void> {
    await request<void>(`${ticketPath(id)}?version=${encodeURIComponent(version)}`, { method: 'DELETE' });
  },
  async workflow(id: string, signal?: AbortSignal): Promise<Workflow> {
    return (await request<{ workflow: Workflow }>(`${ticketPath(id)}/workflow`, {}, signal)).workflow;
  },
  async review(
    id: string,
    target: { ticketVersion: number; sequence: number },
    decision: ReviewDecision,
    note: string,
    signal?: AbortSignal,
  ): Promise<Workflow> {
    return (await request<{ workflow: Workflow }>(`${ticketPath(id)}/workflow/review`, {
      method: 'POST',
      body: JSON.stringify({ ...target, decision, note }),
    }, signal)).workflow;
  },
  async simulate(id: string, ticketVersion: number, policy: string, signal?: AbortSignal): Promise<Simulation> {
    return (await request<{ simulation: Simulation }>(`${ticketPath(id)}/workflow/simulate`, {
      method: 'POST',
      body: JSON.stringify({ ticketVersion, policy }),
    }, signal)).simulation;
  },
};
