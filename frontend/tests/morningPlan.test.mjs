import test from 'node:test'
import assert from 'node:assert/strict'
import { buildMorningPlan, nextFreeWindow } from '../src/pages/morningPlan.ts'

const today = new Date('2026-11-18T09:00:00+01:00')
const iso = value => new Date(value).toISOString()
const task = (id, overrides = {}) => ({
  id, title: 'Aufgabe ' + id, priority: 'normal', status: 'todo',
  due_date: null, ...overrides,
})
const reminder = (id, due) => ({ id, title: 'Erinnerung ' + id, status: 'pending', due_at: iso(due) })
const event = (start, end, allDay = false) => ({
  id: 1, title: 'Termin', all_day: allDay,
  start_at: iso(start), end_at: iso(end),
})

test('overdue tasks get priority over unscheduled tasks', () => {
  const result = buildMorningPlan([
    task(1, { title: 'Später', priority: 'high' }),
    task(2, { title: 'Überfällig', due_date: iso('2026-11-17T11:00:00+01:00') }),
  ], [], [], today)
  assert.equal(result.task.id, 2)
  assert.equal(result.overdueTasks, 1)
  assert.equal(result.headline, 'Überfällig')
})

test('a soon appointment takes precedence over other work', () => {
  const result = buildMorningPlan([
    task(1, { title: 'Wichtig', priority: 'high' }),
  ], [], [event('2026-11-18T09:35:00+01:00', '2026-11-18T10:35:00+01:00')], today)
  assert.match(result.headline, /^Als Nächstes/)
  assert.match(result.detail, /45 Minuten/)
})

test('due reminders are prioritized if no near meeting', () => {
  const result = buildMorningPlan([task(1)], [
    reminder(1, '2026-11-18T08:30:00+01:00'),
  ], [], today)
  assert.match(result.headline, /^Erinnerung:/)
  assert.equal(result.overdueReminders, 1)
})

test('done tasks and cancelled reminders are excluded', () => {
  const result = buildMorningPlan([
    task(1, { status: 'done' }), task(2, { status: 'archived' }),
  ], [{ ...reminder(1, '2026-11-18T08:00:00+01:00'), status: 'cancelled' }], [], today)
  assert.equal(result.task, null)
  assert.equal(result.reminder, null)
  assert.equal(result.overdueTasks, 0)
})

test('find next free slot after current appointment', () => {
  const slot = nextFreeWindow([
    event('2026-11-18T09:00:00+01:00', '2026-11-18T10:00:00+01:00'),
  ], today)
  assert.equal(slot.start.getHours(), 10)
  assert.equal(slot.end.getHours(), 11)
})

test('a 20-minute gap is not advertised as 30 minutes', () => {
  const slot = nextFreeWindow([
    event('2026-11-18T09:20:00+01:00', '2026-11-18T11:00:00+01:00'),
  ], today)
  assert.equal(slot.start.getHours(), 11)
})

test('all-day events do not block all focus time', () => {
  const slot = nextFreeWindow([
    event('2026-11-18T00:00:00+01:00', '2026-11-19T00:00:00+01:00', true),
  ], today)
  assert.equal(slot.start.getHours(), 9)
})

test('after 21h no new focus window is proposed', () => {
  const slot = nextFreeWindow([], new Date('2026-11-18T21:30:00+01:00'))
  assert.equal(slot, null)
})

test('before 08:00 free time starts at 08:00, not later', () => {
  const slot = nextFreeWindow([], new Date('2026-11-18T07:58:00+01:00'))
  assert.equal(slot.start.getHours(), 8)
  assert.equal(slot.start.getMinutes(), 0)
})
