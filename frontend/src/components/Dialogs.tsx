import { useEffect, useRef, useState, type FormEvent, type ReactNode, type RefObject } from 'react';
import { TEXT_LIMITS, type NewTicket, type Ticket } from '../types';
import { AlertIcon, CloseIcon, TrashIcon } from './Icons';

interface ModalProps {
  open: boolean;
  onDismiss: () => void;
  labelledBy: string;
  describedBy?: string;
  role?: 'dialog' | 'alertdialog';
  className?: string;
  initialFocus?: RefObject<HTMLElement | null>;
  children: ReactNode;
}

function Modal({ open, onDismiss, labelledBy, describedBy, role = 'dialog', className, initialFocus, children }: ModalProps) {
  const ref = useRef<HTMLDialogElement>(null);
  const dismiss = useRef(onDismiss);
  dismiss.current = onDismiss;

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) {
      dialog.showModal();
      initialFocus?.current?.focus();
    } else if (!open && dialog.open) {
      dialog.close();
    }
  }, [open, initialFocus]);

  return (
    <dialog
      ref={ref}
      className={`modal ${className ?? ''}`}
      role={role}
      aria-labelledby={labelledBy}
      aria-describedby={describedBy}
      onCancel={event => {
        event.preventDefault();
        dismiss.current();
      }}
      onClick={event => {
        if (event.target === ref.current) dismiss.current();
      }}
    >
      {open && <div className="modal__panel">{children}</div>}
    </dialog>
  );
}

type FieldName = keyof NewTicket;
const LABELS: Record<FieldName, string> = { title: 'Subject', customer: 'Customer name', message: 'Customer message' };

interface CreateProps {
  open: boolean;
  draft: NewTicket;
  onDraftChange: (draft: NewTicket) => void;
  onClose: () => void;
  onSubmit: (fields: NewTicket) => Promise<string | null>;
}

export function CreateTicketDialog({ open, draft, onDraftChange, onClose, onSubmit }: CreateProps) {
  const [submitting, setSubmitting] = useState(false);
  const [attempted, setAttempted] = useState(false);
  const [serverError, setServerError] = useState<string | null>(null);
  const titleRef = useRef<HTMLInputElement>(null);
  const inFlight = useRef(false);

  useEffect(() => {
    if (open) {
      setAttempted(false);
      setServerError(null);
    }
  }, [open]);

  const errors: Partial<Record<FieldName, string>> = {};
  for (const field of Object.keys(LABELS) as FieldName[]) {
    const value = draft[field].trim();
    if (!value) errors[field] = `Enter a ${LABELS[field].toLowerCase()}.`;
    else if (value.length > TEXT_LIMITS[field]) errors[field] = `Keep it under ${TEXT_LIMITS[field].toLocaleString('en-US')} characters.`;
  }
  const invalid = Object.keys(errors).length > 0;

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (inFlight.current) return;
    setAttempted(true);
    if (invalid) {
      const first = (Object.keys(LABELS) as FieldName[]).find(field => errors[field]);
      if (first) document.getElementById(`create-${first}`)?.focus();
      return;
    }
    inFlight.current = true;
    setSubmitting(true);
    setServerError(null);
    const failure = await onSubmit({ title: draft.title.trim(), customer: draft.customer.trim(), message: draft.message.trim() });
    inFlight.current = false;
    setSubmitting(false);
    if (failure) setServerError(failure);
  }

  const fieldError = (field: FieldName) => (attempted ? errors[field] : undefined);
  const describe = (field: FieldName) => (fieldError(field) ? `create-${field}-error` : undefined);

  return (
    <Modal
      open={open}
      onDismiss={() => { if (!inFlight.current) onClose(); }}
      labelledBy="create-heading"
      describedBy="create-description"
      className="modal--form"
      initialFocus={titleRef}
    >
      <form onSubmit={submit} noValidate>
        <header className="modal__head">
          <div>
            <h2 id="create-heading">New ticket</h2>
            <p id="create-description">Log a customer request. It starts as Open and unassigned.</p>
          </div>
          <button type="button" className="icon-btn" onClick={onClose} disabled={submitting} aria-label="Close">
            <CloseIcon />
          </button>
        </header>

        <div className="modal__body">
          {serverError && (
            <div className="banner banner--error" role="alert">
              <AlertIcon />
              <span>Couldn’t create the ticket. {serverError} Your draft is kept.</span>
            </div>
          )}

          <div className="form-field">
            <label htmlFor="create-title">{LABELS.title}</label>
            <input
              id="create-title"
              ref={titleRef}
              data-testid="create-title"
              value={draft.title}
              maxLength={TEXT_LIMITS.title}
              placeholder="e.g. Refund not received after cancellation"
              aria-invalid={fieldError('title') ? true : undefined}
              aria-describedby={describe('title')}
              onChange={event => onDraftChange({ ...draft, title: event.target.value })}
            />
            {fieldError('title') && <p className="form-field__error" id="create-title-error">{fieldError('title')}</p>}
          </div>

          <div className="form-field">
            <label htmlFor="create-customer">{LABELS.customer}</label>
            <input
              id="create-customer"
              data-testid="create-customer"
              value={draft.customer}
              maxLength={TEXT_LIMITS.customer}
              placeholder="e.g. Priya Raman"
              autoComplete="off"
              aria-invalid={fieldError('customer') ? true : undefined}
              aria-describedby={describe('customer')}
              onChange={event => onDraftChange({ ...draft, customer: event.target.value })}
            />
            {fieldError('customer') && <p className="form-field__error" id="create-customer-error">{fieldError('customer')}</p>}
          </div>

          <div className="form-field">
            <div className="form-field__label-row">
              <label htmlFor="create-message">{LABELS.message}</label>
              <span className="form-field__count" aria-hidden="true">
                {draft.message.length.toLocaleString('en-US')} / {TEXT_LIMITS.message.toLocaleString('en-US')}
              </span>
            </div>
            <textarea
              id="create-message"
              data-testid="create-message"
              value={draft.message}
              maxLength={TEXT_LIMITS.message}
              rows={6}
              placeholder="Paste or summarise what the customer asked for."
              aria-invalid={fieldError('message') ? true : undefined}
              aria-describedby={describe('message')}
              onChange={event => onDraftChange({ ...draft, message: event.target.value })}
            />
            {fieldError('message') && <p className="form-field__error" id="create-message-error">{fieldError('message')}</p>}
          </div>
        </div>

        <footer className="modal__foot">
          <button type="button" className="btn btn--line" onClick={onClose} disabled={submitting}>Cancel</button>
          <button type="submit" className="btn btn--ink" data-testid="create-submit" disabled={submitting} aria-disabled={submitting}>
            {submitting ? 'Creating…' : 'Create ticket'}
          </button>
        </footer>
      </form>
    </Modal>
  );
}

interface DeleteProps {
  ticket: Ticket | null;
  deleting: boolean;
  onCancel: () => void;
  onConfirm: () => void;
}

export function DeleteTicketDialog({ ticket, deleting, onCancel, onConfirm }: DeleteProps) {
  const cancelRef = useRef<HTMLButtonElement>(null);
  const subject = ticket;

  return (
    <Modal
      open={ticket !== null}
      onDismiss={() => { if (!deleting) onCancel(); }}
      labelledBy="delete-heading"
      describedBy="delete-description"
      role="alertdialog"
      className="modal--confirm"
      initialFocus={cancelRef}
    >
      {subject && (
        <>
          <div className="modal__body confirm">
            <span className="confirm__icon" aria-hidden="true"><TrashIcon size={20} /></span>
            <div>
              <h2 id="delete-heading">Delete {subject.id}?</h2>
              <p id="delete-description">
                “{subject.title}” from {subject.customer} and its {subject.activity.length}{' '}
                {subject.activity.length === 1 ? 'activity entry' : 'activity entries'} will be permanently removed.
                This can’t be undone.
              </p>
            </div>
          </div>
          <footer className="modal__foot">
            <button type="button" ref={cancelRef} className="btn btn--line" data-testid="delete-cancel" onClick={onCancel} disabled={deleting}>
              Keep ticket
            </button>
            <button type="button" className="btn btn--danger" data-testid="delete-confirm" onClick={onConfirm} disabled={deleting}>
              {deleting ? 'Deleting…' : 'Delete ticket'}
            </button>
          </footer>
        </>
      )}
    </Modal>
  );
}
