import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

const read = path => readFileSync(new URL('../' + path, import.meta.url), 'utf8')

test('mobile authenticated app has a locked document and a dedicated scroll surface', () => {
  const css = read('src/liquid-system-v0221.css')
  assert.match(css, /html:has\(\.ah-liquid-shell\)[\s\S]*?overflow:\s*hidden/)
  assert.match(css, /\.ah-liquid-app:has\(>\s*\.ah-liquid-shell\)[\s\S]*?height:\s*100dvh/)
  assert.match(css, /\.ah-liquid-shell > \.ah-workspace\s*\{[\s\S]*?display:\s*flex;[\s\S]*?flex-direction:\s*column/)
  assert.match(css, /\.ah-liquid-shell \.ah-main\.ah-liquid-main\s*\{[\s\S]*?flex:\s*1 1 0%;[\s\S]*?overflow-y:\s*auto/)
  assert.match(css, /overscroll-behavior-y:\s*contain/)
})

test('layout keeps the glass controls outside the scrollable main', () => {
  const shell = read('src/layout/AppShell.tsx')
  const scroll = shell.indexOf('<LiquidPageMotion />')
  const dock = shell.indexOf('<LiquidDock main={tabs} secondary={extras} />')
  assert.ok(scroll !== -1 && dock !== -1 && dock > scroll)
  const motion = read('src/ui/liquid/LiquidPageMotion.tsx')
  assert.match(motion, /useLayoutEffect/)
  assert.match(motion, /contentRef\.current\.scrollTop\s*=\s*0/)
})

test('tap target is independent of the composited glass material', () => {
  const css = read('src/liquid-system-v0221.css')
  const dock = read('src/ui/liquid/LiquidDock.tsx')
  assert.match(dock, /className="ah-dock-material"/)
  assert.match(dock, /content\.scrollTop = content\.scrollTop/)
  assert.match(css, /\.ah-liquid-dock\.ah-liquid-surface\s*\{[\s\S]*?backdrop-filter:\s*none/)
  assert.match(css, /\.ah-liquid-dock \.ah-dock-material\s*\{[\s\S]*?pointer-events:\s*none/)
})

test('login remains outside authenticated scroll-lock selectors', () => {
  const css = read('src/liquid-system-v0221.css')
  const app = read('src/App.tsx')
  assert.match(app, /path="\/login"/)
  assert.match(css, /html:has\(\.ah-liquid-shell\)/)
  assert.doesNotMatch(css, /html:has\(\.auth-screen\)/)
})

test('chat and quick capture retain independently scrollable views', () => {
  const mobile = read('src/mobile-v014.css')
  const chat = read('src/mobile-v0141.css')
  assert.match(mobile, /\.ah-capture-panel\s*\{[^}]*overflow-y:auto/s)
  assert.match(chat, /\.ah-assistant-v0141 \.ah-chat-log\s*\{[^}]*overscroll-behavior:contain/s)
})
