import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import {
  createMorningBriefPairing, disconnectMorningBrief,
  getMorningBriefSettings, previewMorningBrief,
  updateMorningBriefSettings,
} from '../morningBriefApi'
import type { MorningBriefSettings } from '../morningBriefApi'
import Icon from '../ui/Icon'
import { errorMessage } from '../pages/dailyUtils'

export default function MorningBriefSettings() {
  const [pref, setPref] = useState<MorningBriefSettings | null>(null)
  const [hour, setHour] = useState('07:30')
  const [timezone, setTimezone] = useState('Europe/Berlin')
  const [code, setCode] = useState('')
  const [preview, setPreview] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [info, setInfo] = useState('')

  useEffect(() => {
    void getMorningBriefSettings().then(data => {
      setPref(data)
      setHour(data.brief_time)
      setTimezone(data.timezone)
    }).catch(err => setError(errorMessage(err)))
  }, [])

  async function refresh() {
    setBusy(true); setError(''); setInfo('')
    try {
      const data = await getMorningBriefSettings()
      setPref(data)
      setHour(data.brief_time)
      setTimezone(data.timezone)
      if (data.telegram_connected) { setCode(''); setInfo('Telegram ist erfolgreich verbunden.') }
      else setInfo('Noch keine bestätigte Telegram-Verbindung. Nutze /link CODE im privaten Chat.')
    } catch (err) { setError(errorMessage(err)) }
    finally { setBusy(false) }
  }

  async function pairing() {
    setBusy(true); setError(''); setInfo('')
    try {
      const result = await createMorningBriefPairing()
      setCode(result.code)
      setInfo('Der Verbindungscode ist 10 Minuten gültig und nur einmal verwendbar.')
    } catch (err) { setError(errorMessage(err)) }
    finally { setBusy(false) }
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true); setError(''); setInfo('')
    try {
      const data = await updateMorningBriefSettings({ brief_time: hour, timezone })
      setPref(data)
      setInfo('Morgenzeit gespeichert.')
    } catch (err) { setError(errorMessage(err)) }
    finally { setBusy(false) }
  }

  async function toggle(enabled: boolean) {
    setBusy(true); setError(''); setInfo('')
    try {
      const data = await updateMorningBriefSettings({ enabled })
      setPref(data)
      setInfo(enabled ? 'Dein Morgenbriefing ist aktiv.' : 'Automatisches Briefing pausiert.')
    } catch (err) { setError(errorMessage(err)) }
    finally { setBusy(false) }
  }

  async function showPreview() {
    setBusy(true); setError(''); setInfo('')
    try {
      setPreview((await previewMorningBrief()).content)
    } catch (err) { setError(errorMessage(err)) }
    finally { setBusy(false) }
  }

  async function unlink() {
    if (!window.confirm('Telegram-Verbindung entfernen und tägliche Briefings deaktivieren?')) return
    setBusy(true); setError(''); setInfo('')
    try {
      setPref(await disconnectMorningBrief())
      setCode('')
      setInfo('Telegram-Verbindung wurde aufgehoben.')
    } catch (err) { setError(errorMessage(err)) }
    finally { setBusy(false) }
  }

  return <section className="ah-card ah18-brief-settings">
    <div className="ah-section-heading">
      <div>
        <span className="ah-card-kicker">DEIN MORGEN</span>
        <h2>Automatisches Morgenbriefing</h2>
      </div>
      <Icon name="sunrise" size={22}/>
    </div>
    <p className="ah-muted">
      Morgens Termine, überfällige Aufgaben und Erinnerungen direkt in Telegram erhalten.
      Das Briefing verwendet echte Alltagshelfer-Daten und benötigt keine zusätzliche KI-Anfrage.
    </p>
    {error && <p className="ah-notice ah-error" role="alert">{error}</p>}
    {info && <p className="ah-notice" role="status">{info}</p>}
    {!pref && !error && <p className="ah-muted">Einstellungen werden geladen …</p>}
    {pref && <>
      <div className="ah-setting-line">
        <div><b>Telegram-Verbindung</b><small>{pref.telegram_connected
          ? 'Mit deinem privaten Bot-Chat verbunden'
          : 'Noch nicht mit deinem Konto verbunden'}</small></div>
        <b className={pref.telegram_connected ? 'ah18-connected' : 'ah18-muted'}>
          {pref.telegram_connected ? 'Verbunden' : 'Nicht verbunden'}
        </b>
      </div>

      {!pref.telegram_connected && <div className="ah18-pair">
        <p>1. Verbindungscode erzeugen. 2. In deinem Alltagshelfer-Telegram-Bot
          eine private Nachricht mit dem Befehl <code>/link CODE</code> senden.</p>
        <div className="ah-form-actions">
          <button className="ah-secondary-action" type="button" disabled={busy}
            onClick={() => void pairing()}>Verbindungscode erzeugen</button>
          <button className="ah-secondary-action" type="button" disabled={busy}
            onClick={() => void refresh()}>Verbindung prüfen</button>
        </div>
        {code && <div className="ah18-code">
          <span>Dein einmaliger Code (10 Minuten gültig)</span>
          <code>{code}</code>
          <small>Im privaten Telegram-Chat schreiben: <strong>/link {code}</strong></small>
        </div>}
      </div>}

      <form onSubmit={event => void save(event)}>
        <div className="ah18-fields">
          <label>Uhrzeit für dein Morgenbriefing
            <input type="time" required value={hour} onChange={event => setHour(event.target.value)}/>
          </label>
          <label>Zeitzone
            <select value={timezone} onChange={event => setTimezone(event.target.value)}>
              <option value="Europe/Berlin">Deutschland (Berlin)</option>
              <option value="Europe/London">Großbritannien (London)</option>
              <option value="Europe/Vienna">Österreich (Wien)</option>
              <option value="Europe/Zurich">Schweiz (Zürich)</option>
              <option value="UTC">UTC</option>
            </select>
          </label>
        </div>
        <div className="ah-form-actions">
          <button type="submit" className="ah-secondary-action" disabled={busy}>
            Uhrzeit speichern
          </button>
          <button type="button" className={pref.enabled ? 'ah-secondary-action' : 'ah-primary-action'}
            disabled={busy || !pref.telegram_connected}
            onClick={() => void toggle(!pref.enabled)}>
            {pref.enabled ? 'Morgenbriefing pausieren' : 'Morgenbriefing aktivieren'}
          </button>
        </div>
      </form>
      <div className="ah-setting-line">
        <span>Tägliche Zustellung</span>
        <b>{pref.enabled ? 'Aktiv · ' + pref.brief_time + ' Uhr' : 'Ausgeschaltet'}</b>
      </div>
      {pref.last_sent_at && <div className="ah-setting-line">
        <span>Zuletzt gesendet</span>
        <b>{new Date(pref.last_sent_at).toLocaleString('de-DE')}</b>
      </div>}
      {pref.last_error && <p className="ah-notice ah-error">
        Zustellung: {pref.last_error}
      </p>}
      <div className="ah-form-actions">
        <button type="button" className="ah-secondary-action" disabled={busy}
          onClick={() => void showPreview()}>Vorschau für heute anzeigen</button>
        {pref.telegram_connected && <button type="button" className="ah-secondary-action" disabled={busy}
          onClick={() => void unlink()}>Telegram-Verbindung trennen</button>}
      </div>
      {preview && <div className="ah18-preview" aria-live="polite">
        <strong>So würde dein Briefing aussehen</strong>
        <pre>{preview}</pre>
      </div>}
      <p className="ah-hint">
        Der Bot sendet pro Tag höchstens ein automatisches Briefing.
        Wenn du morgens zusätzliche Informationen möchtest, schreibe jederzeit <code>/morgen</code>
        an deinen Telegram-Bot. Dafür ist auf deinem iPhone kein HTTPS und kein Push nötig.
      </p>
    </>}
  </section>
}
