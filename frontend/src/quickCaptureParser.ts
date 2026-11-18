/** Offline, deterministic interpretation of short German quick-capture sentences.
 * This deliberately does not call AI or invent a clock time when none is supplied.
 * Inputs are suggestions only: users can edit the type, title and due time.
 */
export type CaptureMode = 'task' | 'reminder' | 'note'

export interface CaptureSuggestion {
  mode: CaptureMode
  title: string
  when: Date | null
  recognized: boolean
  dateWithoutTime: boolean
  inferredNextDay: boolean
}

const DAYS: Record<string, number> = {
  sonntag: 0, montag: 1, dienstag: 2, mittwoch: 3,
  donnerstag: 4, freitag: 5, samstag: 6,
}

const NOTE_CUE = /^(?:notiz|idee|gedanke)\b|^(?:merk(?:e)?\s+dir|notiere|schreib\s+auf)\b/i
const REMINDER_CUE = /\b(?:erinner(?:e)?(?:\s+mich)?|erinnerung|erinnern|denk(?:e)?\s+dran|denken|weck(?:e)?\s+mich)\b/i
const TASK_CUE = /\b(?:aufgabe|to-?do|muss|müssen|erledigen)\b|^\s*bis\s+/i
const DAY_CUE = /\b(?:heute|morgen|übermorgen)\b/i
const WEEKDAY_CUE = /\b(?:(?:am|bis|für|nächsten|kommenden|diesen|nächste|kommende|diese)\s+)?(montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonntag)\b/i
const NUMERIC_DATE = /\b(?:(?:am|bis|für)\s+)?(\d{1,2})\.(\d{1,2})\.(\d{2,4})?\b/i
const RELATIVE_DURATION = /\bin\s+(\d{1,3}|einer?|zwei|drei)\s*(minuten?|min\.?|stunden?|std\.?|h)\b/i
const HALF_HOUR = /\bin\s+(?:einer\s+)?halben?\s+stunde\b/i
const QUARTER_HOUR = /\bin\s+(?:einer\s+)?viertelstunde\b/i

function validLocalDate(year: number, month: number, day: number): Date | null {
  const value = new Date(year, month - 1, day)
  return value.getFullYear() === year && value.getMonth() === month - 1 &&
    value.getDate() === day ? value : null
}

function startOfLocalDay(date: Date): Date {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate())
}

function numericDuration(text: string): { milliseconds: number; fragment: string } | null {
  if (HALF_HOUR.test(text)) {
    const match = text.match(HALF_HOUR)!
    return { milliseconds: 30 * 60_000, fragment: match[0] }
  }
  if (QUARTER_HOUR.test(text)) {
    const match = text.match(QUARTER_HOUR)!
    return { milliseconds: 15 * 60_000, fragment: match[0] }
  }
  const match = text.match(RELATIVE_DURATION)
  if (!match) return null
  const numbers: Record<string, number> = { ein: 1, eine: 1, einer: 1, zwei: 2, drei: 3 }
  const quantity = numbers[match[1].toLowerCase()] ?? Number(match[1])
  const minutes = /^min/i.test(match[2]) ? quantity : quantity * 60
  return { milliseconds: minutes * 60_000, fragment: match[0] }
}

function clockTime(text: string): { hours: number; minutes: number; fragment: string } | null {
  const match = text.match(/\b(?:um\s+)?(2[0-3]|[01]?\d)[:.]([0-5]\d)\s*(?:uhr)?\b/i) ??
    text.match(/\b(?:um\s+)?(2[0-3]|[01]?\d)\s*uhr(?:\s*([0-5]?\d))?\b/i) ??
    text.match(/\bum\s+(2[0-3]|[01]?\d)\b/i)
  if (!match) return null
  return { hours: Number(match[1]), minutes: Number(match[2] ?? 0), fragment: match[0] }
}

function cleanTitle(source: string, mode: CaptureMode, fragments: string[], keepDate: boolean): string {
  let value = source
  for (const fragment of fragments) {
    if (fragment && !(keepDate && /(?:heute|morgen|übermorgen|montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonntag|\d{1,2}\.\d{1,2})/i.test(fragment))) {
      value = value.replace(fragment, ' ')
    }
  }
  value = value
    .replace(/^\s*(?:kannst\s+du\s+)?(?:bitte\s+)?(?:erinner(?:e)?\s+mich|erinnerung|denk(?:e)?\s+dran|weck(?:e)?\s+mich|notiz|idee|gedanke|merk(?:e)?\s+dir|notiere|schreib\s+auf|aufgabe|to-?do)\s*[:,-]?\s*/i, '')
    .replace(/\b(?:erinnern|denken)\s*[.!?]*$/i, '')
    .replace(/^\s*(?:bitte|daran|darauf|dass\s+ich|ans|an\s+(?:das|den|die|dem|der|mein|meine|meinen)|an)\b[\s,:-]*/i, '')
    .replace(/^\s*(?:bitte|daran|dass\s+ich|ans|an\s+(?:das|den|die|dem|der)|an)\b[\s,:-]*/i, '')
    .replace(/\s+/g, ' ')
    .replace(/^[\s:,.!;-]+|[\s:,.!;-]+$/g, '')
  if (mode === 'note') value = value.replace(/^\s*[:,-]+\s*/, '')
  return value || source.trim()
}

export function interpretQuickCapture(input: string, now: Date = new Date()): CaptureSuggestion {
  const source = input.trim()
  if (!source) return {
    mode: 'task', title: '', when: null, recognized: false,
    dateWithoutTime: false, inferredNextDay: false,
  }

  const note = NOTE_CUE.test(source)
  const task = TASK_CUE.test(source)
  const reminder = REMINDER_CUE.test(source)
  const duration = note ? null : numericDuration(source)
  const explicitDate = note ? null : source.match(NUMERIC_DATE)
  const day = note ? null : source.match(DAY_CUE)
  const weekday = note ? null : source.match(WEEKDAY_CUE)
  // Remove the numeric date before looking for a clock: "18.11." is a date, not 18:11.
  const withoutDate = explicitDate ? source.replace(explicitDate[0], ' ') : source
  const clock = note || duration ? null : clockTime(withoutDate)
  const mode: CaptureMode = note ? 'note' : task ? 'task' : (reminder || duration || clock) ? 'reminder' : 'task'
  const recognized = note || task || reminder || !!duration || !!clock
  const hasDate = !!explicitDate || !!day || !!weekday
  const hasTime = !!duration || !!clock
  let when: Date | null = null
  let inferredNextDay = false

  if (duration) {
    when = new Date(now.getTime() + duration.milliseconds)
  } else if (clock) {
    let date = startOfLocalDay(now)
    let valid = true
    if (explicitDate) {
      const d = Number(explicitDate[1])
      const m = Number(explicitDate[2])
      const providedYear = explicitDate[3]
      let year = providedYear ? Number(providedYear) : now.getFullYear()
      if (providedYear && providedYear.length === 2) year += 2000
      let selected = validLocalDate(year, m, d)
      if (selected && !providedYear && selected.getTime() < startOfLocalDay(now).getTime()) {
        year += 1
        selected = validLocalDate(year, m, d)
      }
      if (selected) date = selected
      else valid = false
    } else if (day) {
      const key = day[0].toLocaleLowerCase('de-DE')
      const days = key === 'heute' ? 0 : key === 'morgen' ? 1 : 2
      date.setDate(date.getDate() + days)
    } else if (weekday) {
      let days = (DAYS[weekday[1].toLocaleLowerCase('de-DE')] - date.getDay() + 7) % 7
      if (days === 0 && /^(?:nächsten|kommenden)/i.test(weekday[0])) days = 7
      date.setDate(date.getDate() + days)
    }
    if (valid) {
      const scheduled = new Date(date.getFullYear(), date.getMonth(), date.getDate(), clock.hours, clock.minutes)
      // Reject a nonexistent local time on a daylight-saving transition.
      if (scheduled.getHours() === clock.hours && scheduled.getMinutes() === clock.minutes) {
        if (!hasDate && scheduled.getTime() <= now.getTime()) {
          scheduled.setDate(scheduled.getDate() + 1)
          inferredNextDay = true
        }
        when = scheduled
      }
    }
  }

  const fragments = [duration?.fragment ?? '', clock?.fragment ?? '',
    explicitDate?.[0] ?? '', weekday?.[0] ?? '', day?.[0] ?? '']
  // With only "bis Freitag" and no time, keep that wording in a task title;
  // a due datetime must not silently assume e.g. 09:00 or 23:59.
  const keepDate = mode === 'task' && hasDate && !hasTime
  const title = cleanTitle(source, mode, fragments, keepDate)
  return {
    mode, title, when, recognized,
    dateWithoutTime: hasDate && !hasTime && mode !== 'note',
    inferredNextDay,
  }
}
