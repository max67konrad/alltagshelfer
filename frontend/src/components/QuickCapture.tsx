import { useEffect, useMemo, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import type { FormEvent } from 'react'
import { createGlobalTask } from '../taskApi'
import { createReminder } from '../reminderApi'
import { createNote } from '../noteApi'
import { dateTimeInput, errorMessage } from '../pages/dailyUtils'
import type { ProjectTaskPriority } from '../types'
import Icon from '../ui/Icon'
import { interpretQuickCapture } from '../quickCaptureParser'
import { useLiquidPointer } from '../ui/liquid/useLiquidPointer'
import VoiceInput from './VoiceInput'

export type CaptureMode = 'task' | 'reminder' | 'note'
export const DATA_CHANGED_EVENT = 'alltagshelfer:data-changed'

type Props = {
  initialMode: CaptureMode
  initialText?: string
  onClose: () => void
  onCreated: (message: string) => void
}

function tomorrowMorning(): Date {
  const day = new Date()
  day.setDate(day.getDate() + 1)
  day.setHours(9, 0, 0, 0)
  return day
}

export default function QuickCapture({ initialMode, initialText = '', onClose, onCreated }: Props) {
  const [mode, setMode] = useState<CaptureMode>(initialMode)
  const [title, setTitle] = useState(initialText)
  const [details, setDetails] = useState('')
  const [due, setDue] = useState(dateTimeInput(new Date(Date.now() + 60 * 60 * 1000)))
  const [taskDue, setTaskDue] = useState('')
  const [priority, setPriority] = useState<ProjectTaskPriority>('normal')
  const [showDetails, setShowDetails] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const inputRef = useRef<HTMLInputElement>(null)
  const panelGlass = useLiquidPointer<HTMLElement>()
  const suggestion = useMemo(() => interpretQuickCapture(title), [title])
  const [suggestionApplied, setSuggestionApplied] = useState(false)

  useEffect(() => {
    inputRef.current?.focus()
    if (!window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      panelGlass.ref.current?.animate([
        { opacity: 0, transform: 'translate3d(0,24px,0) scale(.95)' },
        { opacity: 1, transform: 'translate3d(0,0,0) scale(1)' },
      ], { duration: 390, easing: 'cubic-bezier(.15,.95,.25,1)' })
    }
    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    const onKeyDown = (event: KeyboardEvent) => { if (event.key === 'Escape') onClose() }
    window.addEventListener('keydown', onKeyDown)
    return () => {
      document.body.style.overflow = previousOverflow
      window.removeEventListener('keydown', onKeyDown)
    }
  }, [onClose])

  function applySuggestion() {
    if (!suggestion.recognized || saving) return
    setMode(suggestion.mode)
    setTitle(suggestion.title.slice(0, suggestion.mode === 'task' ? 300 : 200))
    if (suggestion.mode === 'reminder') {
      // No invented reminder time: make the user choose one if the sentence has none.
      setDue(suggestion.when ? dateTimeInput(suggestion.when) : '')
    }
    if (suggestion.mode === 'task' && suggestion.when) {
      setTaskDue(dateTimeInput(suggestion.when))
      setShowDetails(true)
    }
    setSuggestionApplied(true)
    setError('')
    inputRef.current?.focus()
  }

  function changeMode(next: CaptureMode) {
    if (saving) return
    setMode(next)
    setShowDetails(false)
    setError('')
    inputRef.current?.focus()
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!title.trim() || saving) return
    if (mode === 'reminder' && (!due || !Number.isFinite(new Date(due).getTime()) || new Date(due).getTime() <= Date.now())) {
      setError('Bitte wähle für die Erinnerung einen Zeitpunkt in der Zukunft.')
      return
    }
    if (mode === 'task' && taskDue && !Number.isFinite(new Date(taskDue).getTime())) {
      setError('Bitte gib ein gültiges Fälligkeitsdatum an.')
      return
    }
    setSaving(true)
    setError('')
    try {
      if (mode === 'task') {
        await createGlobalTask({
          title: title.trim(), description: details.trim() || null,
          priority, due_date: taskDue ? new Date(taskDue).toISOString() : null,
        })
      } else if (mode === 'reminder') {
        await createReminder({title: title.trim(), message: details.trim() || null, due_at: new Date(due).toISOString()})
      } else {
        await createNote({title: title.trim(), content: details.trim()})
      }
      window.dispatchEvent(new Event(DATA_CHANGED_EVENT))
      onCreated(mode === 'task' ? 'Aufgabe gespeichert.' : mode === 'reminder' ? 'Erinnerung gespeichert.' : 'Notiz gespeichert.')
    } catch (err) {
      setError(errorMessage(err, 'Speichern fehlgeschlagen.'))
    } finally {
      setSaving(false)
    }
  }

  // Keep the modal outside the fixed authenticated app shell: iOS cannot
  // scroll nested sheets reliably through the parent overflow lock.
  return createPortal(<div className="ah-capture-overlay">
    <button className="ah-capture-backdrop" type="button" aria-label="Schnellerfassung schließen" onClick={onClose} />
    <section className="ah-capture-panel ah-liquid-panel ah-liquid-surface" {...panelGlass} role="dialog" aria-modal="true" aria-labelledby="ah-capture-title">
      <div className="ah-capture-grabber" aria-hidden="true" />
      <div className="ah-capture-heading">
        <div><span className="ah-card-kicker">SCHNELLERFASSUNG</span><h2 id="ah-capture-title">Gedanken direkt festhalten.</h2></div>
        <button type="button" className="ah-icon-btn" onClick={onClose} aria-label="Schließen"><Icon name="logout" size={19} /></button>
      </div>
      <form onSubmit={(event) => void save(event)} className="ah-capture-form">
        <div className="ah-capture-scroll" tabIndex={0} aria-label="Schnellerfassung: durch Felder scrollen">
      <div className="ah-capture-modes" role="group" aria-label="Art der Erfassung">
        <button className={mode === 'task' ? 'is-selected' : ''} type="button" onClick={() => changeMode('task')}><Icon name="tasks" size={17}/> Aufgabe</button>
        <button className={mode === 'reminder' ? 'is-selected' : ''} type="button" onClick={() => changeMode('reminder')}><Icon name="reminders" size={17}/> Erinnerung</button>
        <button className={mode === 'note' ? 'is-selected' : ''} type="button" onClick={() => changeMode('note')}><Icon name="notes" size={17}/> Notiz</button>
      </div>
      <VoiceInput disabled={saving} context="capture" onTranscript={text => {
        // Keep the original phrasing for the same deterministic, preview-first
        // interpretation as typed commands. Nothing is saved on recognition.
        const spoken = text.trim()
        setTitle(spoken.slice(0, 200))
        setDetails(spoken.length > 200 ? spoken : '')
        setSuggestionApplied(false)
        setError('')
        inputRef.current?.blur()
      }}/>
        <label htmlFor="ah-capture-title-input">{mode === 'reminder' ? 'Woran soll ich dich erinnern?' : mode === 'task' ? 'Was möchtest du erledigen?' : 'Was möchtest du festhalten?'}</label>
        <input ref={inputRef} id="ah-capture-title-input" required maxLength={mode === 'task' ? 300 : 200} value={title} onChange={(event) => { setTitle(event.target.value); setSuggestionApplied(false) }} placeholder={mode === 'task' ? 'z. B. Rechnung bezahlen' : mode === 'reminder' ? 'z. B. Paket abholen' : 'z. B. Idee für morgen'} />
        {!suggestionApplied && suggestion.recognized && title.trim() !== suggestion.title && <div className="ah-capture-suggestion" role="status">
          <div><b>Vorschlag: {suggestion.mode === 'task' ? 'Aufgabe' : suggestion.mode === 'reminder' ? 'Erinnerung' : 'Notiz'}</b>
            <span>{suggestion.title}{suggestion.when ? ' · ' + suggestion.when.toLocaleString('de-DE', { dateStyle: 'medium', timeStyle: 'short' }) : ''}</span>
            {suggestion.dateWithoutTime && <small>Keine Uhrzeit erkannt. Bitte bei Bedarf selbst ergänzen.</small>}
            {suggestion.inferredNextDay && <small>Die angegebene Uhrzeit ist heute vorbei; morgen vorgeschlagen.</small>}
          </div>
          <button type="button" onClick={applySuggestion}>Übernehmen</button>
        </div>}
        {mode === 'reminder' && <div className="ah-capture-schedule">
          <div className="ah-capture-presets">
            <button type="button" onClick={() => setDue(dateTimeInput(new Date(Date.now() + 60 * 60 * 1000)))}>In 1 Stunde</button>
            <button type="button" onClick={() => setDue(dateTimeInput(new Date(Date.now() + 3 * 60 * 60 * 1000)))}>In 3 Stunden</button>
            <button type="button" onClick={() => setDue(dateTimeInput(tomorrowMorning()))}>Morgen 9 Uhr</button>
          </div>
          <label htmlFor="ah-capture-due">Zeitpunkt</label>
          <input id="ah-capture-due" required type="datetime-local" value={due} min={dateTimeInput(new Date())} onChange={(event) => setDue(event.target.value)} />
          <p className="ah-capture-tip">Erinnerungen kommen weiterhin über deinen Telegram-Bot. iPhone-Push folgt mit HTTPS.</p>
        </div>}
        {mode === 'task' && <button type="button" className="ah-capture-more" onClick={() => setShowDetails(value => !value)} aria-expanded={showDetails}>{showDetails ? 'Weniger Optionen' : 'Fälligkeit und Priorität hinzufügen'}</button>}
        {mode === 'task' && showDetails && <div className="ah-fields-2"><label>Fällig (optional)<input type="datetime-local" value={taskDue} onChange={event => setTaskDue(event.target.value)}/></label><label>Priorität<select value={priority} onChange={event => setPriority(event.target.value as ProjectTaskPriority)}><option value="normal">Normal</option><option value="high">Wichtig</option><option value="low">Niedrig</option></select></label></div>}
        {(mode === 'note' || mode === 'reminder' || showDetails) && <label className="ah-capture-extra" htmlFor="ah-capture-description">{mode === 'note' ? 'Notiztext (optional)' : 'Weitere Details (optional)'}<textarea id="ah-capture-description" rows={3} maxLength={5000} value={details} onChange={event => setDetails(event.target.value)} placeholder="Ergänzende Informationen ..."/></label>}
        {error && <div className="ah-notice ah-error" role="alert">{error}</div>}
        </div>
        <div className="ah-capture-actions"><button type="button" className="ah-secondary-action" onClick={onClose} disabled={saving}>Abbrechen</button><button type="submit" className="ah-primary-action" disabled={!title.trim() || saving}>{saving ? 'Speichere …' : 'Jetzt speichern'} <Icon name="send" size={16} /></button></div>
      </form>
    </section>
  </div>, document.body)
}
