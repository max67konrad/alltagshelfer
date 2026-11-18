import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { initialHeaderScrollState, nextHeaderScrollState } from '../src/ui/liquid/headerScroll.ts'

const read = path => readFileSync(new URL('../' + path, import.meta.url), 'utf8')
function scroll(...positions) {
  return positions.reduce((state, y) => nextHeaderScrollState(state, y), initialHeaderScrollState())
}

test('header stays visible at the top and through small touch jitter', () => {
  assert.equal(scroll(0, 15, 31, 20, 34, 32).hidden, false)
  assert.equal(scroll(0, 48, 65, 80, 92, 100, 96, 99).hidden, false)
})

test('scrolling down a page hides the header', () => {
  assert.equal(scroll(0, 40, 70, 90, 114, 125).hidden, true)
})

test('a little upward scrolling brings the header back even mid-page', () => {
  const hidden = scroll(0, 50, 100, 150, 200)
  assert.equal(hidden.hidden, true)
  const almost = nextHeaderScrollState(hidden, 194)
  assert.equal(almost.hidden, true)
  const visible = nextHeaderScrollState(almost, 190)
  assert.equal(visible.hidden, false)
})

test('the header automatically becomes visible when returning to the top', () => {
  let state = scroll(0, 150, 250)
  state = nextHeaderScrollState(state, 20)
  assert.equal(state.hidden, false)
  assert.equal(state.direction, 0)
})

test('invalid values and small movements do not trigger flicker', () => {
  let state = scroll(0, 130)
  assert.equal(state.hidden, true)
  state = nextHeaderScrollState(state, Number.NaN)
  assert.equal(state.hidden, true)
  state = nextHeaderScrollState(state, 129.8)
  assert.equal(state.hidden, true)
})

test('mobile uses inner scroll capture; dialogs and route changes restore header', () => {
  const shell = read('src/layout/AppShell.tsx')
  assert.match(shell, /workspace\.addEventListener\('scroll', onScroll, \{ capture: true, passive: true \}\)/)
  assert.match(shell, /\.ah-liquid-main, \.ah-chat-log/)
  assert.match(shell, /if \(!mobile\.matches \|\| captureMode \|\| commandOpen\) return/)
  assert.match(shell, /setHeaderHidden\(false\)/)
  assert.match(shell, /\[location\.pathname, captureMode, commandOpen\]/)
  assert.match(shell, /inert=\{headerHidden\} aria-hidden=\{headerHidden\}/)
})

test('only the header moves; scrolling and dock architecture stay unchanged', () => {
  const app = read('src/App.tsx')
  const css = read('src/smart-header-v0231.css')
  const old = read('src/liquid-system-v0221.css')
  assert.match(app, /import '\.\/smart-header-v0231\.css'/)
  assert.match(css, /html\[data-ah-theme\] \.ah-header\.ah-liquid-topbar\.ah-header-hidden/)
  assert.match(css, /transform: translate3d\(0, calc\(-100%/)
  assert.match(css, /padding-top: 90px/)
  assert.match(css, /prefers-reduced-motion: reduce/)
  assert.doesNotMatch(css, /\.ah-liquid-dock.*transform:/)
  assert.match(old, /\.ah-liquid-shell \.ah-main\.ah-liquid-main\s*\{[\s\S]*?overflow-y:\s*auto/)
})
