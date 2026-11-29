import { useCallback, useEffect, useRef, useState } from 'react';
import { api, ApiError } from './api';
import type { ReviewDecision, Simulation, Workflow } from './types';

export type WorkflowLoad = 'loading' | 'ready' | 'error' | 'gone';

export interface WorkflowNotice {
  tone: 'warn' | 'error';
  message: string;
}

const asApiError = (error: unknown) =>
  error instanceof ApiError ? error : new ApiError(0, 'Something went wrong. Please try again.');

/**
 * Decision workflow for one ticket. Mount it under a key of the ticket id so a switch never shows
 * another ticket's record; responses that arrive after a newer request or after unmount are dropped.
 */
export function useWorkflow(ticketId: string, ticketVersion: number, onTicketStale: () => void) {
  const [workflow, setWorkflow] = useState<Workflow | null>(null);
  const [load, setLoad] = useState<WorkflowLoad>('loading');
  const [loadError, setLoadError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [reviewing, setReviewing] = useState<ReviewDecision | null>(null);
  const [simulation, setSimulation] = useState<Simulation | null>(null);
  const [simulating, setSimulating] = useState(false);
  const [notice, setNotice] = useState<WorkflowNotice | null>(null);

  const alive = useRef(new AbortController());
  const fetchSeq = useRef(0);
  const staleRef = useRef(onTicketStale);
  staleRef.current = onTicketStale;

  useEffect(() => {
    const controller = new AbortController();
    alive.current = controller;
    return () => controller.abort();
  }, []);

  const accept = useCallback((next: Workflow) => {
    if (next.ticketId !== ticketId) return false;
    setWorkflow(next);
    setLoad('ready');
    setLoadError(null);
    return true;
  }, [ticketId]);

  const fetchWorkflow = useCallback(async () => {
    const seq = ++fetchSeq.current;
    setRefreshing(true);
    try {
      const next = await api.workflow(ticketId, alive.current.signal);
      if (seq !== fetchSeq.current || alive.current.signal.aborted) return;
      accept(next);
    } catch (error) {
      const apiError = asApiError(error);
      if (seq !== fetchSeq.current || apiError.isCancelled) return;
      if (apiError.isNotFound) {
        setLoad('gone');
        staleRef.current();
      } else {
        setLoadError(apiError.message);
        setLoad(current => (current === 'ready' ? current : 'error'));
      }
    } finally {
      if (seq === fetchSeq.current && !alive.current.signal.aborted) setRefreshing(false);
    }
  }, [accept, ticketId]);

  useEffect(() => {
    void fetchWorkflow();
  }, [fetchWorkflow, ticketVersion]);

  useEffect(() => {
    if (workflow && workflow.ticketVersion > ticketVersion) staleRef.current();
  }, [workflow, ticketVersion]);

  const conflict = useCallback((message: string) => {
    setNotice({ tone: 'warn', message });
    staleRef.current();
    void fetchWorkflow();
  }, [fetchWorkflow]);

  const review = useCallback(async (decision: ReviewDecision, note: string): Promise<Workflow | null> => {
    const run = workflow?.latest;
    if (!run || reviewing) return null;
    setReviewing(decision);
    setNotice(null);
    const word = decision === 'approved' ? 'approval' : 'rejection';
    try {
      const next = await api.review(
        ticketId,
        { ticketVersion: run.ticketVersion, sequence: run.sequence },
        decision,
        note.trim(),
        alive.current.signal,
      );
      fetchSeq.current += 1;
      setRefreshing(false);
      return accept(next) ? next : null;
    } catch (error) {
      const apiError = asApiError(error);
      if (apiError.isCancelled) return null;
      if (apiError.isConflict) {
        conflict(`The decision record for ${ticketId} changed in another session, so your ${word} wasn’t saved. The latest record is now shown.`);
      } else if (apiError.isNotFound) {
        setLoad('gone');
        staleRef.current();
      } else {
        setNotice({ tone: 'error', message: `Couldn’t save your ${word}. ${apiError.message}` });
      }
      return null;
    } finally {
      if (!alive.current.signal.aborted) setReviewing(null);
    }
  }, [accept, conflict, reviewing, ticketId, workflow]);

  const simulate = useCallback(async (policy: string) => {
    if (!workflow || simulating) return;
    setSimulating(true);
    setNotice(null);
    try {
      const result = await api.simulate(ticketId, workflow.ticketVersion, policy, alive.current.signal);
      if (result.ticketId === ticketId) setSimulation(result);
    } catch (error) {
      const apiError = asApiError(error);
      if (apiError.isCancelled) return;
      if (apiError.isConflict) {
        setSimulation(null);
        conflict(`${ticketId} changed in another session before the comparison ran. The latest record is now shown; run the comparison again.`);
      } else if (apiError.isNotFound) {
        setLoad('gone');
        staleRef.current();
      } else {
        setNotice({ tone: 'error', message: `Couldn’t run the comparison. ${apiError.message}` });
      }
    } finally {
      if (!alive.current.signal.aborted) setSimulating(false);
    }
  }, [conflict, simulating, ticketId, workflow]);

  const latest = workflow?.latest ?? null;
  const currentSimulation = simulation && latest
    && simulation.sequence === latest.sequence && simulation.ticketVersion === workflow?.ticketVersion
    ? simulation : null;

  return {
    workflow,
    load,
    loadError,
    refreshing,
    reviewing,
    simulating,
    simulation: currentSimulation,
    notice,
    dismissNotice: () => setNotice(null),
    retry: () => void fetchWorkflow(),
    review,
    simulate,
  };
}
