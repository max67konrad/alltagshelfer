export function dayKey(date: Date): string {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
}
export function startOfDay(date: Date): Date { return new Date(date.getFullYear(), date.getMonth(), date.getDate()) }
export function addDays(date: Date, n: number): Date { const x = new Date(date); x.setDate(x.getDate() + n); return x }
export function displayDate(date: Date, opts: Intl.DateTimeFormatOptions = {weekday: 'long', day: 'numeric', month: 'long'}): string { return new Intl.DateTimeFormat('de-DE', opts).format(date) }
export function clock(iso: string): string { return new Intl.DateTimeFormat('de-DE', { hour: '2-digit', minute: '2-digit' }).format(new Date(iso)) }
export function shortDate(iso: string): string { return new Intl.DateTimeFormat('de-DE', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }).format(new Date(iso)) }
export function dateTimeInput(date: Date): string { const offset = date.getTimezoneOffset() * 60000; return new Date(date.getTime() - offset).toISOString().slice(0,16) }
export function errorMessage(err: unknown, fallback = 'Etwas hat nicht funktioniert.'): string { return err instanceof Error ? err.message : fallback }
export function isDue(iso: string | null): boolean { return !!iso && new Date(iso).getTime() < Date.now() }

/** Each press extends the newest due date. Overdue reminders resume from now. */
export function snoozedUntil(dueAt: string, minutes: number, now = Date.now()): string {
  const existing = new Date(dueAt).getTime()
  const base = Number.isFinite(existing) ? Math.max(existing, now) : now
  return new Date(base + minutes * 60_000).toISOString()
}
