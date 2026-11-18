import type {
  HomelabConfig,
  HomelabOverview,
  HomelabServiceConfig,
} from './types'

async function parseError(response: Response): Promise<string> {
  try {
    const body = await response.json()
    if (body && typeof body.detail === 'string') return body.detail
  } catch {
    // Ignore malformed error payloads.
  }
  return `HTTP ${response.status}`
}

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    credentials: 'same-origin',
    ...options,
    headers: {
      ...(options?.body ? { 'Content-Type': 'application/json' } : {}),
      ...(options?.headers ?? {}),
    },
  })
  if (!response.ok) throw new Error(await parseError(response))
  if (response.status === 204) return undefined as T
  return response.json()
}

export function getHomelabConfig(): Promise<HomelabConfig> {
  return request('/api/homelab/config')
}

export function getHomelabOverview(): Promise<HomelabOverview> {
  return request('/api/homelab/overview')
}

export function connectProxmox(payload: {
  label: string
  base_url: string
  token_id: string
  token_secret: string
  verify_ssl: boolean
}): Promise<{ integration: unknown; test: { version: string | null; release: string | null; resource_count: number } }> {
  return request('/api/homelab/proxmox/connect', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function disconnectProxmox(): Promise<void> {
  return request('/api/homelab/proxmox', { method: 'DELETE' })
}

export function createHomelabService(payload: {
  name: string
  url: string
  kind: string
  enabled: boolean
  timeout_seconds: number
  allow_insecure_tls: boolean
}): Promise<HomelabServiceConfig> {
  return request('/api/homelab/services', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function deleteHomelabService(id: number): Promise<void> {
  return request(`/api/homelab/services/${id}`, { method: 'DELETE' })
}
