import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import {
  createCalendarEvent, deleteCalendarEvent, getCalendarEvents,
  getCalendarIntegrations, getExternalCalendars, syncCalendarIntegration,
  updateCalendarEvent, updateExternalCalendar,
} from '../calendarApi'
import type { CalendarEvent, CalendarIntegration, ExternalCalendar } from '../types'
import Icon from '../ui/Icon'
import { addDays, clock, dateTimeInput, dayKey, displayDate, errorMessage, startOfDay } from './dailyUtils'

type EventDraft = {
  title: string
  description: string
  location: string
  start: string
  end: string
  allDay: boolean
  target: string
}

function newDraft(calendars: ExternalCalendar[]): EventDraft {
  const start = new Date()
  start.setHours(start.getHours() + 1, 0, 0, 0)
  const end = new Date(start.getTime() + 60 * 60_000)
  const defaultCalendar = calendars.find(c => c.enabled && c.writable && c.is_default_target)
  return {
    title: '', description: '', location: '',
    start: dateTimeInput(start), end: dateTimeInput(end),
    allDay: false, target: defaultCalendar ? String(defaultCalendar.id) : 'local',
  }
}

function draftFor(event: CalendarEvent): EventDraft {
  const startDate = new Date(event.start_at)
  const endDate = new Date(event.end_at)
  return {
    title: event.title,
    description: event.description ?? '',
    location: event.location ?? '',
    start: event.all_day ? dayKey(startDate) : dateTimeInput(startDate),
    end: event.all_day ? dayKey(addDays(endDate, -1)) : dateTimeInput(endDate),
    allDay: event.all_day,
    target: event.external_calendar_id ? String(event.external_calendar_id) : 'local',
  }
}

function toDates(draft: EventDraft): { start_at: string; end_at: string } | null {
  const start = new Date(draft.allDay ? draft.start.slice(0, 10) + 'T00:00:00' : draft.start)
  const end = new Date(draft.allDay ? draft.end.slice(0, 10) + 'T00:00:00' : draft.end)
  if (draft.allDay) end.setDate(end.getDate() + 1) // Inclusive in the form, exclusive in CalDAV
  if (!Number.isFinite(start.getTime()) || !Number.isFinite(end.getTime()) || end <= start) return null
  return { start_at: start.toISOString(), end_at: end.toISOString() }
}

export default function DailyCalendarPage() {
  const [selected, setSelected] = useState(new Date())
  const [events, setEvents] = useState<CalendarEvent[]>([])
  const [editing, setEditing] = useState<CalendarEvent | null>(null)
  const [editorOpen, setEditorOpen] = useState(false)
  const [draft, setDraft] = useState<EventDraft>(() => newDraft([]))
  const [saving, setSaving] = useState(false)
  const [deleting, setDeleting] = useState<number | null>(null)
  const [loading, setLoading] = useState(true)
  const [integrations, setIntegrations] = useState<CalendarIntegration[]>([])
  const [external, setExternal] = useState<ExternalCalendar[]>([])
  const [syncing, setSyncing] = useState<number | null>(null)
  const [syncNote, setSyncNote] = useState('')
  const [detailsOpen, setDetailsOpen] = useState(false)
  const [error, setError] = useState('')
  const key = dayKey(selected)

  const load = useCallback(async () => {
    const from = startOfDay(selected)
    const to = addDays(from, 1)
    setLoading(true)
    try {
      setEvents((await getCalendarEvents(from.toISOString(), to.toISOString()))
        .sort((a, b) => new Date(a.start_at).getTime() - new Date(b.start_at).getTime()))
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setLoading(false)
    }
  }, [key]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => { void load() }, [load])

  const loadConnections = useCallback(async () => {
    try {
      const [links, calendars] = await Promise.all([getCalendarIntegrations(), getExternalCalendars()])
      setIntegrations(links)
      setExternal(calendars)
    } catch (err) {
      setSyncNote(errorMessage(err, 'Kalender-Verbindungen konnten nicht geladen werden.'))
    }
  }, [])
  useEffect(() => { void loadConnections() }, [loadConnections])

  function openCreate() {
    setEditing(null)
    setDraft(newDraft(external))
    setError('')
    setEditorOpen(true)
  }

  function openEdit(event: CalendarEvent) {
    if (event.read_only) return
    setEditing(event)
    setDraft(draftFor(event))
    setError('')
    setEditorOpen(true)
  }

  function closeEditor() {
    if (saving) return
    setEditorOpen(false)
    setEditing(null)
    setError('')
  }

  function setField<K extends keyof EventDraft>(name: K, value: EventDraft[K]) {
    setDraft(current => ({ ...current, [name]: value }))
  }

  function changeAllDay(allDay: boolean) {
    setDraft(current => ({
      ...current,
      allDay,
      start: allDay ? current.start.slice(0, 10) : current.start.slice(0, 10) + 'T09:00',
      end: allDay ? current.end.slice(0, 10) : current.end.slice(0, 10) + 'T10:00',
    }))
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (saving) return
    const dates = toDates(draft)
    if (!draft.title.trim() || !dates) {
      setError('Bitte einen Titel und einen gültigen Zeitraum angeben.')
      return
    }
    setSaving(true)
    setError('')
    try {
      const common = {
        title: draft.title.trim(),
        description: draft.description.trim() || null,
        location: draft.location.trim() || null,
        all_day: draft.allDay,
        ...dates,
      }
      if (editing) {
        await updateCalendarEvent(editing.id, common)
      } else {
        await createCalendarEvent({
          ...common,
          external_calendar_id: draft.target === 'local' ? null : Number(draft.target),
        })
      }
      setEditorOpen(false)
      setEditing(null)
      setSyncNote(editing
        ? 'Termin gespeichert. Änderungen an iCloud-Terminen werden direkt übertragen.'
        : draft.target === 'local'
          ? 'Termin lokal im Alltagshelfer gespeichert.'
          : 'Termin erstellt und direkt an iCloud übertragen.')
      await load()
    } catch (err) {
      setError(errorMessage(err, 'Termin konnte nicht gespeichert werden.'))
    } finally {
      setSaving(false)
    }
  }

  async function remove(event: CalendarEvent) {
    if (event.read_only || deleting !== null) return
    const destination = event.external_calendar_id ? 'auch aus iCloud' : 'aus Alltagshelfer'
    if (!window.confirm('Termin "' + event.title + '" wirklich ' + destination + ' löschen?')) return
    setDeleting(event.id)
    setError('')
    try {
      await deleteCalendarEvent(event.id)
      setSyncNote('Termin gelöscht' + (event.external_calendar_id ? ' und aus iCloud entfernt.' : '.'))
      if (editing?.id === event.id) closeEditor()
      await load()
    } catch (err) {
      setError(errorMessage(err, 'Termin konnte nicht gelöscht werden.'))
    } finally {
      setDeleting(null)
    }
  }

  async function syncNow(integrationId: number) {
    if (syncing !== null) return
    setSyncing(integrationId)
    setSyncNote('')
    try {
      const result = await syncCalendarIntegration(integrationId)
      setSyncNote('Synchronisiert: ' + result.events_seen + ' Termine gelesen, ' +
        result.events_created + ' neu, ' + result.events_updated + ' aktualisiert.')
      await Promise.all([loadConnections(), load()])
    } catch (err) {
      setSyncNote(errorMessage(err, 'Synchronisierung fehlgeschlagen'))
      await loadConnections()
    } finally {
      setSyncing(null)
    }
  }

  async function toggleCalendar(calendar: ExternalCalendar) {
    setSyncNote('')
    try {
      const updated = await updateExternalCalendar(calendar.id, { enabled: !calendar.enabled })
      setExternal(current => current.map(c => c.id === updated.id ? updated : c))
      await load()
    } catch (err) { setSyncNote(errorMessage(err)) }
  }

  async function setDefault(calendar: ExternalCalendar) {
    if (!calendar.enabled || !calendar.writable) return
    setSyncNote('')
    try {
      await updateExternalCalendar(calendar.id, { is_default_target: true })
      await loadConnections()
      setSyncNote('Standard-Zielkalender: ' + calendar.name)
    } catch (err) { setSyncNote(errorMessage(err)) }
  }

  function selectDay(offset: number) { setSelected(d => addDays(d, offset)) }

  const writableCalendars = external.filter(c => c.enabled && c.writable &&
    integrations.some(i => i.id === c.integration_id && i.enabled))

  return <div className="ah-page ah17-calendar">
    <div className="ah-page-heading">
      <div>
        <span className="ah-kicker">DEIN ZEITPLAN</span>
        <h1>Mein <em>Kalender.</em></h1>
        <p>Termine in Alltagshelfer erstellen und direkt mit iCloud synchronisieren.</p>
      </div>
      <button className="ah-primary-action" type="button" onClick={openCreate}>
        <Icon name="plus" size={18}/> Neuer Termin
      </button>
    </div>

    <section className="ah-card ah-calendar-strip">
      <div className="ah-section-heading">
        <div><span className="ah-card-kicker">AUSGEWÄHLTER TAG</span><h2>{displayDate(selected)}</h2></div>
        <div className="ah-calendar-arrows">
          <button className="ah-icon-btn" type="button" aria-label="Vorheriger Tag" onClick={() => selectDay(-1)}>‹</button>
          <button className="ah-secondary-action" type="button" onClick={() => setSelected(new Date())}>Heute</button>
          <button className="ah-icon-btn" type="button" aria-label="Nächster Tag" onClick={() => selectDay(1)}>›</button>
        </div>
      </div>
      <div className="ah-week-strip">
        {Array.from({ length: 7 }, (_, i) => addDays(selected, i - 3)).map(date =>
          <button type="button" key={dayKey(date)} onClick={() => setSelected(date)}
            className={dayKey(date) === key ? 'is-selected' : ''}>
            <small>{displayDate(date, { weekday: 'short' })}</small><b>{date.getDate()}</b>
          </button>)}
      </div>
    </section>

    {editorOpen && <form className="ah-card ah-creation-form ah17-editor" onSubmit={event => void save(event)}>
      <div className="ah-section-heading"><div>
        <span className="ah-card-kicker">{editing ? 'TERMIN BEARBEITEN' : 'NEUER TERMIN'}</span>
        <h2>{editing ? editing.title : 'Termin erstellen'}</h2>
      </div><button type="button" className="ah-icon-btn" aria-label="Schließen" onClick={closeEditor}>×</button></div>
      <label>Bezeichnung
        <input required maxLength={300} value={draft.title}
          onChange={event => setField('title', event.target.value)}
          placeholder="Was steht an?"/>
      </label>
      <label className="ah17-all-day">
        <input type="checkbox" checked={draft.allDay}
          onChange={event => changeAllDay(event.target.checked)}/>
        Ganztägiger Termin
      </label>
      <div className="ah-fields-2">
        <label>Beginn
          <input type={draft.allDay ? 'date' : 'datetime-local'} required value={draft.start}
            onChange={event => setField('start', event.target.value)}/>
        </label>
        <label>{draft.allDay ? 'Letzter Tag (einschließlich)' : 'Ende'}
          <input type={draft.allDay ? 'date' : 'datetime-local'} required value={draft.end}
            onChange={event => setField('end', event.target.value)}/>
        </label>
      </div>
      <label>Ort (optional)
        <input maxLength={300} value={draft.location}
          onChange={event => setField('location', event.target.value)}
          placeholder="Adresse oder Treffpunkt"/>
      </label>
      <label>Beschreibung (optional)
        <textarea rows={3} maxLength={10000} value={draft.description}
          onChange={event => setField('description', event.target.value)}
          placeholder="Weitere Informationen zum Termin"/>
      </label>
      {!editing && <label>Speichern in
        <select value={draft.target} onChange={event => setField('target', event.target.value)}>
          <option value="local">Nur Alltagshelfer</option>
          {writableCalendars.map(c => <option value={String(c.id)} key={c.id}>
            iCloud · {c.name}{c.is_default_target ? ' (Standard)' : ''}
          </option>)}
        </select>
      </label>}
      {editing && <p className="ah-muted ah17-editor-target">
        {editing.external_calendar_id
          ? 'iCloud · ' + (editing.external_calendar_name || 'Kalender') +
            ' – Änderungen werden direkt an iCloud übertragen.'
          : 'Lokaler Termin in Alltagshelfer'}
      </p>}
      {!editing && draft.target !== 'local' && <p className="ah-muted">
        Der Termin wird direkt in iCloud angelegt und erscheint anschließend auch auf deinen Apple-Geräten.
      </p>}
      {error && <p className="ah-notice ah-error" role="alert">{error}</p>}
      <div className="ah-form-actions">
        <button type="button" className="ah-secondary-action" onClick={closeEditor}>Abbrechen</button>
        <button type="submit" className="ah-primary-action" disabled={saving || !draft.title.trim()}>
          {saving ? 'Speichern …' : editing ? 'Änderungen speichern' : 'Termin erstellen'}
        </button>
      </div>
    </form>}

    {!editorOpen && error && <div className="ah-notice ah-error" role="alert">{error}</div>}

    <section className="ah-card ah-calendar-connections">
      <div className="ah-section-heading">
        <div><span className="ah-card-kicker">SYNCHRONISIERUNG</span><h2>Verbundene Kalender</h2></div>
        <button type="button" className="ah-secondary-action" onClick={() => setDetailsOpen(open => !open)}
          aria-expanded={detailsOpen}>{detailsOpen ? 'Weniger' : 'Details anzeigen'}</button>
      </div>
      <p className="ah-muted">
        iCloud-Kalender aus deinem Apple-Account werden synchronisiert.
        Microsoft-365-/Exchange-Kalender in der Apple-Kalender-App benötigen eine eigene Anbindung.
      </p>
      {integrations.length === 0 && <p className="ah-muted">Keine iCloud-Verbindung gefunden. Prüfe deine bestehende Einrichtung.</p>}
      {integrations.map(link => <div key={link.id} className="ah-calendar-connection">
        <div><b>{link.label} <span className="ah-muted">({link.provider})</span></b>
          <small>{link.enabled ? 'Aktiv' : 'Deaktiviert'} · Letzter Erfolg: {link.last_success_at
            ? new Date(link.last_success_at).toLocaleString('de-DE') : 'Noch keiner'}</small>
          {link.last_error && <small className="ah-calendar-sync-error">Fehler: {link.last_error}</small>}
        </div>
        <button type="button" className="ah-secondary-action" disabled={syncing !== null}
          onClick={() => void syncNow(link.id)}>
          {syncing === link.id ? 'Synchronisiert …' : 'Jetzt synchronisieren'}
        </button>
      </div>)}
      {syncNote && <p className="ah-notice" role="status">{syncNote}</p>}
      {detailsOpen && <div className="ah-calendar-source-list">
        <h3>Einbezogene iCloud-Kalender</h3>
        {external.map(cal => <div className="ah17-source-row" key={cal.id}>
          <label className="ah-calendar-source">
            <input type="checkbox" checked={cal.enabled} onChange={() => void toggleCalendar(cal)}/>
            <span>{cal.name}<small>{cal.enabled
              ? cal.writable ? 'Lesen und Schreiben' : 'Nur Lesen'
              : 'Deaktiviert – Daten bleiben gespeichert'}</small></span>
          </label>
          {cal.enabled && cal.writable && <button type="button"
            className={cal.is_default_target ? 'ah17-default is-default' : 'ah17-default'}
            disabled={cal.is_default_target}
            onClick={() => void setDefault(cal)}>
            {cal.is_default_target ? 'Standard' : 'Als Standard'}
          </button>}
        </div>)}
        {external.length === 0 && <p className="ah-muted">Keine Einzelkalender gefunden.</p>}
      </div>}
    </section>

    <section className="ah-card">
      <div className="ah-section-heading">
        <div><span className="ah-card-kicker">ALLE TERMINE</span>
          <h2>{events.length} {events.length === 1 ? 'Termin' : 'Termine'}</h2></div>
        <Icon name="calendar" size={20}/>
      </div>
      {loading && <p className="ah-muted">Kalender wird geladen ...</p>}
      {!loading && events.length === 0 && <div className="ah-empty">
        <Icon name="calendar" size={28}/><p>Für diesen Tag sind keine Termine eingetragen.</p>
      </div>}
      <div className="ah-event-list">
        {events.map(event => <div key={event.id} className="ah-event ah17-event">
          <div className="ah-event-time">{event.all_day ? 'Ganztag' : clock(event.start_at)}</div>
          <div className="ah-event-line"/>
          <div className="ah-event-content">
            <b>{event.title}</b>
            <small>{event.all_day ? 'Ganztägiger Termin' : clock(event.start_at) + '–' + clock(event.end_at)}
              {' · '}{event.external_calendar_name || (event.source === 'apple' ? 'iCloud' : 'Alltagshelfer')}
            </small>
            {event.location && <small>{event.location}</small>}
            {event.read_only && <small className="ah17-readonly">Serien, Einladungen oder schreibgeschützte Termine bitte in Apple Kalender ändern</small>}
          </div>
          {!event.read_only && <div className="ah17-actions">
            <button type="button" className="ah-secondary-action"
              disabled={deleting !== null} onClick={() => openEdit(event)}
              aria-label={'Termin ' + event.title + ' bearbeiten'}>Bearbeiten</button>
            <button type="button" className="ah-icon-btn ah17-delete"
              disabled={deleting !== null} onClick={() => void remove(event)}
              aria-label={'Termin ' + event.title + ' löschen'}>
              <Icon name="trash" size={16}/>
            </button>
          </div>}
        </div>)}
      </div>
    </section>
  </div>
}
