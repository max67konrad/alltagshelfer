import { useEffect, useMemo, useRef, useState } from 'react'
import type { KeyboardEvent as ReactKeyboardEvent } from 'react'
import { useNavigate } from 'react-router'
import type { CaptureMode } from './QuickCapture'
import Icon from '../ui/Icon'
import type { IconName } from '../ui/Icon'

interface PaletteCommand {
  id: string
  label: string
  description: string
  icon: IconName
  to?: string
  capture?: CaptureMode
}

const commands: PaletteCommand[] = [
  { id: 'today', label: 'Heute', description: 'Dein Tagesüberblick', icon: 'dashboard', to: '/' },
  { id: 'assistant', label: 'Assistent', description: 'KI-Chat öffnen', icon: 'sparkle', to: '/assistant' },
  { id: 'calendar', label: 'Kalender', description: 'Termine und iCloud-Synchronisierung', icon: 'calendar', to: '/calendar' },
  { id: 'tasks', label: 'Aufgaben', description: 'Deine offenen Aufgaben', icon: 'tasks', to: '/tasks' },
  { id: 'reminders', label: 'Erinnerungen', description: 'Anstehende Erinnerungen', icon: 'reminders', to: '/reminders' },
  { id: 'notes', label: 'Notizen', description: 'Notizen öffnen', icon: 'notes', to: '/notes' },
  { id: 'homelab', label: 'Homelab', description: 'ProxMenux-Monitor öffnen', icon: 'homelab', to: '/homelab' },
  { id: 'news', label: 'Nachrichten', description: 'Echte IT-, Sicherheits- und Weltnachrichten', icon: 'news', to: '/news' },
  { id: 'settings', label: 'Einstellungen', description: 'Deine App konfigurieren', icon: 'settings', to: '/settings' },
  { id: 'new-task', label: 'Neue Aufgabe', description: 'Aufgabe schnell erfassen', icon: 'plus', capture: 'task' },
  { id: 'new-reminder', label: 'Neue Erinnerung', description: 'Erinnerung schnell erstellen', icon: 'reminders', capture: 'reminder' },
  { id: 'new-note', label: 'Neue Notiz', description: 'Gedanken festhalten', icon: 'notes', capture: 'note' },
]

interface CommandPaletteProps {
  onClose: () => void
  onCapture: (mode: CaptureMode) => void
  onCaptureText: (text: string) => void
}

export default function CommandPalette({ onClose, onCapture, onCaptureText }: CommandPaletteProps) {
  const navigate = useNavigate()
  const [query, setQuery] = useState('')
  const [activeIndex, setActiveIndex] = useState(0)
  const inputRef = useRef<HTMLInputElement>(null)
  const dialogRef = useRef<HTMLElement>(null)

  const results = useMemo(() => {
    const normalized = query.toLocaleLowerCase('de-DE').trim()
    if (!normalized) return commands
    return commands.filter(item =>
      (item.label + ' ' + item.description).toLocaleLowerCase('de-DE').includes(normalized)
    )
  }, [query])

  useEffect(() => {
    const previouslyFocused = document.activeElement instanceof HTMLElement ? document.activeElement : null
    inputRef.current?.focus()
    if (!window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      dialogRef.current?.animate([
        { opacity: 0, transform: 'translate3d(0,-16px,0) scale(.965)' },
        { opacity: 1, transform: 'translate3d(0,0,0) scale(1)' },
      ], { duration: 330, easing: 'cubic-bezier(.17,.92,.28,1)' })
    }
    function handleKeys(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        event.preventDefault()
        onClose()
      }
      if (event.key === 'Tab' && dialogRef.current) {
        const focusable = Array.from(dialogRef.current.querySelectorAll<HTMLElement>('input:not([disabled]), button:not([disabled]):not([tabindex="-1"])'))
        if (!focusable.length) return
        const first = focusable[0]
        const last = focusable[focusable.length - 1]
        if (event.shiftKey && document.activeElement === first) {
          event.preventDefault()
          last.focus()
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault()
          first.focus()
        }
      }
    }
    window.addEventListener('keydown', handleKeys)
    return () => {
      window.removeEventListener('keydown', handleKeys)
      previouslyFocused?.focus()
    }
  }, [onClose])

  function choose(item: PaletteCommand) {
    onClose()
    if (item.capture) onCapture(item.capture)
    else if (item.to) navigate(item.to)
  }

  function onInputKeyDown(event: ReactKeyboardEvent<HTMLInputElement>) {
    if (event.key === 'ArrowDown') {
      event.preventDefault()
      setActiveIndex(index => Math.min(index + 1, results.length - 1))
    } else if (event.key === 'ArrowUp') {
      event.preventDefault()
      setActiveIndex(index => Math.max(index - 1, 0))
    } else if (event.key === 'Enter' && results.length === 0 && query.trim()) {
      event.preventDefault()
      onClose()
      onCaptureText(query.trim())
    } else if (event.key === 'Enter' && results.length > 0) {
      event.preventDefault()
      choose(results[Math.min(activeIndex, results.length - 1)])
    }
  }

  return <div className="ah-command-overlay">
    <button type="button" className="ah-command-backdrop" aria-label="Schnellsuche schließen" tabIndex={-1} onClick={onClose} />
    <section className="ah-command-dialog ah-liquid-panel ah-liquid-surface" ref={dialogRef} role="dialog" aria-modal="true" aria-labelledby="ah-command-title">
      <div className="ah-command-head">
        <div>
          <h2 id="ah-command-title">Schnellzugriff</h2>
          <p>Bereich öffnen oder direkt etwas erfassen.</p>
        </div>
        <button type="button" className="ah-command-close" onClick={onClose} aria-label="Schließen">Esc</button>
      </div>
      <div className="ah-command-search">
        <Icon name="search" size={20} />
        <input
          ref={inputRef}
          id="ah-command-input"
          type="search"
          autoComplete="off"
          value={query}
          onChange={event => { setQuery(event.target.value); setActiveIndex(0) }}
          onKeyDown={onInputKeyDown}
          placeholder="Wohin möchtest du?"
          aria-label="Navigation und Aktionen durchsuchen"
          role="combobox"
          aria-expanded="true"
          aria-controls="ah-command-list"
          aria-activedescendant={results.length ? 'ah-command-option-' + results[Math.min(activeIndex, results.length - 1)].id : undefined}
        />
        <kbd>Strg K</kbd>
      </div>
      <div className="ah-command-list" id="ah-command-list" role="listbox" aria-label="Verfügbare Aktionen">
        {results.map((item, index) => <button
          type="button"
          id={'ah-command-option-' + item.id}
          key={item.id}
          role="option"
          aria-selected={index === activeIndex}
          className={'ah-command-result' + (index === activeIndex ? ' is-active' : '')}
          onMouseEnter={() => setActiveIndex(index)}
          onClick={() => choose(item)}
        >
          <span className="ah-command-icon"><Icon name={item.icon} size={19} /></span>
          <span className="ah-command-label"><b>{item.label}</b><small>{item.description}</small></span>
          <span className="ah-command-arrow" aria-hidden="true">↗</span>
        </button>)}
        {results.length === 0 && <p className="ah-command-empty">Keine passende Aktion. Du kannst den Satz direkt erfassen.</p>}
        {query.trim() && <button type="button" className="ah-command-result ah-capture-command" onClick={() => { onClose(); onCaptureText(query.trim()) }}><span className="ah-command-icon"><Icon name="plus" size={19}/></span><span className="ah-command-label"><b>„{query.trim()}“ erfassen</b><small>Als Aufgabe, Erinnerung oder Notiz prüfen</small></span></button>}
      </div>
      <div className="ah-command-foot">↑ ↓ auswählen <span>·</span> Enter öffnen <span>·</span> Esc schließen</div>
    </section>
  </div>
}
