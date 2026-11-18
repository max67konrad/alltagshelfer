import { useEffect, useState } from 'react'
import MorningBriefSettings from '../components/MorningBriefSettings'
import AIModelControl from '../components/AIModelControl'
import AppearanceSettings from '../components/AppearanceSettings'
import PerformancePanel from '../components/PerformancePanel'
import { useNavigate } from 'react-router'
import { getCalendarIntegrations, syncCalendarIntegration } from '../calendarApi'
import type { CalendarIntegration } from '../types'
import { useAuth } from '../auth/AuthContext'
import Icon from '../ui/Icon'
import { APP_VERSION } from '../version'
import { disablePush, enablePush, isStandalone, pushConfig, pushSupported, pushTest } from '../pushApi'
import { errorMessage } from './dailyUtils'
import { loadHomePreferences, saveHomePreferences } from '../preferences'
import type { HomeSection, HomePreferences } from '../preferences'

export default function DailySettingsPage(){
  const {user,logoutUser}=useAuth();const navigate=useNavigate()
  const [config,setConfig]=useState<{enabled:boolean;public_key:string;devices:number}|null>(null)
  const [installed,setInstalled]=useState(false)
  const [subscribed,setSubscribed]=useState(false)
  const [busy,setBusy]=useState(false)
  const [message,setMessage]=useState('')
  const [error,setError]=useState('')
  const [calendars,setCalendars]=useState<CalendarIntegration[]>([])
  const [homePrefs,setHomePrefs]=useState<HomePreferences>(loadHomePreferences)
  const secure = window.isSecureContext
  function changeHomePrefs(key:HomeSection, enabled:boolean){const next={...homePrefs,[key]:enabled};setHomePrefs(next);saveHomePreferences(next)}
  useEffect(()=>{
    setInstalled(isStandalone())
    void pushConfig().then(setConfig).catch(err=>setError(errorMessage(err)))
    void getCalendarIntegrations().then(setCalendars).catch(()=>{})
    if(pushSupported())void navigator.serviceWorker.ready.then(reg=>reg.pushManager.getSubscription()).then(s=>setSubscribed(!!s)).catch(()=>{})
  },[])
  async function startPush(){if(!config){return};setBusy(true);setError('');setMessage('');try{await enablePush(config.public_key);setSubscribed(true);setConfig(await pushConfig());setMessage('iPhone-Mitteilungen sind aktiviert. Sende jetzt eine Testmeldung.')}catch(err){setError(errorMessage(err))}finally{setBusy(false)}}
  async function stopPush(){setBusy(true);try{await disablePush();setSubscribed(false);setConfig(await pushConfig());setMessage('Mitteilungen auf diesem Gerät deaktiviert.')}catch(err){setError(errorMessage(err))}finally{setBusy(false)}}
  async function test(){setBusy(true);setError('');try{const x=await pushTest();setMessage(`Test wurde an ${x.sent} Gerät(e) gesendet.`)}catch(err){setError(errorMessage(err))}finally{setBusy(false)}}
  async function sync(id:number){setBusy(true);setError('');try{await syncCalendarIntegration(id);setMessage('Kalender-Synchronisierung gestartet.')}catch(err){setError(errorMessage(err))}finally{setBusy(false)}}
  async function logout(){await logoutUser();navigate('/login',{replace:true})}
  return <div className="ah-page"><div className="ah-page-heading"><div><span className="ah-kicker">DEINE APP</span><h1>Einstell<em>ungen.</em></h1><p>iPhone, Benachrichtigungen und verbundene Dienste.</p></div></div>
    {error&&<p className="ah-notice ah-error" role="alert">{error}</p>}{message&&<p className="ah-notice ah-success" role="status">{message}</p>}
    <div className="ah-settings-grid"><section className="ah-card"><div className="ah-section-heading"><div><span className="ah-card-kicker">INSTALLIERTE WEB-APP</span><h2>Auf deinem iPhone</h2></div><Icon name="dashboard" size={22}/></div><p className="ah-muted">{installed?'Alltagshelfer läuft bereits als eigenständige App.':'Öffne die HTTPS-Adresse in Safari und wähle Teilen → Zum Home-Bildschirm. Starte danach die neue App über das Icon.'}</p><div className="ah-setting-line"><span>Status</span><b>{installed?'Als App geöffnet':'Browseransicht'}</b></div><p className="ah-hint">Du nutzt aktuell WireGuard für den Zugriff. Ohne HTTPS sind Service Worker und iPhone-Web-Push noch nicht nutzbar – auch dann nicht, wenn das Homescreen-Icon funktioniert. Für echte iOS-Widgets brauchen wir später eine native Erweiterung.</p><div className="ah-setting-line"><span>HTTPS-Kontext</span><b>{secure?"Ja":"Nein (HTTP über VPN)"}</b></div></section>
    <section className="ah-card"><div className="ah-section-heading"><div><span className="ah-card-kicker">WEB PUSH</span><h2>Benachrichtigungen</h2></div><Icon name="reminders" size={21}/></div><p className="ah-muted">Erinnerungen als iPhone-Mitteilung. Dein Telegram-Bot bleibt zusätzlich erhalten.</p><div className="ah-setting-line"><span>Server</span><b>{config?.enabled?'Bereit':'Noch nicht konfiguriert'}</b></div><div className="ah-setting-line"><span>Registrierte Geräte</span><b>{config?.devices??'—'}</b></div><div className="ah-form-actions ah-push-buttons">{!subscribed?<button className="ah-primary-action" disabled={busy||!config?.enabled||!pushSupported()} onClick={()=>void startPush()}>Mitteilungen aktivieren</button>:<><button type="button" className="ah-primary-action" disabled={busy} onClick={()=>void test()}>Test-Push senden</button><button type="button" className="ah-secondary-action" disabled={busy} onClick={()=>void stopPush()}>Deaktivieren</button></>}</div>{!installed&&<p className="ah-hint">Auf dem iPhone: Erst zum Home-Bildschirm hinzufügen und von dort aus öffnen. Danach kannst du Push erlauben.</p>}{!pushSupported()&&<p className="ah-hint">Der Browser unterstützt derzeit keine Web-Push-Abonnements.</p>}</section>
    <section className="ah-card"><div className="ah-section-heading"><div><span className="ah-card-kicker">ICLOUD / CALDAV</span><h2>Kalender-Verbindungen</h2></div><Icon name="calendar" size={22}/></div>{calendars.length===0&&<p className="ah-muted">Keine Kalenderanbindung gefunden.</p>}{calendars.map(c=><div key={c.id} className="ah-setting-line"><div><b>{c.label}</b><small>{c.enabled?'Aktiv':'Deaktiviert'}</small></div><button className="ah-secondary-action" type="button" disabled={busy} onClick={()=>void sync(c.id)}>Synchronisieren</button></div>)}<p className="ah-hint">Der bestehende Calendar-Sync-Worker läuft weiterhin unabhängig von der PWA.</p></section>
    <section className="ah-card"><div className="ah-section-heading"><div><span className="ah-card-kicker">DEINE STARTSEITE</span><h2>Kacheln anpassen</h2></div><Icon name="dashboard" size={22}/></div>
      <p className="ah-muted">Zeige nur die Bereiche, die du wirklich täglich nutzt. Diese Auswahl gilt nur auf diesem Gerät.</p>
      {([['calendar','Kalender'],['tasks','Aufgaben'],['reminders','Erinnerungen'],['homelab','Homelab'],['news','Nachrichten']] as const).map(([id,label])=><label className="ah-setting-line ah-pref-row" key={id}><span>{label}</span><input type="checkbox" checked={homePrefs[id]} onChange={event=>changeHomePrefs(id,event.target.checked)} aria-label={`${label} auf Startseite anzeigen`} /></label>)}
      <p className="ah-hint">Die vier Kennzahlen bleiben oben sichtbar. Versteckte Kacheln laden keine zusätzlichen Inhalte, sondern nutzen die vorhandenen Daten.</p>
    </section>
    <AppearanceSettings />
    <PerformancePanel />
    <MorningBriefSettings />
    <AIModelControl />
    <section className="ah-card"><div className="ah-section-heading"><div><span className="ah-card-kicker">ACCOUNT & SYSTEM</span><h2>Alltagshelfer v{APP_VERSION}</h2></div><Icon name="shield" size={22}/></div><div className="ah-setting-line"><span>Angemeldet als</span><b>{user?.username}</b></div><div className="ah-setting-line"><span>Ausgeblendete Bereiche</span><b>Ideen · Projekte · Business</b></div><p className="ah-hint">Alte Daten und Quellcodedateien bleiben erhalten. FEATURE_LEGACY_ENABLED reaktiviert die alten API-Routen; die alte Navigation bleibt separat archiviert.</p><button type="button" className="ah-secondary-action" onClick={()=>void logout()}><Icon name="logout" size={17}/> Abmelden</button></section></div>
  </div>
}
