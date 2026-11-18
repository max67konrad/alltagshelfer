import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

const read = path => readFileSync(new URL('../' + path, import.meta.url), 'utf8')

test('QuickCapture escapes v0.22.4 fixed authenticated shell with a portal', () => {
  const page = read('src/components/QuickCapture.tsx')
  assert.match(page, /import \{ createPortal \} from 'react-dom'/)
  assert.match(page, /return createPortal\(<div className="ah-capture-overlay">/)
  assert.match(page, /<\/div>, document\.body\)/)
})

test('capture has independent scrolling and fixed submit buttons inside one form', () => {
  const page = read('src/components/QuickCapture.tsx')
  assert.equal((page.match(/<form onSubmit=/g) || []).length, 1)
  const form = page.indexOf('<form onSubmit=')
  const scroller = page.indexOf('className="ah-capture-scroll"')
  const audio = page.indexOf('<VoiceInput disabled={saving}')
  const textInput = page.indexOf('id="ah-capture-title-input"')
  const scrollEnd = page.lastIndexOf('</div>', page.indexOf('className="ah-capture-actions"'))
  const buttons = page.indexOf('className="ah-capture-actions"')
  const closingForm = page.lastIndexOf('</form>')
  assert.ok(form < scroller && scroller < audio && audio < textInput)
  assert.ok(scrollEnd < buttons && buttons < closingForm)
  assert.match(page, /type="submit" className="ah-primary-action"/)
  assert.match(page, /await createReminder/)
})

test('iOS modal scrolls without moving bottom actions behind home indicator', () => {
  const css = read('src/capture-scroll-v0241.css')
  assert.match(css, /\.ah-capture-overlay\s*\{[^}]*position:\s*fixed/s)
  assert.match(css, /\.ah-capture-panel \.ah-capture-form\s*\{[^}]*min-height:\s*0/s)
  assert.match(css, /\.ah-capture-panel \.ah-capture-scroll\s*\{[^}]*overflow-y:\s*auto/s)
  assert.match(css, /-webkit-overflow-scrolling:\s*touch/)
  assert.match(css, /touch-action:\s*pan-y/)
  assert.match(css, /\.ah-capture-panel \.ah-capture-actions\s*\{[^}]*flex:\s*none/s)
  assert.match(css, /env\(safe-area-inset-bottom,\s*0px\)/)
})

test('HTTPS users get microphone first; file fallback remains available', () => {
  const voice = read('src/components/VoiceInput.tsx')
  assert.match(voice, /microphoneAvailable/)
  assert.match(voice, /<details className="ah24-voice-alternative">/)
  assert.match(voice, /: fileInput/)
  assert.match(voice, /onTranscript/)
})

test('existing independent route scroll lock stays untouched', () => {
  const app = read('src/App.tsx')
  const css = read('src/liquid-system-v0221.css')
  assert.match(app, /import '\.\/capture-scroll-v0241\.css'/)
  assert.match(css, /\.ah-liquid-shell \.ah-main\.ah-liquid-main\s*\{[\s\S]*?overflow-y:\s*auto/)
})
