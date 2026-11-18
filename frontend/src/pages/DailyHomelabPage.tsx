import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router'
import { getHomelabOverview } from '../homelabApi'
import type { HomelabOverview } from '../types'
import Icon from '../ui/Icon'
import { errorMessage } from './dailyUtils'
import { getProxmenuxDetails, getProxmenuxSummary } from './proxmenuxApi'
import type { ProxmenuxDetails, ProxmenuxGuest, ProxmenuxSummary } from './proxmenuxApi'

const errorLabels: Record<string, string> = {
  auth: 'API-Token ungültig oder abgelaufen (401)',
  forbidden: 'Read-only-Token hat keine Berechtigung (403)',
  unsupported: 'Endpunkt wird von dieser ProxMenux-Version nicht unterstützt',
  timeout: 'Zeitüberschreitung beim Abruf',
  connect: 'ProxMenux ist von Alltagshelfer nicht erreichbar',
  network: 'Netzwerk- oder TLS-Verbindung fehlgeschlagen',
  http_error: 'ProxMenux meldet einen HTTP-Fehler',
  invalid_response: 'Unerwartetes Antwortformat',
}

function statusLabel(value: string | undefined): string {
  const x = (value || '').toLowerCase()
  if (['ok', 'healthy', 'normal', 'success', 'online', 'running'].includes(x)) return 'OK'
  if (['critical', 'error', 'failed', 'danger'].includes(x)) return 'Kritisch'
  if (['warning', 'warn', 'degraded', 'attention'].includes(x)) return 'Warnung'
  if (['stopped', 'offline'].includes(x)) return 'Gestoppt'
  return value || 'Unbekannt'
}
function isCritical(value: string) { return /critical|error|failed|danger/i.test(value) }
function isWarning(value: string) { return /warning|warn|degraded|attention/i.test(value) }
function ratio(value: unknown, alreadyRatio = false): number | null {
  if (value === null || value === undefined || value === '') return null
  const n = typeof value === 'number' ? value : parseFloat(String(value))
  if (!Number.isFinite(n) || n < 0) return null
  return Math.min(100, Math.max(0, alreadyRatio || n <= 1 ? n * 100 : n))
}
function percent(value: unknown, alreadyRatio = false): string {
  const n = ratio(value, alreadyRatio)
  return n === null ? '—' : `${n.toFixed(0)} %`
}
function prettyUptime(value: unknown): string {
  if (typeof value === 'string' && !/^\d+(?:\.\d+)?$/.test(value)) return value
  const n = Number(value)
  if (!Number.isFinite(n) || n < 0 || !value) return '—'
  const days = Math.floor(n / 86400)
  const hours = Math.floor((n % 86400) / 3600)
  return days ? `${days} T. ${hours} Std.` : `${hours} Std. ${Math.floor((n % 3600) / 60)} Min.`
}
function prettySize(value: unknown): string {
  if (value === null || value === undefined) return '—'
  const n = Number(value)
  if (!Number.isFinite(n) || n < 0) return '—'
  if (n < 1024) return `${n} B`
  const i = Math.min(4, Math.floor(Math.log(n) / Math.log(1024)))
  return `${(n / (1024 ** i)).toFixed(1)} ${['B', 'KiB', 'MiB', 'GiB', 'TiB'][i]}`
}
function prettyTime(value: string): string {
  if (!value) return '—'
  const number = Number(value)
  const date = /^\d{9,13}$/.test(value) ? new Date(number * (value.length < 12 ? 1000 : 1)) : new Date(value)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString('de-DE', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' })
}
function Alert({ level, title, description }: { level: string; title: string; description?: string }) {
  return <div className={`ah15-alert ${isCritical(level) ? 'critical' : isWarning(level) ? 'warning' : ''}`}>
    <span className="ah15-alert-mark"><Icon name="activity" size={17} /></span>
    <div><b>{title}</b>{description && <small>{description}</small>}</div>
    {level && <span className="ah15-severity">{statusLabel(level)}</span>}
  </div>
}
function Meter({ label, value }: { label: string; value: unknown }) {
  const size = ratio(value)
  return <div className="ah15-meter">
    <div className="ah15-meter-label"><span>{label}</span><b>{percent(value)}</b></div>
    <div className="ah15-meter-track"><div className={`ah15-meter-fill ${size !== null && size > 90 ? 'hot' : ''}`} style={{ width: `${size ?? 0}%` }} /></div>
  </div>
}

export default function DailyHomelabPage() {
  const [pm, setPm] = useState<ProxmenuxSummary | null>(null)
  const [details, setDetails] = useState<ProxmenuxDetails | null>(null)
  const [overview, setOverview] = useState<HomelabOverview | null>(null)
  const [pageError, setPageError] = useState('')
  const [detailsError, setDetailsError] = useState('')
  const [loading, setLoading] = useState(true)
  const [filter, setFilter] = useState<'all' | 'running' | 'stopped'>('all')
  const [search, setSearch] = useState('')
  const load = useCallback(async (force = false) => {
    setLoading(true)
    setPageError('')
    const [monitorResult, labResult] = await Promise.allSettled([getProxmenuxSummary(force), getHomelabOverview()])
    if (monitorResult.status === 'fulfilled') {
      setPm(monitorResult.value)
      if (monitorResult.value.configured) {
        try { setDetails(await getProxmenuxDetails(force)); setDetailsError('') }
        catch (e) { setDetailsError(errorMessage(e)) }
      } else { setDetails(null); setDetailsError('') }
    }
    if (labResult.status === 'fulfilled') setOverview(labResult.value)
    if (monitorResult.status === 'rejected' && labResult.status === 'rejected') {
      setPageError('Homelab ist derzeit nicht erreichbar. Prüfe deine VPN-Verbindung.')
    }
    setLoading(false)
  }, [])
  useEffect(() => { void load() }, [load])

  const nodes = overview?.proxmox.nodes ?? []
  const pveGuests = overview?.proxmox.guests ?? []
  const liveGuests: ProxmenuxGuest[] = details && !details.section_errors.guests ? details.guests : pveGuests.map(g => ({
    vmid: g.vmid, name: g.name, type: g.type === 'lxc' ? 'lxc' : 'qemu',
    status: g.status, node: g.node, cpu: g.cpu_ratio, memory_used: g.memory_used, memory_total: g.memory_total,
  }))
  const knownGuests = Boolean(details && !details.section_errors.guests) || Boolean(overview?.proxmox.connected)
  const guests = useMemo(() => liveGuests.filter(g =>
    (filter === 'all' || (filter === 'running' ? g.status === 'running' : g.status !== 'running')) &&
    (!search.trim() || `${g.name} ${g.vmid ?? ''} ${g.node}`.toLowerCase().includes(search.trim().toLowerCase()))
  ).sort((a, b) => (a.status !== 'running' ? 1 : 0) - (b.status !== 'running' ? 1 : 0) || (a.vmid ?? 0) - (b.vmid ?? 0)), [liveGuests, filter, search])
  const activeCount = knownGuests ? liveGuests.filter(g => g.status === 'running').length : null
  const alertCount = pm?.online ? pm.errors.length : null
  const health = String(pm?.health?.severity ?? pm?.health?.status ?? '').toLowerCase()
  const system = pm?.system
  const backups = details?.backups ?? []
  const latestBackup = backups.length ? [...backups].sort((a, b) => {
    const toNumber = (v: string) => /^\d{9,13}$/.test(v) ? Number(v) * (v.length < 12 ? 1000 : 1) : new Date(v).getTime() || 0
    return toNumber(b.created_at) - toNumber(a.created_at)
  })[0] : null

  return <div className="ah-page ah15-homelab">
    <div className="ah-page-heading">
      <div><span className="ah-kicker">HOMELAB · NUR LESERECHTE</span><h1>Dein <em>Homelab.</em></h1><p>Proxmox-Status, ProxMenux-Warnungen und Backups an einem Ort.</p></div>
      <button className="ah-secondary-action" type="button" onClick={() => void load(true)} disabled={loading}>
        <Icon name="activity" size={17} /> {loading ? 'Aktualisiere …' : 'Aktualisieren'}
      </button>
    </div>
    {pageError && <p className="ah-notice ah-error" role="alert">{pageError}</p>}
    <div className="ah15-monitor-hero">
      <div className="ah15-monitor-top">
        <div><span className="ah-card-kicker">PROXMENUX MONITOR</span><h2><span className={`ah-status-dot ${pm?.online ? 'ok' : ''}`}/> {pm?.configured ? (pm.online ? 'Monitor verbunden' : 'Verbindung prüfen') : 'Noch nicht verbunden'}</h2></div>
        <span className="ah15-readonly"><Icon name="shield" size={15}/> Read-only</span>
      </div>
      {!pm?.configured ? <div className="ah15-connect-help">
        <p>Die Anbindung ist bereits vorbereitet. Verbinde den ProxMenux Monitor mit einem <b>Read-only-API-Token</b> – ohne Zugriff auf VM-Steuerung oder den Proxmox-Host.</p>
        <div className="ah15-steps"><span>1. In ProxMenux unter Sicherheit einen Read-only-Token erstellen</span><span>2. Auf dem Alltagshelfer-Server die <code>.env</code> ergänzen</span><span>3. Nur den API-Container neu starten</span></div>
        <pre className="ah15-config-sample">PROXMENUX_URL=http://DEINE-PROXMOX-IP:8008{'\n'}PROXMENUX_API_TOKEN=DEIN_READ_ONLY_TOKEN</pre>
        <p className="ah-muted">Token und Monitor-URL werden nur serverseitig verwendet; die App erhält keine Zugangsdaten.</p>
      </div> : <>
        {pm.online ? <div className="ah15-connection-line"><Icon name="server" size={17} /><b>{details?.host.hostname || 'ProxMenux'}</b><span>{details?.host.pve_version || 'Proxmox VE'}</span><small>{pm.generated_at ? `Abgerufen ${new Date(pm.generated_at * 1000).toLocaleTimeString('de-DE', {hour:'2-digit',minute:'2-digit'})}` : ''}</small></div>
          : <p className="ah-notice ah-error">{pm.error || 'Verbindungsfehler'}. Prüfe IP, Port 8008, Token und die Netzverbindung vom Docker-Host.</p>}
        {pm.online && <div className="ah15-meters"><Meter label="CPU" value={system?.cpu_usage} /><Meter label="RAM" value={system?.memory_usage} /><div className="ah15-uptime"><span>Uptime</span><b>{prettyUptime(system?.uptime)}</b></div></div>}
        {detailsError && <p className="ah-notice ah-error">Zusätzliche Monitor-Daten: {detailsError}</p>}
      </>}
    </div>

    <div className="ah-stat-grid ah15-stats">
      <div className="ah-stat"><span className="ah-stat-icon cyan"><Icon name="server" size={20}/></span><strong>{overview?.proxmox.connected ? nodes.length : (loading ? '…' : '—')}</strong><span>Proxmox-Nodes</span></div>
      <div className="ah-stat"><span className="ah-stat-icon green"><Icon name="container" size={20}/></span><strong>{activeCount ?? '—'}</strong><span>Aktive VMs & LXCs</span></div>
      <div className="ah-stat"><span className="ah-stat-icon orange"><Icon name="activity" size={20}/></span><strong>{alertCount ?? '—'}</strong><span>Aktive Warnungen</span></div>
      <div className="ah-stat"><span className="ah-stat-icon violet"><Icon name="storage" size={20}/></span><strong>{details && !details.section_errors.backups ? backups.length : '—'}</strong><span>Backups (lokaler Node)</span></div>
    </div>

    <div className="ah-home-grid ah15-grid">
      <section className="ah-card">
        <div className="ah-section-heading"><div><span className="ah-card-kicker">SYSTEMZUSTAND</span><h2>Health Monitor</h2></div><span className={`ah15-health-pill ${isCritical(health) ? 'critical' : isWarning(health) ? 'warning' : pm?.online ? 'ok' : ''}`}>{pm?.online ? statusLabel(health) : 'Keine Daten'}</span></div>
        {pm?.online ? <>
          {pm.errors.length > 0 ? pm.errors.map((row, i) => {
            const obj: Record<string, unknown> = typeof row === 'string' ? { title: row } : row
            return <Alert key={i} title={String(obj.title ?? obj.message ?? obj.category ?? obj.error ?? 'Systemwarnung')} level={String(obj.severity ?? obj.status ?? 'warning')} description={typeof obj.title === 'string' && typeof obj.message === 'string' ? obj.message : ''} />
          }) : <div className="ah15-ok-row"><Icon name="shield" size={19}/> Keine aktiven Warnungen gemeldet</div>}
          {details?.health_categories && details.health_categories.length > 0 && <div className="ah15-health-list">{details.health_categories.map((item, i) => <div key={`${item.name}-${i}`}><span>{item.name.replaceAll('_', ' ')}</span><b className={isCritical(item.status) ? 'ah15-text-danger' : isWarning(item.status) ? 'ah15-text-warn' : ''}>{statusLabel(item.status)}</b></div>)}</div>}
        </> : <p className="ah-muted">{pm?.configured ? pm.error : 'Aktiviere ProxMenux für detaillierte Gesundheitsprüfungen.'}</p>}
        {details?.section_errors.health_details && <small className="ah15-section-error">Health-Details: {errorLabels[details.section_errors.health_details] || 'Nicht verfügbar'}</small>}
      </section>

      <section className="ah-card">
        <div className="ah-section-heading"><div><span className="ah-card-kicker">PROXMOX API</span><h2>Deine Nodes</h2></div><Link className="ah-icon-btn" to="/homelab/setup" title="Proxmox konfigurieren"><Icon name="settings" size={18}/></Link></div>
        {overview?.proxmox.connected ? <>{nodes.map(n => <div key={n.node} className="ah-node"><div className="ah-node-title"><Icon name="server" size={18}/><b>{n.node}</b><span className={`ah-small-status ${n.status === 'online' ? 'ok' : 'warn'}`}>{n.status}</span></div><div className="ah-node-metrics"><span>CPU <strong>{percent(n.cpu_ratio, true)}</strong></span><span>RAM <strong>{percent(n.memory_ratio, true)}</strong></span><span>Disk <strong>{percent(n.disk_ratio, true)}</strong></span></div></div>)}<p className="ah-muted ah-spaced">{overview.services.length} konfigurierte HTTP-Dienste</p></>
          : <div className="ah-empty"><p>Proxmox-API noch nicht verbunden. ProxMenux kann trotzdem unabhängig davon genutzt werden.</p><Link className="ah-secondary-action" to="/homelab/setup">Proxmox verbinden</Link></div>}
        {overview?.proxmox.error && <p className="ah-notice ah-error">{overview.proxmox.error}</p>}
      </section>
    </div>

    <section className="ah-card ah15-section-spaced">
      <div className="ah-section-heading"><div><span className="ah-card-kicker">DEINE VIRTUALISIERUNG</span><h2>VMs & Container</h2></div><span className="ah-muted">{knownGuests ? `${liveGuests.length} insgesamt` : 'Keine Daten'}</span></div>
      <div className="ah15-filters"><div className="ah15-filter-buttons">{(['all', 'running', 'stopped'] as const).map(f => <button type="button" key={f} className={filter === f ? 'is-active' : ''} onClick={() => setFilter(f)}>{f === 'all' ? 'Alle' : f === 'running' ? 'Laufend' : 'Gestoppt'}</button>)}</div><input type="search" aria-label="VM oder Container suchen" placeholder="Name oder VMID suchen" value={search} onChange={e => setSearch(e.target.value)} /></div>
      {knownGuests ? (guests.length ? <div className="ah-guests-grid ah15-guest-grid">{guests.slice(0, 100).map((g, i) => <div className="ah-guest" key={`${g.node}-${g.vmid}-${i}`}><span className={`ah-guest-dot ${g.status === 'running' ? 'ok' : ''}`}/><div><b>{g.name}</b><small>#{g.vmid ?? '?'} · {g.type === 'lxc' ? 'LXC' : 'VM'}{g.node ? ` · ${g.node}` : ''}</small></div><span className={`ah15-guest-status ${g.status === 'running' ? 'ok' : ''}`}>{statusLabel(g.status)}</span></div>)}</div> : <p className="ah-muted">Keine Gäste passend zum Filter gefunden.</p>) : <p className="ah-muted">Verbinde Proxmox oder ProxMenux, um deine VMs und LXCs anzuzeigen.</p>}
      {details?.section_errors.guests && <small className="ah15-section-error">ProxMenux-VM-Liste: {errorLabels[details.section_errors.guests]}. {overview?.proxmox.connected ? 'Es werden die Proxmox-Daten angezeigt.' : ''}</small>}
    </section>

    <div className="ah-home-grid ah15-grid ah15-section-spaced">
      <section className="ah-card">
        <div className="ah-section-heading"><div><span className="ah-card-kicker">BACKUP-ÜBERSICHT</span><h2>Letzte Sicherungen</h2></div><Icon name="storage" size={20}/></div>
        {details && !details.section_errors.backups ? <>{latestBackup && <p className="ah15-featured-backup">Letztes Backup: <b>{prettyTime(latestBackup.created_at)}</b></p>}{backups.length ? backups.slice(0, 8).map((b, i) => <div className="ah15-backup-row" key={`${b.vmid}-${i}`}><span className="ah15-backup-icon"><Icon name="storage" size={17}/></span><div><b>#{b.vmid ?? '?'} · {b.storage || b.name || 'Backup'}</b><small>{prettyTime(b.created_at)} · {prettySize(b.size)}</small></div></div>) : <p className="ah-muted">Keine Backups auf diesem ProxMenux-Node gemeldet.</p>}</> : <p className="ah-muted">{details?.section_errors.backups ? errorLabels[details.section_errors.backups] : 'Backups werden nach der ProxMenux-Anbindung angezeigt.'}</p>}
        <p className="ah-hint">ProxMenux listet Backups des lokalen Nodes. Das ist keine clusterweite Backupgarantie.</p>
      </section>
      <section className="ah-card">
        <div className="ah-section-heading"><div><span className="ah-card-kicker">BENACHRICHTIGUNGEN</span><h2>Letzte Ereignisse</h2></div><Icon name="reminders" size={19}/></div>
        {details && !details.section_errors.notifications ? (details.notifications.length ? details.notifications.slice(0, 8).map((n, i) => <Alert key={`${n.time}-${i}`} level={n.severity} title={n.title || 'ProxMenux-Ereignis'} description={`${n.time ? prettyTime(n.time) : ''}${n.channel ? ` · ${n.channel}` : ''}${n.message ? ` · ${n.message}` : ''}`} />) : <p className="ah-muted">Noch keine Ereignisse in ProxMenux vorhanden.</p>) : <p className="ah-muted">{details?.section_errors.notifications ? errorLabels[details.section_errors.notifications] : 'Nachrichten erscheinen nach der Anbindung.'}</p>}
        <p className="ah-hint">Telegram-Benachrichtigungen sendet weiterhin ProxMenux. Alltagshelfer versendet diese Ereignisse nicht noch einmal.</p>
      </section>
    </div>
    <div className="ah15-footnote"><span>Read-only · Keine Start-/Stop-/Update-Befehle · Abfragen nur beim Öffnen/Neuladen</span><a href="https://proxmenux.com/en/docs/monitor/api/" target="_blank" rel="noopener noreferrer">ProxMenux API-Doku ↗</a></div>
  </div>
}
