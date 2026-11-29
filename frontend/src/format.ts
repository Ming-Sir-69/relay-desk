import type { Ticket } from './types';

const time = new Intl.DateTimeFormat('en-US', { hour: 'numeric', minute: '2-digit' });
const monthDay = new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric' });
const monthDayYear = new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
const full = new Intl.DateTimeFormat('en-US', { dateStyle: 'full', timeStyle: 'short' });

function parse(iso: string): Date | null {
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? null : date;
}

function dayDelta(date: Date, now: Date) {
  const start = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
  return Math.round((start(now) - start(date)) / 86_400_000);
}

function dayLabel(date: Date, now: Date) {
  const delta = dayDelta(date, now);
  if (delta === 0) return 'Today';
  if (delta === 1) return 'Yesterday';
  return date.getFullYear() === now.getFullYear() ? monthDay.format(date) : monthDayYear.format(date);
}

export function shortWhen(iso: string | undefined, now = new Date()): string {
  const date = iso ? parse(iso) : null;
  if (!date) return '';
  return dayDelta(date, now) === 0 ? time.format(date) : dayLabel(date, now);
}

export function longWhen(iso: string, now = new Date()): string {
  const date = parse(iso);
  if (!date) return iso;
  return `${dayLabel(date, now)} at ${time.format(date)}`;
}

export function exactWhen(iso: string): string {
  const date = parse(iso);
  return date ? full.format(date) : iso;
}

export function relativeWhen(iso: string | undefined, now = new Date()): string {
  if (!iso) return '';
  const date = parse(iso);
  if (!date) return '';
  const minutes = Math.round((now.getTime() - date.getTime()) / 60_000);
  if (minutes < 1) return 'just now';
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours} hr ago`;
  return longWhen(iso, now);
}

export const openedAt = (ticket: Ticket) => ticket.activity[ticket.activity.length - 1]?.at;
export const updatedAt = (ticket: Ticket) => ticket.activity[0]?.at;

export function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return '?';
  const letters = parts.length === 1 ? parts[0].slice(0, 2) : parts[0][0] + parts[parts.length - 1][0];
  return Array.from(letters).slice(0, 2).join('').toUpperCase();
}

export function hue(name: string): number {
  let hash = 0;
  for (const char of name) hash = (hash * 31 + char.codePointAt(0)!) % 360;
  return hash;
}
