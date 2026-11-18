import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import {
  recordPerformance, getPerformanceSamples, recentPerformanceSummary, resetPerformanceSamples,
} from '../src/performanceMetrics.ts'

const read = path => readFileSync(new URL('../' + path, import.meta.url), 'utf8')

test('private timing metrics keep only area/duration/status and are bounded', () => {
  resetPerformanceSamples()
  for (let i = 0; i < 40; i++) recordPerformance('Kalender', 100, true, 220 + i)
  const samples = getPerformanceSamples()
  assert.equal(samples.length, 30)
  assert.deepEqual(Object.keys(samples[0]).sort(), ['area', 'at', 'durationMs', 'ok'])
  assert.equal(samples[0].durationMs, 159)
  resetPerformanceSamples()
})

test('invalid timings are rejected; aggregation uses last value and simple average', () => {
  resetPerformanceSamples()
  recordPerformance('Aufgaben', 500, true, 700)
  recordPerformance('Aufgaben', 500, false, 600)
  recordPerformance('Erinnerungen', 30, true, 75)
  recordPerformance('Kalender', 40, false, 39) // invalid, discarded
  const overview = recentPerformanceSummary(getPerformanceSamples())
  const tasks = overview.find(item => item.area === 'Aufgaben')
  assert.deepEqual(tasks, { area: 'Aufgaben', latestMs: 100, averageMs: 150, count: 2, ok: false })
  assert.equal(overview.length, 2)
  resetPerformanceSamples()
  assert.deepEqual(getPerformanceSamples(), [])
})

test('today renders independent API sections as each resolves, without external user-data cache', () => {
  const today = read('src/pages/TodayPage.tsx')
  assert.match(today, /type SectionStatus = 'pending' \| 'ok' \| 'error'/)
  assert.match(today, /getCalendarEvents\(start.toISOString\(\), end.toISOString\(\)\)[\s\S]*?setEvents\(value\)/)
  assert.match(today, /getTasks\('personal'\)[\s\S]*?setTasks\(value\)/)
  assert.match(today, /getReminders\(\)[\s\S]*?setReminders\(value\)/)
  assert.match(today, /sections\.calendar === 'pending'/)
  assert.match(today, /sections\.tasks === 'pending'/)
  assert.match(today, /sections\.reminders === 'pending'/)
  assert.match(today, /reloadQueued\.current = true/)
  assert.match(today, /if \(reloadQueued\.current\)/)
  assert.doesNotMatch(today, /setTasks\(\[\]\)/)
  assert.doesNotMatch(today, /setReminders\(\[\]\)/)
  assert.match(today, /sections\.tasks === 'ok' && sections\.reminders === 'ok'/)
})

test('news is deferred until near the viewport, so startup does not fetch it', () => {
  const today = read('src/pages/TodayPage.tsx')
  const deferred = read('src/components/DeferredNewsHighlights.tsx')
  assert.match(today, /<DeferredNewsHighlights \/>/)
  assert.match(deferred, /IntersectionObserver/)
  assert.match(deferred, /rootMargin: '240px 0px'/)
  assert.match(deferred, /lazy\(\(\) => import\('\.\/NewsHighlights'\)\)/)
  assert.match(deferred, /observer\.disconnect\(\)/)
})

test('optional route prefetch uses idle time and preserves existing app interactions', () => {
  const shell = read('src/layout/AppShell.tsx')
  assert.match(shell, /requestIdleCallback/)
  assert.match(shell, /cancelIdleCallback/)
  assert.match(shell, /document\.visibilityState === 'hidden'/)
  assert.match(shell, /<QuickCapture/)
  assert.match(shell, /<LiquidDock main=\{tabs\} secondary=\{extras\} \/>/)
})
