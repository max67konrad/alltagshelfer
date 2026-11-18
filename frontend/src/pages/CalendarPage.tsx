import {
  useEffect,
  useMemo,
  useState,
} from 'react'

import {
  Link,
} from 'react-router'

import {
  applyDayPlan,
  connectICloudCalendar,
  createCalendarEvent,
  createDayPlan,
  deleteCalendarEvent,
  disconnectCalendarIntegration,
  getCalendarDay,
  getCalendarEvents,
  getCalendarIntegrations,
  getCalendarPreferences,
  getExternalCalendars,
  syncCalendarIntegration,
  updateCalendarEvent,
  updateCalendarIntegration,
  updateCalendarPreferences,
  updateExternalCalendar,
} from '../calendarApi'

import {
  getProjects,
} from '../projectApi'

import type {
  CalendarDay,
  CalendarEvent,
  CalendarIntegration,
  CalendarPreference,
  ExternalCalendar,
  Project,
} from '../types'


function dateKey(date: Date): string {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

function parseDateKey(value: string): Date {
  const [year, month, day] = value.split('-').map(Number)
  return new Date(year, month - 1, day, 12, 0, 0, 0)
}

function addDays(value: string, amount: number): string {
  const date = parseDateKey(value)
  date.setDate(date.getDate() + amount)
  return dateKey(date)
}

function mondayOf(value: string): Date {
  const date = parseDateKey(value)
  const weekday = date.getDay()
  const shift = weekday === 0 ? -6 : 1 - weekday
  date.setDate(date.getDate() + shift)
  date.setHours(0, 0, 0, 0)
  return date
}

function localDateTimeInput(value: string): string {
  const date = new Date(value)
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  const hour = String(date.getHours()).padStart(2, '0')
  const minute = String(date.getMinutes()).padStart(2, '0')
  return `${year}-${month}-${day}T${hour}:${minute}`
}

function formatTime(value: string): string {
  return new Intl.DateTimeFormat('de-DE', {
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(value))
}

function formatDayTitle(value: string): string {
  return new Intl.DateTimeFormat('de-DE', {
    weekday: 'long',
    day: '2-digit',
    month: 'long',
    year: 'numeric',
  }).format(parseDateKey(value))
}

function formatDue(value: string | null): string {
  if (!value) return 'ohne Termin'
  return new Intl.DateTimeFormat('de-DE', {
    dateStyle: 'short',
    timeStyle: 'short',
  }).format(new Date(value))
}

function sameLocalDate(iso: string, target: Date): boolean {
  const date = new Date(iso)
  return date.getFullYear() === target.getFullYear()
    && date.getMonth() === target.getMonth()
    && date.getDate() === target.getDate()
}

function defaultStart(selectedDate: string): string {
  const now = new Date()
  const selected = parseDateKey(selectedDate)
  const isToday = dateKey(now) === selectedDate
  let hour = isToday ? Math.max(now.getHours() + 1, 9) : 9
  if (hour > 21) hour = 18
  selected.setHours(hour, 0, 0, 0)
  return localDateTimeInput(selected.toISOString())
}

function defaultEnd(startValue: string): string {
  const start = new Date(startValue)
  start.setHours(start.getHours() + 1)
  return localDateTimeInput(start.toISOString())
}


export default function CalendarPage() {
  const [selectedDate, setSelectedDate] = useState(dateKey(new Date()))
  const [preference, setPreference] = useState<CalendarPreference | null>(null)
  const [day, setDay] = useState<CalendarDay | null>(null)
  const [weekEvents, setWeekEvents] = useState<CalendarEvent[]>([])
  const [projects, setProjects] = useState<Project[]>([])
  const [integrations, setIntegrations] = useState<CalendarIntegration[]>([])
  const [externalCalendars, setExternalCalendars] = useState<ExternalCalendar[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  const [showEventForm, setShowEventForm] = useState(false)
  const [editingEventId, setEditingEventId] = useState<number | null>(null)
  const [eventTitle, setEventTitle] = useState('')
  const [eventDescription, setEventDescription] = useState('')
  const [eventLocation, setEventLocation] = useState('')
  const [eventStart, setEventStart] = useState(defaultStart(selectedDate))
  const [eventEnd, setEventEnd] = useState(defaultEnd(defaultStart(selectedDate)))
  const [eventAllDay, setEventAllDay] = useState(false)
  const [eventProjectId, setEventProjectId] = useState('')
  const [eventExternalCalendarId, setEventExternalCalendarId] = useState('')
  const [savingEvent, setSavingEvent] = useState(false)

  const [icloudUsername, setIcloudUsername] = useState('')
  const [icloudPassword, setIcloudPassword] = useState('')
  const [connectingCalendar, setConnectingCalendar] = useState(false)
  const [syncingIntegrationId, setSyncingIntegrationId] = useState<number | null>(null)
  const [calendarConnectionOpen, setCalendarConnectionOpen] = useState(false)

  const [planInstruction, setPlanInstruction] = useState('')
  const [planning, setPlanning] = useState(false)
  const [applyingPlan, setApplyingPlan] = useState(false)
  const [savingPrefs, setSavingPrefs] = useState(false)

  const weekDays = useMemo(() => {
    const monday = mondayOf(selectedDate)
    return Array.from({ length: 7 }, (_, index) => {
      const date = new Date(monday)
      date.setDate(monday.getDate() + index)
      return date
    })
  }, [selectedDate])

  async function loadBase() {
    try {
      const [prefData, projectData, integrationData, externalCalendarData] = await Promise.all([
        getCalendarPreferences(),
        getProjects(),
        getCalendarIntegrations(),
        getExternalCalendars(),
      ])
      setPreference(prefData)
      setProjects(projectData)
      setIntegrations(integrationData)
      setExternalCalendars(externalCalendarData)
      if (!eventExternalCalendarId && prefData.default_external_calendar_id) {
        setEventExternalCalendarId(String(prefData.default_external_calendar_id))
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Kalender konnte nicht geladen werden.')
    }
  }

  async function loadSelectedDay() {
    setError(null)
    try {
      const monday = mondayOf(selectedDate)
      const nextMonday = new Date(monday)
      nextMonday.setDate(monday.getDate() + 7)
      const [dayData, weekData] = await Promise.all([
        getCalendarDay(selectedDate),
        getCalendarEvents(monday.toISOString(), nextMonday.toISOString()),
      ])
      setDay(dayData)
      setWeekEvents(weekData)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Tag konnte nicht geladen werden.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadBase()
  }, [])

  useEffect(() => {
    setLoading(true)
    void loadSelectedDay()
  }, [selectedDate])

  function resetEventForm(date = selectedDate) {
    const start = defaultStart(date)
    setEditingEventId(null)
    setEventTitle('')
    setEventDescription('')
    setEventLocation('')
    setEventStart(start)
    setEventEnd(defaultEnd(start))
    setEventAllDay(false)
    setEventProjectId('')
    setEventExternalCalendarId(
      preference?.default_external_calendar_id
        ? String(preference.default_external_calendar_id)
        : '',
    )
  }

  function startEditing(event: CalendarEvent) {
    setEditingEventId(event.id)
    setEventTitle(event.title)
    setEventDescription(event.description ?? '')
    setEventLocation(event.location ?? '')
    setEventStart(localDateTimeInput(event.start_at))
    setEventEnd(localDateTimeInput(event.end_at))
    setEventAllDay(event.all_day)
    setEventProjectId(event.project_id ? String(event.project_id) : '')
    setEventExternalCalendarId(event.external_calendar_id ? String(event.external_calendar_id) : '')
    setShowEventForm(true)
  }

  async function handleSaveEvent() {
    if (!eventTitle.trim() || savingEvent) return
    setSavingEvent(true)
    setError(null)
    setNotice(null)
    try {
      let start = new Date(eventStart)
      let end = new Date(eventEnd)
      if (eventAllDay) {
        const base = parseDateKey(eventStart.slice(0, 10))
        base.setHours(0, 0, 0, 0)
        start = base
        end = new Date(base)
        end.setDate(end.getDate() + 1)
      }
      const payload = {
        title: eventTitle.trim(),
        description: eventDescription.trim() || null,
        start_at: start.toISOString(),
        end_at: end.toISOString(),
        all_day: eventAllDay,
        location: eventLocation.trim() || null,
        project_id: eventProjectId ? Number(eventProjectId) : null,
        external_calendar_id: eventExternalCalendarId ? Number(eventExternalCalendarId) : null,
      }
      if (editingEventId) {
        await updateCalendarEvent(editingEventId, payload)
        setNotice('Termin aktualisiert.')
      } else {
        await createCalendarEvent(payload)
        setNotice('Termin gespeichert.')
      }
      setShowEventForm(false)
      resetEventForm()
      await loadSelectedDay()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Termin konnte nicht gespeichert werden.')
    } finally {
      setSavingEvent(false)
    }
  }

  async function handleDeleteEvent(event: CalendarEvent) {
    if (!window.confirm(`Termin "${event.title}" wirklich löschen?`)) return
    try {
      await deleteCalendarEvent(event.id)
      setNotice('Termin gelöscht.')
      await loadSelectedDay()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Termin konnte nicht gelöscht werden.')
    }
  }

  async function handlePlan() {
    if (planning) return
    setPlanning(true)
    setError(null)
    setNotice(null)
    try {
      await createDayPlan(selectedDate, planInstruction)
      await loadSelectedDay()
      setNotice('Tagesplan erstellt. Prüfe ihn und übernimm nur die Fokusblöcke, die passen.')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Tagesplan konnte nicht erstellt werden.')
    } finally {
      setPlanning(false)
    }
  }

  async function handleApplyPlan() {
    if (!day?.plan || applyingPlan) return
    setApplyingPlan(true)
    setError(null)
    try {
      const created = await applyDayPlan(day.plan.id)
      await loadSelectedDay()
      setNotice(`${created.length} Fokusblöcke sind jetzt im Kalender.`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Plan konnte nicht übernommen werden.')
    } finally {
      setApplyingPlan(false)
    }
  }

  async function handleSavePreferences() {
    if (!preference || savingPrefs) return
    setSavingPrefs(true)
    setError(null)
    try {
      const updated = await updateCalendarPreferences({
        timezone: preference.timezone,
        day_start: preference.day_start,
        day_end: preference.day_end,
        default_focus_minutes: preference.default_focus_minutes,
        default_external_calendar_id: preference.default_external_calendar_id,
      })
      setPreference(updated)
      setNotice('Kalender-Einstellungen gespeichert.')
      await loadSelectedDay()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Einstellungen konnten nicht gespeichert werden.')
    } finally {
      setSavingPrefs(false)
    }
  }

  async function refreshConnections() {
    const [integrationData, externalCalendarData, prefData] = await Promise.all([
      getCalendarIntegrations(),
      getExternalCalendars(),
      getCalendarPreferences(),
    ])
    setIntegrations(integrationData)
    setExternalCalendars(externalCalendarData)
    setPreference(prefData)
    if (prefData.default_external_calendar_id) {
      setEventExternalCalendarId(String(prefData.default_external_calendar_id))
    } else {
      setEventExternalCalendarId('')
    }
  }

  async function handleConnectICloud() {
    if (!icloudUsername.trim() || !icloudPassword || connectingCalendar) return
    setConnectingCalendar(true)
    setError(null)
    setNotice(null)
    try {
      await connectICloudCalendar({
        username: icloudUsername.trim(),
        password: icloudPassword,
        label: 'iCloud',
      })
      setIcloudPassword('')
      await refreshConnections()
      await loadSelectedDay()
      setNotice('iCloud-Kalender verbunden und erstmals synchronisiert.')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'iCloud konnte nicht verbunden werden.')
    } finally {
      setConnectingCalendar(false)
    }
  }

  async function handleSyncIntegration(integrationId: number) {
    if (syncingIntegrationId !== null) return
    setSyncingIntegrationId(integrationId)
    setError(null)
    setNotice(null)
    try {
      const result = await syncCalendarIntegration(integrationId)
      await refreshConnections()
      await loadSelectedDay()
      setNotice(
        `Kalender synchronisiert: ${result.events_seen} Termine gelesen, ${result.events_created} neu, ${result.events_updated} aktualisiert.`,
      )
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Kalender-Synchronisierung fehlgeschlagen.')
    } finally {
      setSyncingIntegrationId(null)
    }
  }

  async function handleDisconnectIntegration(integration: CalendarIntegration) {
    if (!window.confirm(`Kalender-Verbindung "${integration.label}" wirklich trennen? Externe Termine verschwinden nur aus dem Assistant, nicht aus iCloud.`)) return
    setError(null)
    try {
      await disconnectCalendarIntegration(integration.id)
      await refreshConnections()
      await loadSelectedDay()
      setNotice('Kalender-Verbindung getrennt. iCloud selbst wurde nicht verändert.')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Kalender-Verbindung konnte nicht getrennt werden.')
    }
  }

  async function handleCalendarEnabled(calendar: ExternalCalendar, enabled: boolean) {
    setError(null)
    try {
      await updateExternalCalendar(calendar.id, { enabled })
      await refreshConnections()
      if (enabled) {
        await handleSyncIntegration(calendar.integration_id)
      } else {
        await loadSelectedDay()
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Kalender konnte nicht aktualisiert werden.')
    }
  }

  async function handleDefaultCalendar(calendar: ExternalCalendar) {
    setError(null)
    try {
      await updateExternalCalendar(calendar.id, { is_default_target: true })
      await refreshConnections()
      setEventExternalCalendarId(String(calendar.id))
      setNotice(`"${calendar.name}" ist jetzt der Standard-Zielkalender.`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Standardkalender konnte nicht gesetzt werden.')
    }
  }

  const selectedEvents = day?.events ?? []
  const selectedTasks = day?.tasks ?? []
  const selectedReminders = day?.reminders ?? []
  const appleIntegration = integrations.find((item) => item.provider === 'apple') ?? null
  const appleCalendars = appleIntegration
    ? externalCalendars.filter((item) => item.integration_id === appleIntegration.id)
    : []
  const enabledExternalCalendars = externalCalendars.filter((item) => item.enabled)

  return (
    <div className="calendar-page">
      <div className="page-heading calendar-heading">
        <div>
          <span className="eyebrow">ZEIT & PLANUNG</span>
          <h1>Kalender</h1>
          <p>Termine, Aufgaben und Erinnerungen gemeinsam planen – mit KI-Unterstützung für freie Zeit.</p>
        </div>
        <div className="calendar-heading-actions">
          <button
            className="secondary"
            onClick={() => setSelectedDate(dateKey(new Date()))}
          >
            Heute
          </button>
          <button
            className="primary"
            onClick={() => {
              resetEventForm()
              setShowEventForm(true)
            }}
          >
            + Termin
          </button>
        </div>
      </div>

      {error && <div className="banner error">{error}</div>}
      {notice && <div className="banner notice">{notice}</div>}

      <section className="calendar-connect-card panel-card">
        <button
          type="button"
          className="calendar-connect-summary"
          onClick={() => setCalendarConnectionOpen((current) => !current)}
        >
          <div>
            <span className="eyebrow">KALENDER-HUB</span>
            <strong>🔗 Apple Kalender verbinden</strong>
            <small>
              {appleIntegration
                ? `${appleCalendars.filter((item) => item.enabled).length} iCloud-Kalender aktiv · automatische Synchronisierung`
                : 'iCloud-Termine mit Tagesplanung, Memory und Daily Brief verbinden'}
            </small>
          </div>
          <span>{calendarConnectionOpen ? '⌃' : '⌄'}</span>
        </button>

        {calendarConnectionOpen && (
          <div className="calendar-connect-body">
            {!appleIntegration ? (
              <>
                <div className="calendar-connect-intro">
                  <div>☁️</div>
                  <div>
                    <strong>iCloud über CalDAV</strong>
                    <p>
                      Verwende deine Apple-Account-E-Mail und ein App-spezifisches Passwort.
                      Dein normales Apple-Passwort wird hier nicht verwendet. Das Passwort wird
                      verschlüsselt in PostgreSQL gespeichert und nie wieder im Browser angezeigt.
                    </p>
                    <a href="https://account.apple.com" target="_blank" rel="noreferrer">
                      Apple Account öffnen ↗
                    </a>
                  </div>
                </div>
                <div className="calendar-connect-form">
                  <label>
                    <span>Apple-Account-E-Mail</span>
                    <input
                      type="email"
                      value={icloudUsername}
                      onChange={(event) => setIcloudUsername(event.target.value)}
                      placeholder="name@icloud.com oder Apple-Account-Adresse"
                      autoComplete="username"
                    />
                  </label>
                  <label>
                    <span>App-spezifisches Passwort</span>
                    <input
                      type="password"
                      value={icloudPassword}
                      onChange={(event) => setIcloudPassword(event.target.value)}
                      placeholder="xxxx-xxxx-xxxx-xxxx"
                      autoComplete="new-password"
                    />
                  </label>
                  <button
                    className="primary"
                    disabled={connectingCalendar || !icloudUsername.trim() || !icloudPassword}
                    onClick={() => void handleConnectICloud()}
                  >
                    {connectingCalendar ? 'Verbinde iCloud ...' : '☁️ iCloud verbinden'}
                  </button>
                </div>
              </>
            ) : (
              <>
                <div className="calendar-integration-head">
                  <div>
                    <div className="calendar-integration-title">
                      <span className={`connection-dot ${appleIntegration.last_error ? 'error' : ''}`} />
                      <strong>{appleIntegration.label}</strong>
                      <span className="calendar-source-badge">Apple / iCloud</span>
                    </div>
                    <p className="muted">{appleIntegration.username}</p>
                    <small className="muted">
                      {appleIntegration.last_success_at
                        ? `Letzter erfolgreicher Sync: ${new Intl.DateTimeFormat('de-DE', { dateStyle: 'short', timeStyle: 'short' }).format(new Date(appleIntegration.last_success_at))}`
                        : 'Noch keine erfolgreiche Synchronisierung'}
                    </small>
                  </div>
                  <div className="calendar-integration-actions">
                    <select
                      value={appleIntegration.sync_interval_minutes}
                      onChange={async (event) => {
                        await updateCalendarIntegration(appleIntegration.id, { sync_interval_minutes: Number(event.target.value) })
                        await refreshConnections()
                      }}
                    >
                      <option value={5}>alle 5 Min.</option>
                      <option value={15}>alle 15 Min.</option>
                      <option value={30}>alle 30 Min.</option>
                      <option value={60}>stündlich</option>
                    </select>
                    <button
                      className="secondary"
                      disabled={syncingIntegrationId !== null}
                      onClick={() => void handleSyncIntegration(appleIntegration.id)}
                    >
                      {syncingIntegrationId === appleIntegration.id ? 'Synchronisiere ...' : '↻ Jetzt synchronisieren'}
                    </button>
                    <button className="danger" onClick={() => void handleDisconnectIntegration(appleIntegration)}>
                      Trennen
                    </button>
                  </div>
                </div>

                {appleIntegration.last_error && (
                  <div className="calendar-sync-error">⚠ {appleIntegration.last_error}</div>
                )}

                <div className="external-calendar-list">
                  <div className="section-heading compact">
                    <h3>iCloud-Kalender</h3>
                    <span>{appleCalendars.length}</span>
                  </div>
                  {appleCalendars.map((calendar) => (
                    <div key={calendar.id} className="external-calendar-row">
                      <label>
                        <input
                          type="checkbox"
                          checked={calendar.enabled}
                          onChange={(event) => void handleCalendarEnabled(calendar, event.target.checked)}
                        />
                        <span>
                          <strong>{calendar.name}</strong>
                          <small>{calendar.writable ? 'Lesen & neue Assistant-Termine schreiben' : 'Nur lesen'}</small>
                        </span>
                      </label>
                      <button
                        className={calendar.is_default_target ? 'secondary active' : 'secondary'}
                        disabled={!calendar.enabled || !calendar.writable}
                        onClick={() => void handleDefaultCalendar(calendar)}
                      >
                        {calendar.is_default_target ? '✓ Standardziel' : 'Als Standard'}
                      </button>
                    </div>
                  ))}
                </div>

                <p className="muted small-text">
                  Bereits in Apple angelegte Termine werden im Assistant schreibgeschützt gespiegelt.
                  Neue Termine, die du im Assistant in einen iCloud-Kalender schreibst, können hier auch bearbeitet und gelöscht werden.
                </p>
              </>
            )}
          </div>
        )}
      </section>

      <div className="calendar-week-strip">
        {weekDays.map((weekDay) => {
          const key = dateKey(weekDay)
          const count = weekEvents.filter((event) => sameLocalDate(event.start_at, weekDay)).length
          const isToday = key === dateKey(new Date())
          return (
            <button
              key={key}
              className={`calendar-week-day ${selectedDate === key ? 'active' : ''} ${isToday ? 'today' : ''}`}
              onClick={() => setSelectedDate(key)}
            >
              <span>{new Intl.DateTimeFormat('de-DE', { weekday: 'short' }).format(weekDay)}</span>
              <strong>{weekDay.getDate()}</strong>
              <small>{count ? `${count} Termin${count === 1 ? '' : 'e'}` : 'frei'}</small>
            </button>
          )
        })}
      </div>

      <div className="calendar-date-navigation">
        <button className="secondary" onClick={() => setSelectedDate(addDays(selectedDate, -1))}>←</button>
        <div>
          <span className="eyebrow">AUSGEWÄHLTER TAG</span>
          <h2>{formatDayTitle(selectedDate)}</h2>
        </div>
        <button className="secondary" onClick={() => setSelectedDate(addDays(selectedDate, 1))}>→</button>
      </div>

      {showEventForm && (
        <section className="calendar-event-form panel-card">
          <div className="section-heading">
            <div>
              <span className="eyebrow">TERMIN</span>
              <h2>{editingEventId ? 'Termin bearbeiten' : 'Neuen Termin eintragen'}</h2>
            </div>
            <button
              className="secondary"
              onClick={() => {
                setShowEventForm(false)
                resetEventForm()
              }}
            >
              Schließen
            </button>
          </div>

          <div className="calendar-form-grid">
            <label className="wide">
              <span>Titel</span>
              <input value={eventTitle} onChange={(event) => setEventTitle(event.target.value)} placeholder="z. B. Zahnarzt oder Fokuszeit" />
            </label>
            <label>
              <span>Start</span>
              <input type="datetime-local" value={eventStart} onChange={(event) => setEventStart(event.target.value)} disabled={eventAllDay} />
            </label>
            <label>
              <span>Ende</span>
              <input type="datetime-local" value={eventEnd} onChange={(event) => setEventEnd(event.target.value)} disabled={eventAllDay} />
            </label>
            <label>
              <span>Ort</span>
              <input value={eventLocation} onChange={(event) => setEventLocation(event.target.value)} placeholder="optional" />
            </label>
            <label>
              <span>Projekt</span>
              <select value={eventProjectId} onChange={(event) => setEventProjectId(event.target.value)}>
                <option value="">Kein Projekt</option>
                {projects.filter((project) => project.status !== 'archived').map((project) => (
                  <option key={project.id} value={project.id}>{project.title}</option>
                ))}
              </select>
            </label>
            {!editingEventId && (
              <label>
                <span>Zielkalender</span>
                <select value={eventExternalCalendarId} onChange={(event) => setEventExternalCalendarId(event.target.value)}>
                  <option value="">Assistant intern</option>
                  {enabledExternalCalendars.filter((calendar) => calendar.writable).map((calendar) => (
                    <option key={calendar.id} value={calendar.id}>☁ {calendar.name}</option>
                  ))}
                </select>
              </label>
            )}
            <label className="wide">
              <span>Beschreibung</span>
              <textarea value={eventDescription} onChange={(event) => setEventDescription(event.target.value)} rows={3} placeholder="optional" />
            </label>
            <label className="calendar-checkbox">
              <input
                type="checkbox"
                checked={eventAllDay}
                onChange={(event) => {
                  setEventAllDay(event.target.checked)
                  if (event.target.checked) {
                    setEventStart(`${selectedDate}T00:00`)
                    setEventEnd(`${selectedDate}T23:59`)
                  }
                }}
              />
              Ganztägiger Termin
            </label>
          </div>
          <button className="primary" disabled={savingEvent || !eventTitle.trim()} onClick={handleSaveEvent}>
            {savingEvent ? 'Speichere ...' : editingEventId ? 'Änderungen speichern' : 'Termin speichern'}
          </button>
        </section>
      )}

      <div className="calendar-main-grid">
        <section className="calendar-agenda panel-card">
          <div className="section-heading">
            <div>
              <span className="eyebrow">AGENDA</span>
              <h2>Feste Termine</h2>
            </div>
            <span>{selectedEvents.length}</span>
          </div>

          {loading && <p className="muted">Lade Kalender ...</p>}
          {!loading && selectedEvents.length === 0 && (
            <div className="calendar-empty-slot">
              <strong>Noch keine festen Termine.</strong>
              <p>Der Tag hat aktuell viel freie Fläche für Aufgaben oder Fokusblöcke.</p>
            </div>
          )}

          <div className="calendar-event-list">
            {selectedEvents.map((event) => (
              <article key={event.id} className={`calendar-event-card ${event.source === 'planner' ? 'planner' : ''} ${event.source === 'apple' ? 'external' : ''}`}>
                <div className="calendar-event-time">
                  {event.all_day ? 'Ganztägig' : `${formatTime(event.start_at)}–${formatTime(event.end_at)}`}
                </div>
                <div className="calendar-event-body">
                  <strong>{event.title}</strong>
                  {event.location && <small>📍 {event.location}</small>}
                  {event.project_title && <Link to={`/projects/${event.project_id}`}>🔨 {event.project_title}</Link>}
                  {event.task_title && <Link to={`/tasks?task=${event.task_id}`}>✅ {event.task_title}</Link>}
                  {event.description && <p>{event.description}</p>}
                  {event.source === 'planner' && <span className="calendar-source-badge">KI-Fokusblock</span>}
                  {event.source === 'apple' && (
                    <span className="calendar-source-badge external-badge">
                      ☁ iCloud{event.external_calendar_name ? ` · ${event.external_calendar_name}` : ''}
                    </span>
                  )}
                </div>
                <div className="calendar-event-actions">
                  {event.read_only ? (
                    <span className="calendar-readonly" title="Externen Termin in Apple Kalender bearbeiten">🔒</span>
                  ) : (
                    <>
                      <button className="secondary" onClick={() => startEditing(event)}>✏</button>
                      <button className="danger" onClick={() => void handleDeleteEvent(event)}>×</button>
                    </>
                  )}
                </div>
              </article>
            ))}
          </div>

          <div className="calendar-context-grid">
            <div>
              <div className="section-heading compact">
                <h3>✅ Relevante Aufgaben</h3>
                <Link to="/tasks">Alle →</Link>
              </div>
              <div className="calendar-context-list">
                {selectedTasks.slice(0, 8).map((task) => (
                  <Link key={task.id} to={`/tasks?task=${task.id}`} className="calendar-context-row">
                    <span className={`task-priority-dot ${task.priority}`} />
                    <div>
                      <strong>{task.title}</strong>
                      <small>{task.project_title} · {formatDue(task.due_date)}</small>
                    </div>
                    <span>{task.status === 'doing' ? '▶' : '○'}</span>
                  </Link>
                ))}
                {!selectedTasks.length && <p className="muted">Keine offenen Aufgaben.</p>}
              </div>
            </div>

            <div>
              <div className="section-heading compact">
                <h3>⏰ Erinnerungen</h3>
                <Link to="/reminders">Alle →</Link>
              </div>
              <div className="calendar-context-list">
                {selectedReminders.map((reminder) => (
                  <Link key={reminder.id} to="/reminders" className="calendar-context-row">
                    <span>⏰</span>
                    <div>
                      <strong>{reminder.title}</strong>
                      <small>{formatTime(reminder.due_at)}</small>
                    </div>
                  </Link>
                ))}
                {!selectedReminders.length && <p className="muted">Keine Erinnerungen an diesem Tag.</p>}
              </div>
            </div>
          </div>
        </section>

        <aside className="calendar-planner panel-card">
          <div className="section-heading">
            <div>
              <span className="eyebrow">KI-TAGESPLANER</span>
              <h2>Freie Zeit sinnvoll nutzen</h2>
            </div>
            <span>✨</span>
          </div>
          <p className="muted">
            Feste Termine bleiben unangetastet. Die KI priorisiert offene Aufgaben und plant nur in deine freie Zeit.
          </p>

          <textarea
            value={planInstruction}
            onChange={(event) => setPlanInstruction(event.target.value)}
            rows={4}
            placeholder="Optional, z. B. Ich will ab 18 Uhr maximal zwei konzentrierte Blöcke und danach Feierabend."
          />
          <button className="primary full-width" disabled={planning} onClick={handlePlan}>
            {planning ? 'Plane den Tag ...' : day?.plan ? '✨ Tag neu planen' : '✨ Tag planen'}
          </button>

          {day?.plan ? (
            <div className="day-plan-result">
              <p className="day-plan-summary">{day.plan.summary}</p>
              <div className="day-plan-items">
                {day.plan.items.map((item, index) => (
                  <div key={`${item.start}-${index}`} className={`day-plan-item ${item.kind}`}>
                    <div className="day-plan-time">{item.start}<span>–</span>{item.end}</div>
                    <div>
                      <strong>{item.kind === 'break' ? '☕ ' : item.kind === 'task' ? '✅ ' : item.kind === 'focus' ? '🎯 ' : '💡 '}{item.title}</strong>
                      <p>{item.reason}</p>
                      {item.task_id && <Link to={`/tasks?task=${item.task_id}`}>Aufgabe öffnen →</Link>}
                    </div>
                  </div>
                ))}
                {!day.plan.items.length && <p className="muted">Für diesen Tag wurden keine zusätzlichen Blöcke vorgeschlagen.</p>}
              </div>
              <button className="secondary full-width" disabled={applyingPlan || !day.plan.items.length} onClick={handleApplyPlan}>
                {applyingPlan ? 'Übernehme ...' : '📅 Fokusblöcke in Kalender übernehmen'}
              </button>
              <small className="muted">Pausen und Hinweise werden nicht als Termine angelegt. Mehrfaches Übernehmen erzeugt keine Duplikate.</small>
            </div>
          ) : (
            <div className="assistant-preview compact">
              <span>🤖</span>
              <div>
                <strong>Noch kein Tagesplan.</strong>
                <p>Die KI kombiniert Kalender, Aufgaben und Erinnerungen für den ausgewählten Tag.</p>
              </div>
            </div>
          )}

          {preference && (
            <details className="calendar-settings">
              <summary>⚙ Planungsrahmen</summary>
              <div className="calendar-settings-grid">
                <label>
                  <span>Zeitzone</span>
                  <input value={preference.timezone} onChange={(event) => setPreference({ ...preference, timezone: event.target.value })} />
                </label>
                <label>
                  <span>Tag startet</span>
                  <input type="time" value={preference.day_start} onChange={(event) => setPreference({ ...preference, day_start: event.target.value })} />
                </label>
                <label>
                  <span>Tag endet</span>
                  <input type="time" value={preference.day_end} onChange={(event) => setPreference({ ...preference, day_end: event.target.value })} />
                </label>
                <label>
                  <span>Fokusblock</span>
                  <select value={preference.default_focus_minutes} onChange={(event) => setPreference({ ...preference, default_focus_minutes: Number(event.target.value) })}>
                    <option value={30}>30 Minuten</option>
                    <option value={45}>45 Minuten</option>
                    <option value={60}>60 Minuten</option>
                    <option value={90}>90 Minuten</option>
                    <option value={120}>120 Minuten</option>
                  </select>
                </label>
                <label>
                  <span>Planer-Zielkalender</span>
                  <select
                    value={preference.default_external_calendar_id ?? ''}
                    onChange={(event) => setPreference({
                      ...preference,
                      default_external_calendar_id: event.target.value ? Number(event.target.value) : null,
                    })}
                  >
                    <option value="">Assistant intern</option>
                    {enabledExternalCalendars.filter((calendar) => calendar.writable).map((calendar) => (
                      <option key={calendar.id} value={calendar.id}>☁ {calendar.name}</option>
                    ))}
                  </select>
                </label>
              </div>
              <button className="secondary" disabled={savingPrefs} onClick={handleSavePreferences}>
                {savingPrefs ? 'Speichere ...' : 'Planungsrahmen speichern'}
              </button>
              <p className="muted small-text">
                Wenn ein iCloud-Ziel gewählt ist, werden übernommene KI-Fokusblöcke zusätzlich dort angelegt.
              </p>
            </details>
          )}
        </aside>
      </div>
    </div>
  )
}
