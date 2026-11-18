import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { isDockTap } from '../src/ui/liquid/dockTouch.ts'

const p = (x, y, time, id = 1) => ({x, y, time, id})
const read = path => readFileSync(new URL('../' + path, import.meta.url), 'utf8')

test('fast tap during momentum scroll activates the intended tab', () => {
  assert.equal(isDockTap(p(200, 900, 100), p(204, 904, 175)), true)
})

test('dragging the nav area never changes routes', () => {
  assert.equal(isDockTap(p(200, 900, 100), p(200, 927, 175)), false)
  assert.equal(isDockTap(p(200, 900, 100), p(225, 900, 175)), false)
})

test('slow touch, cancelled sequence, or touch-id mismatch is not a tap', () => {
  assert.equal(isDockTap(p(200, 900, 100), p(200, 900, 900)), false)
  assert.equal(isDockTap(p(200, 900, 100), p(200, 900, 170, 2)), false)
  assert.equal(isDockTap(p(200, 900, 100), p(200, 900, 90)), false)
})

test('tabs navigate on touchend without relying on iOS synthetic clicks', () => {
  const dock = read('src/ui/liquid/LiquidDock.tsx')
  assert.match(dock, /onTouchStart=\{onDockTouchStart\}/)
  assert.match(dock, /onTouchMove=\{onDockTouchMove\}/)
  assert.match(dock, /onTouchEnd=\{onDockTouchEnd\}/)
  assert.match(dock, /event\.cancelable\) event\.preventDefault\(\)/)
  assert.match(dock, /skipSyntheticClick/)
  assert.match(dock, /event\.pointerType === 'touch'\) return/)
})

test('GPU work is reduced while scrolling without losing immersive mode', () => {
  const gpu = read('src/ui/liquid/LiquidBackdrop.tsx')
  assert.match(gpu, /glassQuality = loadAppearance\(\)\.glass/)
  assert.match(gpu, /const isScrolling = time - lastScrollAt < 180/)
  assert.match(gpu, /isScrolling \? 1000 \/ 12/)
  assert.match(gpu, /document\.addEventListener\('scroll', onScroll, \{ capture: true, passive: true \}\)/)
  const loop = gpu.slice(gpu.indexOf('function render('), gpu.indexOf('function restart()'))
  assert.doesNotMatch(loop, /loadAppearance\(\)/)
  assert.doesNotMatch(loop, /canvas\.style\.display/)
})

test('mobile route transitions do not delay navigation, bundles are prefetched', () => {
  const motion = read('src/ui/liquid/LiquidPageMotion.tsx')
  const shell = read('src/layout/AppShell.tsx')
  assert.match(motion, /max-width: 760px/)
  for (const module of ['DailyAssistantPage', 'DailyCalendarPage', 'DailyTasksPage']) {
    assert.ok(shell.includes("import('../pages/" + module + "')"))
  }
})
