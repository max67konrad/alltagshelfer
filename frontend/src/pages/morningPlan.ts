import type { CalendarEvent, GlobalTask, Reminder } from '../types'

/** A transparent, deterministic action order. No AI guesses, no hidden data sharing. */
export type MorningPlan = {
  headline: string
  detail: string
  task: GlobalTask | null
  reminder: Reminder | null
  nextEvent: CalendarEvent | null
  overdueTasks: number
  overdueReminders: number
  dueToday: number
  freeWindow: { start: Date; end: Date } | null
}

const priorityRank = { high: 0, normal: 1, low: 2 } as const

function sameLocalDate(a: Date, b: Date): boolean {
  return a.getFullYear() === b.getFullYear() &&
    a.getMonth() === b.getMonth() && a.getDate() === b.getDate()
}

export function nextFreeWindow(
  events: CalendarEvent[],
  now: Date,
  minimumMinutes = 30,
): { start: Date; end: Date } | null {
  const start = new Date(now)
  start.setHours(Math.max(start.getHours(), 8), Math.ceil(start.getMinutes() / 15) * 15, 0, 0)
  if (start.getTime() < now.getTime()) start.setTime(Math.ceil(now.getTime() / 900000) * 900000)
  const limit = new Date(now)
  limit.setHours(21, 0, 0, 0)
  if (start >= limit) return null

  const busy = events.filter(event => !event.all_day)
    .map(event => ({ a: new Date(event.start_at).getTime(), b: new Date(event.end_at).getTime() }))
    .filter(e => e.b > start.getTime() && e.a < limit.getTime())
    .sort((a, b) => a.a - b.a)
  let cursor = start.getTime()
  const requiredMs = minimumMinutes * 60000
  const preferredMs = 60 * 60000
  for (const event of busy) {
    if (event.a - cursor >= requiredMs)
      return { start: new Date(cursor), end: new Date(Math.min(event.a, cursor + preferredMs)) }
    cursor = Math.max(cursor, event.b)
    if (cursor >= limit.getTime()) return null
  }
  return limit.getTime() - cursor >= requiredMs
    ? { start: new Date(cursor), end: new Date(Math.min(limit.getTime(), cursor + preferredMs)) }
    : null
}

export function buildMorningPlan(
  tasks: GlobalTask[],
  reminders: Reminder[],
  events: CalendarEvent[],
  now: Date,
): MorningPlan {
  const timestamp = now.getTime()
  const open = tasks.filter(t => t.status !== 'done' && t.status !== 'archived')
  const overdueTasks = open.filter(t => t.due_date && new Date(t.due_date).getTime() < timestamp).length
  const dueToday = open.filter(t => t.due_date && sameLocalDate(new Date(t.due_date), now)).length
  const pending = reminders.filter(r => r.status === 'pending')
  const overdueReminders = pending.filter(r => new Date(r.due_at).getTime() <= timestamp).length
  const ranked = [...open].sort((a, b) => {
    const aDue = a.due_date ? new Date(a.due_date).getTime() : Infinity
    const bDue = b.due_date ? new Date(b.due_date).getTime() : Infinity
    const aLate = aDue <= timestamp ? 0 : 1
    const bLate = bDue <= timestamp ? 0 : 1
    const aToday = a.due_date && sameLocalDate(new Date(a.due_date), now) ? 0 : 1
    const bToday = b.due_date && sameLocalDate(new Date(b.due_date), now) ? 0 : 1
    return aLate - bLate ||
      aToday - bToday ||
      Number(a.status !== 'doing') - Number(b.status !== 'doing') ||
      priorityRank[a.priority] - priorityRank[b.priority] ||
      aDue - bDue || a.id - b.id
  })
  const task = ranked[0] || null
  const reminder = [...pending].sort((a, b) =>
    new Date(a.due_at).getTime() - new Date(b.due_at).getTime())[0] || null
  const nextEvent = [...events].filter(event =>
    !event.all_day && new Date(event.end_at).getTime() > timestamp)
    .sort((a, b) => new Date(a.start_at).getTime() - new Date(b.start_at).getTime())[0] || null

  let headline = 'Ein guter Tag für einen klaren Start.'
  let detail = 'Noch keine dringenden Aufgaben. Lege deinen ersten Tagesfokus fest.'
  const appointmentSoon = nextEvent &&
    new Date(nextEvent.start_at).getTime() - timestamp <= 45 * 60_000

  if (appointmentSoon && nextEvent) {
    headline = 'Als Nächstes: ' + nextEvent.title
    detail = new Date(nextEvent.start_at).getTime() <= timestamp
      ? 'Dieser Termin läuft gerade. Prüfe die nächsten Schritte.'
      : 'Dieser Termin beginnt in weniger als 45 Minuten.'
  } else if (overdueReminders > 0 && reminder) {
    headline = 'Erinnerung: ' + reminder.title
    detail = overdueReminders + (overdueReminders === 1 ? ' fällige Erinnerung benötigt' : ' fällige Erinnerungen benötigen') + ' deine Aufmerksamkeit.'
  } else if (task) {
    headline = task.title
    detail = task.status === 'doing' ? 'Hier hast du schon angefangen – mach weiter.'
      : task.due_date && new Date(task.due_date).getTime() <= timestamp
        ? 'Diese Aufgabe ist überfällig. Am besten heute zuerst angehen.'
        : task.priority === 'high'
          ? 'Hohe Priorität: ein guter erster Schritt für heute.'
          : 'Ein konkreter nächster Schritt statt einer langen To-do-Liste.'
  } else if (reminder) {
    headline = 'Anstehend: ' + reminder.title
    detail = 'Keine offenen Aufgaben. Behalte diese Erinnerung im Blick.'
  } else if (nextEvent) {
    headline = 'Nächster Termin: ' + nextEvent.title
    detail = 'Bis dahin kannst du freie Zeit bewusst nutzen.'
  }

  return {
    headline, detail, task, reminder, nextEvent,
    overdueTasks, overdueReminders, dueToday,
    freeWindow: nextFreeWindow(events, now),
  }
}
