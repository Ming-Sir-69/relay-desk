import { initials } from '../format';
import { STATUSES, type Owner, type Status } from '../types';

const statusKey: Record<Status, string> = { Open: 'open', 'In progress': 'progress', Resolved: 'resolved' };
export const statusClass = (status: Status) => statusKey[status] ?? 'open';

const ownerKey: Record<Owner, string> = { 'Alex Morgan': 'a', 'Jamie Rivera': 'b' };

const ARCH = 'M3 22.5V10a7 7 0 0 1 14 0v12.5z';
const DOORWAY = 'M7.4 22.5v-9.6a2.6 2.6 0 0 1 5.2 0v9.6z';

/** A doorway whose light fills as the ticket moves through it: empty, half lit, closed out. */
export function DoorGlyph({ status, size = 20 }: { status: Status; size?: number }) {
  const kind = statusClass(status);
  return (
    <svg className={`door door--${kind}`} width={size} height={size * 1.2} viewBox="0 0 20 24" aria-hidden="true" focusable="false">
      <path className="door__solid" d={ARCH} />
      <path className="door__light" d={kind === 'resolved' ? DOORWAY : 'M3 22.5V13h14v9.5z'} />
      <path className="door__threshold" d="M3 13h14" />
      <path className="door__frame" d={ARCH} />
    </svg>
  );
}

export function StageMark({ status }: { status: Status }) {
  return (
    <span className={`stage stage--${statusClass(status)}`}>
      <DoorGlyph status={status} size={16} />
      <span className="stage__word">{status}</span>
    </span>
  );
}

export function OwnerStamp({ owner, size = 'sm' }: { owner: Owner | null; size?: 'xs' | 'sm' | 'md' }) {
  if (!owner) return <span className={`stamp stamp--${size} stamp--none`} title="Unassigned" aria-hidden="true" />;
  return (
    <span className={`stamp stamp--${size} stamp--${ownerKey[owner] ?? 'a'}`} title={owner} aria-hidden="true">
      {initials(owner)}
    </span>
  );
}

export function StageTrack({ status }: { status: Status }) {
  const reached = STATUSES.indexOf(status);
  return (
    <ol className="track" aria-label={`Stage: ${status}`}>
      {STATUSES.map((step, index) => {
        const state = index < reached ? 'done' : index === reached ? 'current' : 'todo';
        return (
          <li key={step} className={`track__step track__step--${state}`} aria-current={state === 'current' ? 'step' : undefined}>
            <DoorGlyph status={step} size={18} />
            <span className="track__label">{step}</span>
          </li>
        );
      })}
    </ol>
  );
}

export function Spinner({ label }: { label?: string }) {
  return <span className="spinner" role={label ? 'status' : undefined} aria-label={label} />;
}
