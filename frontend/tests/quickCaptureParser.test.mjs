import test from 'node:test'
import assert from 'node:assert/strict'
import { interpretQuickCapture } from '../src/quickCaptureParser.ts'

const now = new Date(2026, 10, 18, 14, 30)

test('reminder with explicit future date and clock', () => {
  const result = interpretQuickCapture('Erinnere mich morgen um 17 Uhr ans Backup', now)
  assert.equal(result.mode, 'reminder')
  assert.equal(result.title, 'Backup')
  assert.equal(result.when?.getHours(), 17)
  assert.equal(result.when?.getDate(), 19)
})

test('task without exact time remains unscheduled', () => {
  const result = interpretQuickCapture('Bis Freitag das Berichtsheft fertig machen', now)
  assert.equal(result.mode, 'task')
  assert.equal(result.when, null)
  assert.equal(result.dateWithoutTime, true)
  assert.match(result.title, /Freitag/)
})

test('note does not mistake date in content for a reminder', () => {
  const result = interpretQuickCapture('Idee: morgen ein DNS Dashboard bauen', now)
  assert.equal(result.mode, 'note')
  assert.equal(result.when, null)
  assert.match(result.title, /DNS Dashboard/)
})

test('relative time is measured from the supplied now', () => {
  const result = interpretQuickCapture('In 15 Minuten an den Termin erinnern', now)
  assert.equal(result.mode, 'reminder')
  assert.equal(result.when?.getTime(), now.getTime() + 15 * 60_000)
})

test('no time is invented for a dated reminder', () => {
  const result = interpretQuickCapture('Erinnere mich morgen an den Einkauf', now)
  assert.equal(result.mode, 'reminder')
  assert.equal(result.when, null)
  assert.equal(result.dateWithoutTime, true)
})

test('passed bare clock time is proposed for tomorrow, not earlier today', () => {
  const result = interpretQuickCapture('Erinnere mich um 12 Uhr ans Backup', now)
  assert.equal(result.inferredNextDay, true)
  assert.equal(result.when?.getDate(), 19)
})

test('invalid calendar date is never silently normalized', () => {
  const result = interpretQuickCapture('Erinnere mich am 31.02.2027 um 19 Uhr ans Backup', now)
  assert.equal(result.when, null)
})

test('empty input returns no recognized suggestion', () => {
  const result = interpretQuickCapture('', now)
  assert.equal(result.recognized, false)
  assert.equal(result.title, '')
})
