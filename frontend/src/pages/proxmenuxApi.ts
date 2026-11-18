export type MonitorRecord = Record<string, unknown>

export interface ProxmenuxSummary {
  configured: boolean
  online: boolean
  error: string | null
  system: MonitorRecord | null
  health: MonitorRecord | null
  errors: Array<MonitorRecord | string>
  notifications: unknown[]
  generated_at?: number
}

export interface ProxmenuxGuest {
  vmid: number | null
  name: string
  type: 'qemu' | 'lxc'
  status: string
  node: string
  cpu: number | null
  memory_used: number | null
  memory_total: number | null
}

export interface ProxmenuxBackup {
  vmid: number | null
  name: string
  storage: string
  size: number | null
  created_at: string
  format: string
}

export interface ProxmenuxNotification {
  title: string
  message: string
  severity: string
  channel: string
  time: string
}

export interface ProxmenuxDetails {
  configured: boolean
  online: boolean
  generated_at: number | null
  host: { hostname: string; pve_version: string; kernel: string }
  guests: ProxmenuxGuest[]
  backups: ProxmenuxBackup[]
  notifications: ProxmenuxNotification[]
  health_categories: Array<{ name: string; status: string }>
  section_errors: Record<string, string>
}

async function proxmenuxRequest<T>(path: string): Promise<T> {
  const response = await fetch(`/api/proxmenux/${path}`, { credentials: 'same-origin', cache: 'no-store' })
  if (!response.ok) throw new Error(`ProxMenux: API-Fehler HTTP ${response.status}`)
  return response.json() as Promise<T>
}

export function getProxmenuxSummary(refresh = false): Promise<ProxmenuxSummary> {
  return proxmenuxRequest<ProxmenuxSummary>(`summary${refresh ? '?refresh=true' : ''}`)
}

export function getProxmenuxDetails(refresh = false): Promise<ProxmenuxDetails> {
  return proxmenuxRequest<ProxmenuxDetails>(`details${refresh ? '?refresh=true' : ''}`)
}

// Kept for older clients that use the lightweight history endpoint.
export function getProxmenuxHistory(): Promise<{ configured: boolean; items: ProxmenuxNotification[]; error?: string }> {
  return proxmenuxRequest('history')
}

export function metric(object: MonitorRecord | null, key: string): string {
  if (!object) return '—'
  const val = object[key]
  if (typeof val === 'number') return val.toFixed(val < 10 ? 1 : 0)
  if (typeof val === 'string') return val
  return '—'
}
