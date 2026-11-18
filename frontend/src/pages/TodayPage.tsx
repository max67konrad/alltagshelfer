import { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import { useAuth } from '../auth/AuthContext'
import { DATA_CHANGED_EVENT } from '../components/QuickCapture'
import { getCalendarEvents } from '../calendarApi'
import { getTasks, updateGlobalTask } from '../taskApi'
import { getReminders, updateReminder } from '../reminderApi'
import { loadHomePreferences, PREFERENCES_CHANGED } from '../preferences'
import type { HomePreferences } from '../preferences'
import type { CalendarEvent, GlobalTask, Reminder } from '../types'
import Icon from '../ui/Icon'
import { APP_VERSION } from '../version'
import { getProxmenuxSummary } from './proxmenuxApi'
import type { ProxmenuxSummary } from './proxmenuxApi'
import { addDays, clock, dayKey, displayDate, errorMessage, isDue, shortDate, snoozedUntil, startOfDay } from './dailyUtils'

const REFRESH_ON_RETURN_AFTER_MS = 3 * 60 * 1000

export default function TodayPage() {
  const { user } = useAuth()
  const [events, setEvents] = useState<CalendarEvent[]>([])
  const [tasks, setTasks] = useState<GlobalTask[]>([])
  const [reminders, setReminders] = useState<Reminder[]>([])
  const [monitor, setMonitor] = useState<ProxmenuxSummary | null>(null)
  const [prefs, setPrefs] = useState<HomePreferences>(loadHomePreferences)
  const [now, setNow] = useState(() => new Date())
  const [busy, setBusy] = useState(true)
  const [snoozingIds, setSnoozingIds] = useState<number[]>([])
  const [error, setError] = useState('')
  const [updated, setUpdated] = useState<Date | null>(null)
  const lastRefresh = useRef(0)
  const loading = useRef(false)

  const load = useCallback(async () => {
    if (loading.current) return
    loading.current = true
    setBusy(true)
    setError('')
    const current = new Date()
    const start = startOfDay(current)
    const end = addDays(start, 1)
    // ProxMenux is intentionally separate so a slow monitor cannot block the day view.
    if (loadHomePreferences().homelab) {
      void getProxmenuxSummary().then(setMonitor).catch(() => {})
    } else setMonitor(null)
    try {
      const [e, t, r] = await Promise.allSettled([
        getCalendarEvents(start.toISOString(), end.toISOString()),
        getTasks('personal'), getReminders(),
      ])
      if (e.status === 'fulfilled') setEvents(e.value)
      if (t.status === 'fulfilled') setTasks(t.value)
      if (r.status === 'fulfilled') setReminders(r.value)
      if ([e, t, r].some(x => x.status === 'rejected')) {
        setError('Einige Daten konnten nicht geladen werden. Falls du unterwegs bist, prüfe WireGuard und lade erneut.')
      }
    } finally {
      lastRefresh.current = Date.now()
      setUpdated(new Date())
      setNow(new Date())
      setBusy(false)
      loading.current = false
    }
  }, [])

  useEffect(() => {
    void load()
    const changed = () => { void load() }
    const preferences = () => {
      const next = loadHomePreferences()
      setPrefs(next)
      if (next.homelab) void getProxmenuxSummary().then(setMonitor).catch(() => {})
      else setMonitor(null)
    }
    const recheckOnReturn = () => {
      if (document.visibilityState === 'visible' && Date.now() - lastRefresh.current > REFRESH_ON_RETURN_AFTER_MS) void load()
    }
    const clockTick = () => { if (document.visibilityState === 'visible') setNow(new Date()) }
    const clockTimer = window.setInterval(clockTick, 60_000)
    window.addEventListener(DATA_CHANGED_EVENT, changed)
    window.addEventListener(PREFERENCES_CHANGED, preferences)
    document.addEventListener('visibilitychange', recheckOnReturn)
    window.addEventListener('focus', recheckOnReturn)
    return () => {
      window.clearInterval(clockTimer)
      window.removeEventListener(DATA_CHANGED_EVENT, changed)
      window.removeEventListener(PREFERENCES_CHANGED, preferences)
      document.removeEventListener('visibilitychange', recheckOnReturn)
      window.removeEventListener('focus', recheckOnReturn)
    }
  }, [load])

  async function complete(task: GlobalTask) {
    try { await updateGlobalTask(task.id, { status: 'done' }); setTasks(current => current.filter(x => x.id !== task.id)) }
    catch (err) { setError(errorMessage(err)) }
  }
  async function snooze(reminder: Reminder, minutes: number) {
    if (snoozingIds.includes(reminder.id)) return
    setSnoozingIds(ids => [...ids, reminder.id])
    try {
      const updated = await updateReminder(reminder.id, { due_at: snoozedUntil(reminder.due_at, minutes), status: 'pending' })
      setReminders(current => current.map(item => item.id === reminder.id ? updated : item))
    } catch (err) { setError(errorMessage(err)) }
    finally {setSnoozingIds(ids => ids.filter(id => id !== reminder.id))}
  }

  const hour = now.getHours()
  const hello = hour < 11 ? 'Guten Morgen' : hour < 18 ? 'Guten Tag' : 'Guten Abend'
  const pending = reminders.filter(x => x.status === 'pending').sort((a, b) => new Date(a.due_at).getTime() - new Date(b.due_at).getTime())
  const overdueReminders = pending.filter(item => new Date(item.due_at).getTime() <= now.getTime())
  const overdueTasks = tasks.filter(task => isDue(task.due_date))
  const upcoming = [...tasks].sort((a, b) => Number(isDue(b.due_date)) - Number(isDue(a.due_date)) ||
    new Date(a.due_date ?? '9999-01-01').getTime() - new Date(b.due_date ?? '9999-01-01').getTime()).slice(0, 4)
  // Only future starts qualify as the next appointment; ongoing events get their own label.
  const futureEvent = [...events].filter(event => new Date(event.start_at).getTime() > now.getTime())
    .sort((a, b) => new Date(a.start_at).getTime() - new Date(b.start_at).getTime())[0]
  const ongoingEvent = events.find(event => new Date(event.start_at).getTime() <= now.getTime() && new Date(event.end_at).getTime() > now.getTime())
  const nextEvent = ongoingEvent ?? futureEvent
  const health = monitor?.health?.severity ?? monitor?.health?.status ?? null

  return <div className="ah-page ah-today">
    <section className="ah-hero">
      <span className="ah-kicker"><span className="ah-kicker-line" /> {displayDate(now, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }).toUpperCase()}</span>
      <h1>{hello}, <em>{user?.username || 'du'}.</em></h1>
      <p>Dein Tag auf einen Blick. Halte Neues mit einem Fingertipp fest.</p>
      <div className="ah-quick-actions">
        <Link to="/?capture=task" className="ah-primary-action"><Icon name="plus" size={18}/> Schnell erfassen</Link>
        <Link to="/assistant" className="ah-secondary-action"><Icon name="sparkle" size={18}/> KI fragen</Link>
        <button type="button" className="ah-refresh-action" onClick={() => void load()} disabled={busy} aria-label="Tagesübersicht aktualisieren" title="Aktualisieren"><Icon name="activity" size={18}/></button>
      </div>
      {updated && <span className="ah-last-updated">Aktualisiert um {clock(updated.toISOString())}</span>}
    </section>

    {error && <div className="ah-notice ah-error" role="alert">{error} <button type="button" onClick={() => void load()}>Erneut laden</button></div>}
    <div className="ah-stat-grid">
      <Link className="ah-stat" to="/calendar"><span className="ah-stat-icon cyan"><Icon name="calendar" size={19}/></span><strong>{busy ? '…' : events.length}</strong><span>Termine heute</span></Link>
      <Link className="ah-stat" to="/tasks"><span className="ah-stat-icon violet"><Icon name="tasks" size={19}/></span><strong>{busy ? '…' : tasks.length}</strong><span>Offene Aufgaben</span></Link>
      <Link className="ah-stat" to="/reminders"><span className="ah-stat-icon orange"><Icon name="reminders" size={19}/></span><strong>{busy ? '…' : pending.length}</strong><span>Erinnerungen</span></Link>
      <Link className="ah-stat" to="/homelab"><span className="ah-stat-icon green"><Icon name="homelab" size={19}/></span><strong>{monitor?.configured ? (monitor.online ? 'Online' : 'Prüfen') : '—'}</strong><span>Homelab</span></Link>
    </div>

    {!busy && (overdueReminders.length > 0 || overdueTasks.length > 0 || nextEvent) && <section className="ah-focus-card" aria-label="Jetzt wichtig">
      <div className="ah-section-heading"><div><span className="ah-card-kicker">DEIN FOKUS</span><h2>Jetzt wichtig</h2></div><Icon name="target" size={20}/></div>
      {overdueReminders.slice(0, 2).map(item => <div className="ah-focus-row" key={`r-${item.id}`}>
        <span className="ah-focus-symbol ah-focus-warning"><Icon name="reminders" size={17}/></span>
        <div><b>{item.title}</b><small>Erinnerung fällig seit {shortDate(item.due_at)}</small></div>
        <button type="button" className="ah-focus-later" disabled={snoozingIds.includes(item.id)} onClick={() => void snooze(item, 60)}>+1 Std.</button>
      </div>)}
      {overdueTasks.slice(0, 2).map(item => <div className="ah-focus-row" key={`t-${item.id}`}>
        <span className="ah-focus-symbol"><Icon name="tasks" size={17}/></span>
        <div><b>{item.title}</b><small>Aufgabe überfällig · {item.due_date ? shortDate(item.due_date) : ''}</small></div>
        <button className="ah-focus-later" type="button" onClick={() => void complete(item)}>Erledigt</button>
      </div>)}
      {nextEvent && <Link className="ah-focus-row" to="/calendar">
        <span className="ah-focus-symbol ah-focus-event"><Icon name="calendar" size={17}/></span>
        <div><b>{nextEvent.title}</b><small>{nextEvent.all_day ? 'Ganztägig' : `${clock(nextEvent.start_at)} Uhr`} · {new Date(nextEvent.start_at).getTime() > now.getTime() ? 'Nächster Termin' : 'Läuft gerade'}</small></div>
        <Icon name="clock" size={16}/>
      </Link>}
    </section>}

    <div className="ah-home-grid">
      {prefs.calendar && <section className="ah-card">
        <div className="ah-section-heading"><div><span className="ah-card-kicker">DEIN ZEITPLAN</span><h2>Heute im Kalender</h2></div><Link to="/calendar" aria-label="Kalender öffnen"><Icon name="calendar" size={19}/></Link></div>
        {events.length === 0 && <div className="ah-empty"><Icon name="calendar" size={24}/><p>{busy ? 'Termine werden geladen ...' : 'Heute sind keine Termine eingetragen.'}</p></div>}
        <div className="ah-event-list">{events.slice(0, 6).map(event => <Link key={event.id} className="ah-event" to="/calendar"><div className="ah-event-time">{event.all_day ? 'Ganztag' : clock(event.start_at)}</div><div className="ah-event-line"/><div className="ah-event-content"><b>{event.title}</b><small>{event.location || (event.external_calendar_name ?? (event.source === 'icloud' ? 'iCloud' : 'Kalender'))}</small></div><Icon name="clock" size={15}/></Link>)}</div>
        <Link className="ah-card-footer" to="/calendar">Kalender ansehen <span>↗</span></Link>
      </section>}
      {prefs.tasks && <section className="ah-card">
        <div className="ah-section-heading"><div><span className="ah-card-kicker">FOKUS</span><h2>Deine Aufgaben</h2></div><Link to="/?capture=task" title="Aufgabe hinzufügen" aria-label="Aufgabe hinzufügen"><Icon name="plus" size={19}/></Link></div>
        {upcoming.length === 0 && <div className="ah-empty"><Icon name="tasks" size={24}/><p>{busy ? 'Aufgaben werden geladen ...' : 'Alles erledigt. Dein Kopf ist frei.'}</p></div>}
        <div className="ah-task-list">{upcoming.map(task => <div key={task.id} className="ah-task"><button className="ah-check" type="button" onClick={() => void complete(task)} aria-label={`${task.title} erledigen`} /><div><b>{task.title}</b><small className={isDue(task.due_date) ? 'ah-overdue' : ''}>{task.due_date ? shortDate(task.due_date) : 'Ohne Fälligkeit'}</small></div><span className={`ah-priority ${task.priority}`} /></div>)}</div>
        <Link className="ah-card-footer" to="/tasks">Alle Aufgaben <span>↗</span></Link>
      </section>}
      {prefs.reminders && <section className="ah-card ah-card-small">
        <div className="ah-section-heading"><div><span className="ah-card-kicker">NICHT VERGESSEN</span><h2>Erinnerungen</h2></div><Link to="/?capture=reminder" aria-label="Erinnerung hinzufügen"><Icon name="plus" size={19}/></Link></div>
        {pending.length === 0 && <div className="ah-empty"><p>{busy ? 'Erinnerungen werden geladen ...' : 'Noch keine anstehenden Erinnerungen.'}</p></div>}
        {pending.slice(0, 3).map(r => <Link className="ah-reminder-row" to="/reminders" key={r.id}><span className="ah-reminder-icon"><Icon name="reminders" size={16}/></span><div><b>{r.title}</b><small>{shortDate(r.due_at)}</small></div></Link>)}
        <Link className="ah-card-footer" to="/reminders">Alle Erinnerungen <span>↗</span></Link>
      </section>}
      {prefs.homelab && <section className="ah-card ah-card-small ah-home-lab">
        <div className="ah-section-heading"><div><span className="ah-card-kicker">LIVE AUS DEM HOMELAB</span><h2>Systemstatus</h2></div><span className={`ah-status-dot ${monitor?.online ? 'ok' : ''}`} /></div>
        {monitor?.configured ? <><p className="ah-lab-state"><span>{monitor.online ? 'Alles verbunden' : 'Verbindung prüfen'}</span> <b>{typeof health === 'string' ? health : ''}</b></p><p className="ah-muted">{monitor.online ? `${monitor.errors.length} aktive ProxMenux-Hinweise` : monitor.error}</p></> : <><p className="ah-muted">Proxmox findest du im Homelab-Bereich. ProxMenux kannst du separat verbinden.</p></>}
        <Link className="ah-card-footer" to="/homelab">Homelab öffnen <span>↗</span></Link>
      </section>}
    </div>
    <p className="ah-footer-note">Alltagshelfer · v{APP_VERSION} · {dayKey(now)} · <Link to="/settings">Kacheln anpassen</Link></p>
  </div>
}
