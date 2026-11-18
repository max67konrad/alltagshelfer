import {
  useEffect,
  useMemo,
  useState,
} from 'react'
import type { FormEvent } from 'react'

import {
  connectProxmox,
  createHomelabService,
  deleteHomelabService,
  disconnectProxmox,
  getHomelabConfig,
  getHomelabOverview,
} from '../homelabApi'
import Icon from '../ui/Icon'
import type {
  HomelabConfig,
  HomelabOverview,
} from '../types'

function bytes(value: number): string {
  if (!value) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB', 'TB']
  let current = value
  let unit = 0
  while (current >= 1024 && unit < units.length - 1) {
    current /= 1024
    unit += 1
  }
  return `${current >= 10 || unit === 0 ? current.toFixed(0) : current.toFixed(1)} ${units[unit]}`
}

function percent(value: number): string {
  return `${Math.round(Math.max(0, Math.min(1, value)) * 100)}%`
}

function uptime(value: number): string {
  if (!value) return '–'
  const days = Math.floor(value / 86400)
  const hours = Math.floor((value % 86400) / 3600)
  return days > 0 ? `${days}d ${hours}h` : `${hours}h`
}

export default function HomelabPage() {
  const [config, setConfig] = useState<HomelabConfig | null>(null)
  const [overview, setOverview] = useState<HomelabOverview | null>(null)
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [showSetup, setShowSetup] = useState(false)

  const [baseUrl, setBaseUrl] = useState('https://192.168.178.100:8006')
  const [tokenId, setTokenId] = useState('')
  const [tokenSecret, setTokenSecret] = useState('')
  const [verifySsl, setVerifySsl] = useState(false)

  const [serviceName, setServiceName] = useState('')
  const [serviceUrl, setServiceUrl] = useState('')
  const [serviceKind, setServiceKind] = useState('service')

  async function load() {
    const [configData, overviewData] = await Promise.all([
      getHomelabConfig(),
      getHomelabOverview(),
    ])
    setConfig(configData)
    setOverview(overviewData)
    if (configData.proxmox) {
      setBaseUrl(configData.proxmox.base_url)
      setTokenId(configData.proxmox.token_id)
      setVerifySsl(configData.proxmox.verify_ssl)
    }
  }

  useEffect(() => {
    load().catch((err) => {
      setError(err instanceof Error ? err.message : 'Homelab konnte nicht geladen werden.')
    }).finally(() => setLoading(false))
  }, [])

  async function refresh() {
    setRefreshing(true)
    setError(null)
    try {
      setOverview(await getHomelabOverview())
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Status konnte nicht aktualisiert werden.')
    } finally {
      setRefreshing(false)
    }
  }

  async function handleConnect(event: FormEvent) {
    event.preventDefault()
    setSaving(true)
    setError(null)
    setNotice(null)
    try {
      const result = await connectProxmox({
        label: 'Proxmox',
        base_url: baseUrl,
        token_id: tokenId,
        token_secret: tokenSecret,
        verify_ssl: verifySsl,
      })
      setTokenSecret('')
      setNotice(`Proxmox verbunden${result.test.version ? ` · Version ${result.test.version}` : ''}.`)
      setShowSetup(false)
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Proxmox-Verbindung fehlgeschlagen.')
    } finally {
      setSaving(false)
    }
  }

  async function handleDisconnect() {
    if (!window.confirm('Proxmox-Verbindung wirklich entfernen?')) return
    await disconnectProxmox()
    setNotice('Proxmox-Verbindung entfernt.')
    await load()
  }

  async function handleAddService(event: FormEvent) {
    event.preventDefault()
    if (!serviceName.trim() || !serviceUrl.trim()) return
    setSaving(true)
    setError(null)
    try {
      await createHomelabService({
        name: serviceName.trim(),
        url: serviceUrl.trim(),
        kind: serviceKind,
        enabled: true,
        timeout_seconds: 4,
        allow_insecure_tls: serviceUrl.startsWith('https://'),
      })
      setServiceName('')
      setServiceUrl('')
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Service konnte nicht gespeichert werden.')
    } finally {
      setSaving(false)
    }
  }

  async function handleDeleteService(id: number) {
    await deleteHomelabService(id)
    await load()
  }

  const summary = useMemo(() => {
    const proxmox = overview?.proxmox
    const guests = proxmox?.guests ?? []
    const nodes = proxmox?.nodes ?? []
    const services = overview?.services ?? []
    return {
      nodesOnline: nodes.filter((item) => item.status === 'online').length,
      nodesTotal: nodes.length,
      guestsRunning: guests.filter((item) => item.status === 'running').length,
      guestsTotal: guests.filter((item) => !item.template).length,
      servicesOnline: services.filter((item) => item.status === 'online').length,
      servicesTotal: services.length,
      issues: (proxmox?.error ? 1 : 0)
        + nodes.filter((item) => item.status !== 'online').length
        + services.filter((item) => item.status !== 'online').length,
    }
  }, [overview])

  if (loading) {
    return <div className="homelab-page"><div className="route-loading">Homelab wird initialisiert ...</div></div>
  }

  return (
    <div className="homelab-page">
      <header className="homelab-hero">
        <div>
          <span className="eyebrow neon-eyebrow">INFRASTRUCTURE INTELLIGENCE</span>
          <h1>Homelab</h1>
          <p>Live-Überblick über Proxmox, VMs, LXCs, Storage und deine wichtigsten Dienste.</p>
        </div>
        <div className="homelab-hero-actions">
          <button type="button" className="secondary" onClick={() => setShowSetup((value) => !value)}>
            <Icon name="settings" size={16} /> Integration
          </button>
          <button type="button" className="primary" onClick={() => void refresh()} disabled={refreshing}>
            <Icon name="activity" size={16} /> {refreshing ? 'Prüfe ...' : 'Live prüfen'}
          </button>
        </div>
      </header>

      {error && <div className="banner error">{error}</div>}
      {notice && <div className="banner notice">{notice}</div>}

      <section className="homelab-summary-grid">
        <article className="homelab-summary-card">
          <span><Icon name="server" size={18} /> Proxmox Nodes</span>
          <strong>{summary.nodesOnline}/{summary.nodesTotal}</strong>
          <small>online</small>
        </article>
        <article className="homelab-summary-card">
          <span><Icon name="container" size={18} /> Gäste</span>
          <strong>{summary.guestsRunning}/{summary.guestsTotal}</strong>
          <small>running</small>
        </article>
        <article className="homelab-summary-card">
          <span><Icon name="activity" size={18} /> Services</span>
          <strong>{summary.servicesOnline}/{summary.servicesTotal}</strong>
          <small>online</small>
        </article>
        <article className={`homelab-summary-card ${summary.issues > 0 ? 'warning' : 'healthy'}`}>
          <span><Icon name="shield" size={18} /> Auffälligkeiten</span>
          <strong>{summary.issues}</strong>
          <small>{summary.issues > 0 ? 'prüfen' : 'alles ruhig'}</small>
        </article>
      </section>

      {showSetup && (
        <section className="homelab-setup-panel">
          <div className="homelab-section-title">
            <div><span className="eyebrow">PROXMOX API</span><h2>Read-only Verbindung</h2></div>
            {config?.proxmox && <button type="button" className="danger" onClick={() => void handleDisconnect()}>Trennen</button>}
          </div>
          <form className="homelab-connect-form" onSubmit={handleConnect}>
            <label>Proxmox URL<input value={baseUrl} onChange={(e) => setBaseUrl(e.target.value)} placeholder="https://192.168.178.100:8006" /></label>
            <label>Token-ID<input value={tokenId} onChange={(e) => setTokenId(e.target.value)} placeholder="assistant@pve!homelab" /></label>
            <label>Token Secret<input type="password" value={tokenSecret} onChange={(e) => setTokenSecret(e.target.value)} placeholder={config?.proxmox ? 'Nur zum Ändern neu eingeben' : '••••••••••••'} required /></label>
            <label className="homelab-checkbox"><input type="checkbox" checked={verifySsl} onChange={(e) => setVerifySsl(e.target.checked)} /> TLS-Zertifikat strikt prüfen</label>
            <button className="primary" disabled={saving || !tokenSecret}>{saving ? 'Teste Verbindung ...' : 'Verbinden & testen'}</button>
          </form>
          <p className="muted homelab-security-note">Nutze einen eigenen Proxmox API-Token mit ausschließlich Leserechten. Das Secret wird verschlüsselt gespeichert.</p>
        </section>
      )}

      <div className="homelab-main-grid">
        <section className="homelab-panel homelab-nodes-panel">
          <div className="homelab-section-title">
            <div><span className="eyebrow">PROXMOX</span><h2>Nodes</h2></div>
            <span className="homelab-version">{overview?.proxmox.version ? `PVE ${overview.proxmox.version}` : 'nicht verbunden'}</span>
          </div>
          {overview?.proxmox.error && <div className="homelab-inline-error">{overview.proxmox.error}</div>}
          {(overview?.proxmox.nodes.length ?? 0) === 0 && <div className="dashboard-empty">Noch keine Proxmox-Daten.</div>}
          <div className="homelab-node-list">
            {overview?.proxmox.nodes.map((node) => (
              <article key={node.node} className="homelab-node-card">
                <div className="homelab-card-head">
                  <div className="homelab-machine-icon"><Icon name="server" size={22} /></div>
                  <div><strong>{node.node}</strong><span className={`status-dot-label ${node.status}`}>{node.status}</span></div>
                  <small>Uptime {uptime(node.uptime)}</small>
                </div>
                <Metric label="CPU" value={node.cpu_ratio} detail={`${node.cpu_cores} Cores`} />
                <Metric label="RAM" value={node.memory_ratio} detail={`${bytes(node.memory_used)} / ${bytes(node.memory_total)}`} />
                <Metric label="Disk" value={node.disk_ratio} detail={`${bytes(node.disk_used)} / ${bytes(node.disk_total)}`} />
              </article>
            ))}
          </div>
        </section>

        <section className="homelab-panel homelab-services-panel">
          <div className="homelab-section-title">
            <div><span className="eyebrow">HEALTH CHECKS</span><h2>Dienste</h2></div>
            <span>{overview?.services.length ?? 0}</span>
          </div>
          <div className="homelab-service-list">
            {overview?.services.map((service) => (
              <article key={service.id} className="homelab-service-row">
                <span className={`homelab-service-pulse ${service.status}`} />
                <div><strong>{service.name}</strong><small>{service.url}</small></div>
                <div className="homelab-service-meta"><b>{service.status}</b><span>{service.latency_ms} ms</span></div>
              </article>
            ))}
            {(overview?.services.length ?? 0) === 0 && <p className="muted">Noch keine eigenen Services überwacht.</p>}
          </div>
          <form className="homelab-service-form" onSubmit={handleAddService}>
            <input value={serviceName} onChange={(e) => setServiceName(e.target.value)} placeholder="Service-Name" />
            <input value={serviceUrl} onChange={(e) => setServiceUrl(e.target.value)} placeholder="http://10.10.10.4/" />
            <select value={serviceKind} onChange={(e) => setServiceKind(e.target.value)}><option value="service">Service</option><option value="proxy">Proxy</option><option value="dns">DNS</option><option value="web">Web</option></select>
            <button className="secondary" disabled={saving}>+ Hinzufügen</button>
          </form>
          {config?.services.length ? (
            <div className="homelab-configured-services">
              {config.services.map((service) => (
                <button key={service.id} type="button" onClick={() => void handleDeleteService(service.id)} title="Überwachung entfernen">× {service.name}</button>
              ))}
            </div>
          ) : null}
        </section>
      </div>

      <section className="homelab-panel">
        <div className="homelab-section-title">
          <div><span className="eyebrow">COMPUTE</span><h2>VMs & LXCs</h2></div>
          <span>{overview?.proxmox.guests.filter((item) => !item.template).length ?? 0}</span>
        </div>
        <div className="homelab-guest-grid">
          {overview?.proxmox.guests.filter((item) => !item.template).map((guest) => (
            <article key={`${guest.type}-${guest.vmid}`} className="homelab-guest-card">
              <div className="homelab-card-head">
                <div className="homelab-machine-icon"><Icon name={guest.type === 'lxc' ? 'container' : 'server'} size={20} /></div>
                <div><strong>{guest.name}</strong><small>{guest.type.toUpperCase()} #{guest.vmid} · {guest.node}</small></div>
                <span className={`status-dot-label ${guest.status}`}>{guest.status}</span>
              </div>
              <div className="homelab-guest-metrics">
                <span>CPU <b>{percent(guest.cpu_ratio)}</b></span>
                <span>RAM <b>{percent(guest.memory_ratio)}</b></span>
                <span>Uptime <b>{uptime(guest.uptime)}</b></span>
              </div>
            </article>
          ))}
        </div>
      </section>

      <section className="homelab-panel">
        <div className="homelab-section-title"><div><span className="eyebrow">STORAGE</span><h2>Datastores</h2></div></div>
        <div className="homelab-storage-grid">
          {overview?.proxmox.storages.map((storage) => (
            <article key={`${storage.node}-${storage.storage}`} className="homelab-storage-card">
              <div><Icon name="storage" size={18} /><strong>{storage.storage}</strong><small>{storage.node}</small></div>
              <Metric label="Belegt" value={storage.usage_ratio} detail={`${bytes(storage.used)} / ${bytes(storage.total)}`} />
            </article>
          ))}
        </div>
      </section>

      <section className="homelab-readonly-note">
        <Icon name="shield" size={20} />
        <div><strong>v0.12 läuft bewusst read-only.</strong><p>Der Assistant darf dein Homelab beobachten und analysieren, aber noch keine VMs starten, Container stoppen oder Konfiguration ändern.</p></div>
      </section>
    </div>
  )
}

function Metric({ label, value, detail }: { label: string; value: number; detail: string }) {
  const clamped = Math.max(0, Math.min(1, value))
  return (
    <div className="homelab-metric">
      <div><span>{label}</span><small>{detail}</small><b>{percent(clamped)}</b></div>
      <div className="homelab-meter"><i style={{ width: `${clamped * 100}%` }} /></div>
    </div>
  )
}
