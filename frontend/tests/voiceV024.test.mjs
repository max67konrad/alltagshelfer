import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import {
  audioExtension, audioUploadError, preferredRecorderMime,
  voiceUploadFilename, VOICE_MAX_BYTES, VOICE_MAX_SECONDS,
} from '../src/voiceFormats.ts'

const read = path => readFileSync(new URL('../' + path, import.meta.url), 'utf8')

test('Safari recorder prefers M4A; webm fallback is negotiated', () => {
  assert.equal(preferredRecorderMime(m => m === 'audio/mp4'), 'audio/mp4')
  assert.equal(preferredRecorderMime(m => m === 'audio/webm;codecs=opus'), 'audio/webm;codecs=opus')
  assert.equal(preferredRecorderMime(() => false), undefined)
  assert.equal(audioExtension('audio/mp4;codecs=mp4a.40.2'), 'm4a')
  assert.equal(audioExtension('audio/webm;codecs=opus'), 'webm')
  assert.equal(audioExtension('audio/ogg'), 'ogg')
})

test('recorded and uploaded audio keep safe provider-supported extensions', () => {
  assert.equal(voiceUploadFilename(new Blob(['x'], { type: 'audio/mp4' })), 'alltagshelfer-sprache.m4a')
  assert.equal(voiceUploadFilename(new File(['x'], 'recording.mp3', { type: 'audio/mpeg' })), 'alltagshelfer-sprache.mp3')
  assert.equal(voiceUploadFilename(new File(['x'], 'secret.exe', { type: 'audio/webm' })), 'alltagshelfer-sprache.webm')
})

test('free tier limits and errors have explicit user-facing guidance', () => {
  assert.equal(VOICE_MAX_BYTES, 20 * 1024 * 1024)
  assert.equal(VOICE_MAX_SECONDS, 90)
  assert.match(audioUploadError(429), /kostenlose Sprachlimit/)
  assert.match(audioUploadError(413), /zu groß/)
  assert.match(audioUploadError(502), /Spracherkennung/)
})

test('audio upload is same-origin, one-shot and never includes API keys', () => {
  const api = read('src/voiceApi.ts')
  assert.match(api, /fetch\('\/api\/audio\/transcribe'/)
  assert.match(api, /credentials: 'same-origin'/)
  assert.match(api, /cache: 'no-store'/)
  assert.match(api, /new FormData\(\)/)
  assert.doesNotMatch(api, /GROQ_API_KEY|localStorage|sessionStorage/)
})

test('no recording before explicit button click; privacy and cancellation are visible', () => {
  const input = read('src/components/VoiceInput.tsx')
  assert.match(input, /onClick=\{phase === 'recording' \? finishRecording :/)
  assert.match(input, /navigator\.mediaDevices\.getUserMedia/)
  assert.match(input, /window\.isSecureContext/)
  assert.match(input, /cancelRecording/)
  assert.match(input, /upload\.current\?\.abort\(\)/)
  assert.match(input, /getTracks\(\)\.forEach\(track => track\.stop\(\)\)/)
  assert.match(input, /Text erkannt\. Bitte prüfen/)
  assert.doesNotMatch(input, /createReminder|createGlobalTask|sendAssistantMessage/)
})

test('voice works in both quick capture and chat, but never auto-submits', () => {
  const capture = read('src/components/QuickCapture.tsx')
  const chat = read('src/pages/DailyAssistantPage.tsx')
  assert.match(capture, /<VoiceInput disabled=\{saving\}/)
  assert.match(capture, /setSuggestionApplied\(false\)/)
  assert.match(chat, /<VoiceInput compact context="chat"/)
  assert.match(chat, /aria-expanded=\{voicePanelOpen\}/)
  assert.match(chat, /<Icon name="volume-2"/)
  assert.match(chat, /speakGerman\(result\.assistant_message\.content\)/)
  assert.match(chat, /setInput\(current =>/)
  assert.doesNotMatch(chat, /SpeechRecognition\?\:/)
})
