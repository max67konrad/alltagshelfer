import { useEffect, useRef, useState } from 'react'
import type { ChangeEvent } from 'react'
import Icon from '../ui/Icon'
import { transcribeAudio } from '../voiceApi'
import { preferredRecorderMime, VOICE_MAX_SECONDS } from '../voiceFormats'

export type VoicePhase = 'idle' | 'requesting' | 'recording' | 'transcribing'

interface Props {
  onTranscript: (text: string) => void
  disabled?: boolean
  compact?: boolean
  context?: 'capture' | 'chat'
  onBegin?: () => void
}

function release(stream: MediaStream | null) {
  stream?.getTracks().forEach(track => track.stop())
}

export default function VoiceInput({
  onTranscript, disabled = false, compact = false, context = 'capture', onBegin,
}: Props) {
  const [phase, setPhase] = useState<VoicePhase>('idle')
  const [elapsed, setElapsed] = useState(0)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const recorder = useRef<MediaRecorder | null>(null)
  const stream = useRef<MediaStream | null>(null)
  const upload = useRef<AbortController | null>(null)
  const clock = useRef<number | null>(null)
  const limit = useRef<number | null>(null)
  const alive = useRef(true)
  const generation = useRef(0)
  const transcriptHandler = useRef(onTranscript)
  const beginHandler = useRef(onBegin)
  transcriptHandler.current = onTranscript
  beginHandler.current = onBegin

  function clearClocks() {
    if (clock.current !== null) window.clearInterval(clock.current)
    if (limit.current !== null) window.clearTimeout(limit.current)
    clock.current = null
    limit.current = null
  }

  function stopHardware() {
    clearClocks()
    release(stream.current)
    stream.current = null
    recorder.current = null
  }

  useEffect(() => {
    alive.current = true
    return () => {
      alive.current = false
      generation.current++
      upload.current?.abort()
      const active = recorder.current
      if (active && active.state !== 'inactive') {
        try { active.stop() } catch { /* Device already stopped. */ }
      }
      stopHardware()
    }
  }, [])

  async function processAudio(audio: Blob, requestId: number) {
    if (!alive.current || generation.current !== requestId) return
    const controller = new AbortController()
    upload.current = controller
    setPhase('transcribing')
    setNotice('Die Aufnahme wird auf deinem Server an Groq Whisper weitergeleitet …')
    try {
      const text = await transcribeAudio(audio, controller.signal)
      if (alive.current && generation.current === requestId) {
        transcriptHandler.current(text)
        setNotice('Text erkannt. Bitte prüfen und danach bestätigen.')
        setPhase('idle')
      }
    } catch (reason) {
      if (alive.current && generation.current === requestId && !controller.signal.aborted) {
        setPhase('idle')
        setError(reason instanceof Error ? reason.message : 'Spracherkennung fehlgeschlagen.')
        setNotice('')
      }
    } finally {
      if (upload.current === controller) upload.current = null
    }
  }

  async function startRecording() {
    if (disabled || phase !== 'idle') return
    setError('')
    setNotice('')
    setElapsed(0)
    if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia) {
      setError('Für Live-Mikrofonaufnahmen braucht die iPhone-PWA HTTPS. Über HTTP kannst du eine vorhandene Audiodatei auswählen oder weiter tippen.')
      return
    }
    if (typeof MediaRecorder === 'undefined') {
      setError('Dieser Browser unterstützt die Live-Aufnahme nicht. Du kannst eine Audiodatei auswählen.')
      return
    }
    const requestId = ++generation.current
    setPhase('requesting')
    try {
      beginHandler.current?.()
      const granted = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, channelCount: 1 },
      })
      if (!alive.current || generation.current !== requestId) {
        release(granted)
        return
      }
      stream.current = granted
      const preferred = preferredRecorderMime(mime => typeof MediaRecorder.isTypeSupported === 'function' && MediaRecorder.isTypeSupported(mime))
      const active = preferred
        ? new MediaRecorder(granted, { mimeType: preferred })
        : new MediaRecorder(granted)
      recorder.current = active
      const chunks: Blob[] = []
      active.ondataavailable = event => { if (event.data.size > 0) chunks.push(event.data) }
      active.onerror = () => {
        const isCurrentRequest = alive.current && generation.current === requestId
        generation.current++ // Ignore any late onstop callback.
        stopHardware()
        if (isCurrentRequest) {
          setError('Die Mikrofonaufnahme wurde unterbrochen. Versuch es erneut.')
          setPhase('idle')
        }
      }
      active.onstop = () => {
        stopHardware()
        if (!alive.current || generation.current !== requestId) return
        const mime = active.mimeType || preferred || 'audio/mp4'
        const audio = new Blob(chunks, { type: mime })
        void processAudio(audio, requestId)
      }
      active.start()
      setPhase('recording')
      const started = Date.now()
      clock.current = window.setInterval(() => setElapsed(Math.floor((Date.now() - started) / 1000)), 1000)
      limit.current = window.setTimeout(() => {
        if (active.state === 'recording') active.stop()
      }, VOICE_MAX_SECONDS * 1000)
    } catch (reason) {
      stopHardware()
      if (!alive.current || generation.current !== requestId) return
      setPhase('idle')
      setError(reason instanceof DOMException && reason.name === 'NotAllowedError'
        ? 'Bitte erlaube Alltagshelfer den Mikrofonzugriff in den iPhone-Einstellungen.'
        : 'Das Mikrofon konnte nicht gestartet werden. Nutze alternativ eine Audiodatei.')
    }
  }

  function finishRecording() {
    if (phase === 'recording' && recorder.current?.state === 'recording') recorder.current.stop()
  }

  function cancelRecording() {
    generation.current++
    upload.current?.abort()
    upload.current = null
    const active = recorder.current
    if (active && active.state !== 'inactive') {
      try { active.stop() } catch { /* Already stopped. */ }
    }
    stopHardware()
    if (alive.current) {
      setPhase('idle')
      setError('')
      setNotice('Aufnahme verworfen.')
    }
  }

  async function chooseFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file || disabled || phase !== 'idle') return
    const requestId = ++generation.current
    setError('')
    setNotice('')
    beginHandler.current?.()
    await processAudio(file, requestId)
  }

  const busy = phase !== 'idle'
  const microphoneAvailable = typeof window !== 'undefined' && window.isSecureContext &&
    typeof navigator.mediaDevices?.getUserMedia === 'function' && typeof MediaRecorder !== 'undefined'
  const fileInput = <label className={'ah24-voice-file' + (disabled ? ' is-disabled' : '')}>
    <Icon name="file-audio" size={16}/>
    <span>{compact ? 'Datei' : 'Audiodatei auswählen'}</span>
    <input type="file" accept=".m4a,.mp4,.mp3,.ogg,.wav,.webm,audio/*"
      aria-label="Aufgenommene Audiodatei zur Transkription auswählen"
      disabled={disabled} onChange={event => { void chooseFile(event) }}/>
  </label>
  return <div className={'ah24-voice-input' + (compact ? ' is-compact' : '')}>
    <div className="ah24-voice-controls">
      <button type="button" className={'ah24-voice-button' + (phase === 'recording' ? ' is-recording' : '')}
        disabled={disabled || phase === 'requesting' || phase === 'transcribing'}
        aria-label={phase === 'recording' ? 'Aufnahme beenden und erkennen' : 'Spracheingabe starten'}
        aria-pressed={phase === 'recording'}
        onClick={phase === 'recording' ? finishRecording : () => { void startRecording() }}>
        <Icon name={phase === 'recording' ? 'square' : 'microphone'} size={19}/>
        <span>{phase === 'recording' ? 'Beenden' : compact ? 'Sprechen' : 'Mit Sprache erfassen'}</span>
      </button>
      {phase === 'recording' && <span className="ah24-recording-indicator" role="status">
        <span className="ah24-live-dot"/> Aufnahme {elapsed}s / {VOICE_MAX_SECONDS}s
      </span>}
      {phase === 'requesting' && <span className="ah24-voice-status" role="status">Mikrofon wird geöffnet …</span>}
      {phase === 'transcribing' && <span className="ah24-voice-status" role="status">Erkenne Sprache …</span>}
      {busy && <button type="button" className="ah24-voice-cancel" onClick={cancelRecording}>Abbrechen</button>}
      {!busy && (microphoneAvailable
        ? <details className="ah24-voice-alternative"><summary>Alternative: Audiodatei</summary>{fileInput}</details>
        : fileInput)}
    </div>
    {error && <p className="ah24-voice-error" role="alert">{error}</p>}
    {notice && <p className="ah24-voice-notice" role="status">{notice}</p>}
    {!compact && <p className="ah24-voice-privacy">
      Mikrofon nur auf Knopfdruck · Groq Whisper erkennt deine Sprache · du bestätigst den Text vor dem Speichern.
    </p>}
    {compact && context === 'chat' && <span className="ah24-voice-compact-hint">Sprachtext vor dem Senden prüfen</span>}
  </div>
}
