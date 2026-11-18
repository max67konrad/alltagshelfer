import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

const read = path => readFileSync(new URL('../' + path, import.meta.url), 'utf8')

test('one liquid appearance layer replaces the old experimental glass stylesheet', () => {
  const app = read('src/App.tsx')
  assert.match(app, /import '\.\/liquid-system-v0221\.css'/)
  assert.doesNotMatch(app, /import '\.\/glass-v022\.css'/)
  assert.match(app, /<LiquidBackdrop/)
  assert.match(app, /<LiquidFilters/)
})

test('floating dock contains all original destinations, with accessible overflow', () => {
  const shell = read('src/layout/AppShell.tsx')
  const dock = read('src/ui/liquid/LiquidDock.tsx')
  for (const destination of ['/assistant', '/calendar', '/tasks', '/homelab', '/news', '/reminders', '/notes', '/settings']) {
    assert.ok(shell.includes(destination), 'Missing destination ' + destination)
  }
  assert.match(shell, /<LiquidDock main=\{tabs\} secondary=\{extras\}/)
  assert.match(dock, /aria-label="Schnellnavigation"/)
  assert.match(dock, /aria-modal="true"/)
  assert.match(dock, /event\.key === 'Escape'/)
  assert.match(dock, /prefers-reduced-motion/)
})

test('GPU effect is progressive and pauses in background / reduced mode', () => {
  const shader = read('src/ui/liquid/LiquidBackdrop.tsx')
  assert.match(shader, /getContext\('webgl2'/)
  assert.match(shader, /document\.visibilityState/)
  assert.match(shader, /preferences\.glass === 'reduced'/)
  assert.match(shader, /cancelAnimationFrame/)
  assert.match(shader, /gl\.deleteProgram\(program\)/)
})

test('design remains readable with reduced-transparency and reduced-motion', () => {
  const css = read('src/liquid-system-v0221.css')
  assert.match(css, /prefers-reduced-transparency:reduce/)
  assert.match(css, /prefers-reduced-motion:reduce/)
  assert.match(css, /forced-colors:active/)
  assert.match(css, /\.ah-liquid-more-link/)
  assert.match(css, /\.ah-liquid-dock/)
  assert.match(css, /focus-visible/)
})

test('only frontend UI is wired to the new materials', () => {
  const page = read('src/ui/liquid/LiquidPageMotion.tsx')
  assert.match(page, /<Outlet/)
  assert.match(page, /prefers-reduced-motion/)
  const settings = read('src/components/AppearanceSettings.tsx')
  for (const quality of ['immersive', 'balanced', 'reduced']) {
    assert.ok(settings.includes(quality), 'Missing quality ' + quality)
  }
})


test('GPU canvas is actually visible in the stacking context', () => {
  const css = read('src/liquid-system-v0221.css')
  assert.match(css, /\.ah-liquid-backdrop\s*\{[^}]*z-index:\s*0/s)
  assert.match(css, /\.ah-liquid-app\s*>\s*\.ah-shell/)
  assert.match(css, /\.ah-liquid-app\s*>\s*\.auth-screen/)
  assert.doesNotMatch(css, /\.ah-liquid-backdrop\s*\{[^}]*z-index:\s*-1/s)
})

test('iPhone chat stays clear of the header and floating dock', () => {
  const css = read('src/liquid-system-v0221.css')
  assert.match(css, /\.ah-assistant-v0141\s*\{\s*position:\s*fixed;[\s\S]*?top:\s*calc\(86px/)
  assert.match(css, /bottom:\s*calc\(101px\s*\+\s*env\(safe-area-inset-bottom/)
  assert.match(css, /\.ah-assistant-v0141:has\(\.ah-chat-form textarea:focus\)/)
  assert.match(css, /\.ah-liquid-app:has\(\.ah-chat-form textarea:focus\)\s+\.ah-liquid-dock/)
  assert.match(css, /\.ah-main\.ah-liquid-main:not\(:has\(\.ah-assistant-v0141\)\)/)
  const pageMotion = read('src/ui/liquid/LiquidPageMotion.tsx')
  assert.match(pageMotion, /location\.pathname === '\/assistant'/)
})

test('More sheet owns selection and restores focus when dismissed', () => {
  const dock = read('src/ui/liquid/LiquidDock.tsx')
  assert.match(dock, /moreOpen \|\| selected < 0 \? 4 : selected/)
  assert.match(dock, /requestAnimationFrame\(\(\) => moreButtonRef\.current\?\.focus\(\)\)/)
  assert.match(dock, /onClick=\{closeMore\}/)
})
