import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import {
  createCalendarEvent, getCalendarEvents, getCalendarIntegrations,
  getExternalCalendars, syncCalendarIntegration, updateExternalCalendar,
} from '../calendarApi'
import type { CalendarEvent, CalendarIntegration, ExternalCalendar } from '../types'
import Icon from '../ui/Icon'
import { addDays, clock, dateTimeInput, dayKey, displayDate, errorMessage, startOfDay } from './dailyUtils'

export default function DailyCalendarPage() {
  const [selected, setSelected] = useState(new Date())
  const [events, setEvents] = useState<CalendarEvent[]>([])
  const [open, setOpen] = useState(false)
  const [title, setTitle] = useState('')
  const [start, setStart] = useState(dateTimeInput(new Date(Date.now()+3600000)))
  const [end, setEnd] = useState(dateTimeInput(new Date(Date.now()+7200000)))
  const [saving, setSaving] = useState(false)
  const [loading, setLoading] = useState(true)
  const [integrations, setIntegrations] = useState<CalendarIntegration[]>([])
  const [external, setExternal] = useState<ExternalCalendar[]>([])
  const [syncing, setSyncing] = useState<number | null>(null)
  const [syncNote, setSyncNote] = useState('')
  const [detailsOpen, setDetailsOpen] = useState(false)
  const [error, setError] = useState('')
  const key = dayKey(selected)
  const load = useCallback(async()=>{const from=startOfDay(selected);const to=addDays(from,1);setLoading(true);try{setEvents((await getCalendarEvents(from.toISOString(),to.toISOString())).sort((a,b)=>new Date(a.start_at).getTime()-new Date(b.start_at).getTime()))}catch(err){setError(errorMessage(err))}finally{setLoading(false)}},[key]) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(()=>{void load()},[load])
  const loadConnections = useCallback(async () => {
    try {
      const [links, calendars] = await Promise.all([getCalendarIntegrations(),getExternalCalendars()])
      setIntegrations(links);setExternal(calendars)
    } catch (err) { setSyncNote(errorMessage(err, 'Kalender-Verbindungen konnten nicht geladen werden.')) }
  }, [])
  useEffect(() => { void loadConnections() }, [loadConnections])
  async function syncNow(integrationId: number) {
    if (syncing !== null) return
    setSyncing(integrationId);setSyncNote('')
    try {
      const result = await syncCalendarIntegration(integrationId)
      setSyncNote(`Synchronisiert: ${result.events_seen} Termine gelesen, ${result.events_created} neu, ${result.events_updated} aktualisiert.`)
      await Promise.all([loadConnections(),load()])
    } catch (err) {
      setSyncNote(errorMessage(err, 'Synchronisierung fehlgeschlagen'))
      await loadConnections()
    } finally {setSyncing(null)}
  }
  async function toggleCalendar(calendar: ExternalCalendar) {
    setSyncNote('')
    try {
      const updated = await updateExternalCalendar(calendar.id, { enabled: !calendar.enabled })
      setExternal(current => current.map(c => c.id === updated.id ? updated : c))
      await load()
    } catch(err) {setSyncNote(errorMessage(err))}
  }
  async function add(event: FormEvent<HTMLFormElement>){event.preventDefault();if(!title.trim()||new Date(end)<=new Date(start)){setError('Der Endzeitpunkt muss nach dem Start liegen.');return}setSaving(true);setError('');try{await createCalendarEvent({title:title.trim(),start_at:new Date(start).toISOString(),end_at:new Date(end).toISOString()});setOpen(false);setTitle('');await load()}catch(err){setError(errorMessage(err))}finally{setSaving(false)}}
  function selectDay(offset: number){setSelected(d => addDays(d,offset))}
  return <div className="ah-page"><div className="ah-page-heading"><div><span className="ah-kicker">DEIN ZEITPLAN</span><h1>Mein <em>Kalender.</em></h1><p>Persönliche Termine und verbundene iCloud-Kalender. Andere Konten benötigen eine eigene Anbindung.</p></div><button className="ah-primary-action" type="button" onClick={()=>{setOpen(v=>!v);setError('')}}><Icon name="calendar" size={18}/> Neuer Termin</button></div>
    <section className="ah-card ah-calendar-strip"><div className="ah-section-heading"><div><span className="ah-card-kicker">AUSGEWÄHLTER TAG</span><h2>{displayDate(selected)}</h2></div><div className="ah-calendar-arrows"><button className="ah-icon-btn" type="button" aria-label="Vorheriger Tag" onClick={()=>selectDay(-1)}>‹</button><button className="ah-secondary-action" type="button" onClick={()=>setSelected(new Date())}>Heute</button><button className="ah-icon-btn" type="button" aria-label="Nächster Tag" onClick={()=>selectDay(1)}>›</button></div></div><div className="ah-week-strip">{Array.from({length:7},(_,i)=>addDays(selected,i-3)).map(date=><button type="button" key={dayKey(date)} onClick={()=>setSelected(date)} className={dayKey(date)===key?'is-selected':''}><small>{displayDate(date,{weekday:'short'})}</small><b>{date.getDate()}</b></button>)}</div></section>
    {open&&<form className="ah-card ah-creation-form" onSubmit={add}><h2>Termin erstellen</h2><label>Bezeichnung<input required maxLength={300} value={title} onChange={e=>setTitle(e.target.value)} placeholder="Was steht an?"/></label><div className="ah-fields-2"><label>Beginn<input type="datetime-local" required value={start} onChange={e=>{setStart(e.target.value);if(new Date(e.target.value)>new Date(end))setEnd(dateTimeInput(new Date(new Date(e.target.value).getTime()+3600000)))}}/></label><label>Ende<input type="datetime-local" required value={end} onChange={e=>setEnd(e.target.value)}/></label></div><p className="ah-muted">Der Termin wird zunächst im Alltagshelfer-Kalender gespeichert. Für die Übertragung nach iCloud muss ein beschreibbarer Zielkalender als Standard festgelegt sein.</p><div className="ah-form-actions"><button type="button" className="ah-secondary-action" onClick={()=>setOpen(false)}>Abbrechen</button><button className="ah-primary-action" disabled={saving||!title.trim()}>Speichern</button></div></form>}
    {error&&<div className="ah-notice ah-error" role="alert">{error}</div>}
    <section className="ah-card ah-calendar-connections">
      <div className="ah-section-heading"><div><span className="ah-card-kicker">SYNCHRONISIERUNG</span><h2>Verbundene Kalender</h2></div>
        <button type="button" className="ah-secondary-action" onClick={()=>setDetailsOpen(open=>!open)} aria-expanded={detailsOpen}>{detailsOpen?'Weniger':'Details anzeigen'}</button>
      </div>
      <p className="ah-muted">iCloud synchronisiert nur Kalender aus deinem Apple-Account. Ein Microsoft-365-/Exchange-Kalender, den Apple Kalender zusätzlich anzeigt, ist hier nicht automatisch verbunden.</p>
      {integrations.length===0&&<p className="ah-muted">Keine iCloud-Verbindung gefunden. Prüfe deine bestehende Einrichtung.</p>}
      {integrations.map(link=><div key={link.id} className="ah-calendar-connection">
        <div><b>{link.label} <span className="ah-muted">({link.provider})</span></b><small>{link.enabled?'Aktiv':'Deaktiviert'} · Letzter Erfolg: {link.last_success_at?new Date(link.last_success_at).toLocaleString('de-DE'):'Noch keiner'}</small>
          {link.last_error&&<small className="ah-calendar-sync-error">Fehler: {link.last_error}</small>}
        </div><button type="button" className="ah-secondary-action" disabled={syncing!==null} onClick={()=>void syncNow(link.id)}>{syncing===link.id?'Synchronisiert …':'Jetzt synchronisieren'}</button>
      </div>)}
      {syncNote&&<p className="ah-notice" role="status">{syncNote}</p>}
      {detailsOpen&&<div className="ah-calendar-source-list"><h3>Einbezogene iCloud-Kalender</h3>{external.map(cal=><label key={cal.id} className="ah-calendar-source"><input type="checkbox" checked={cal.enabled} onChange={()=>void toggleCalendar(cal)}/><span>{cal.name}<small>{cal.enabled?'Wird synchronisiert':'Deaktiviert – Daten bleiben gespeichert'}</small></span></label>)}{external.length===0&&<p className="ah-muted">Keine Einzelkalender gefunden.</p>}</div>}
    </section>
    <section className="ah-card"><div className="ah-section-heading"><div><span className="ah-card-kicker">ALLE TERMINE</span><h2>{events.length} {events.length===1?'Termin':'Termine'}</h2></div><Icon name="calendar" size={20}/></div>{loading&&<p className="ah-muted">Kalender wird geladen ...</p>}{!loading&&events.length===0&&<div className="ah-empty"><Icon name="calendar" size={28}/><p>Für diesen Tag sind keine Termine eingetragen.</p></div>}<div className="ah-event-list">{events.map(e=><div key={e.id} className="ah-event"><div className="ah-event-time">{e.all_day?'Ganztag':clock(e.start_at)}</div><div className="ah-event-line"/><div className="ah-event-content"><b>{e.title}</b><small>{e.all_day?'Ganztägiger Termin':`${clock(e.start_at)}–${clock(e.end_at)}`} · {e.location|| (e.external_calendar_name ?? (e.source==='icloud'?'iCloud':'Kalender'))}</small></div></div>)}</div></section>
  </div>
}
