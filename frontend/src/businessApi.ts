import type {
  BusinessAIMode,
  BusinessAIOutput,
  BusinessMarketScope,
  BusinessOpportunity,
  BusinessOpportunityStatus,
  BusinessProfile,
  BusinessRadarResponse,
  BusinessRadarRun,
  BusinessTechnicalLevel,
  Idea,
} from './types'

const API_BASE = '/api'

async function request<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    credentials: 'same-origin',
    headers: {
      'Content-Type': 'application/json',
      ...options.headers,
    },
  })

  if (!response.ok) {
    let message = `HTTP ${response.status}`
    try {
      const body = await response.json()
      if (body.detail) message = body.detail
    } catch {
      // Ignore non-JSON responses.
    }
    throw new Error(message)
  }

  return response.json()
}

export function getBusinessProfile(): Promise<BusinessProfile> {
  return request<BusinessProfile>('/business/profile')
}

export function updateBusinessProfile(
  update: {
    preferred_types?: string[]
    goals?: string[]
    budget_max?: number | null
    hours_per_week?: number | null
    technical_level?: BusinessTechnicalLevel
    market_scope?: BusinessMarketScope
    interests?: string | null
    avoid_topics?: string | null
  },
): Promise<BusinessProfile> {
  return request<BusinessProfile>('/business/profile', {
    method: 'PUT',
    body: JSON.stringify(update),
  })
}

export function getBusinessOpportunities(
  status?: BusinessOpportunityStatus,
): Promise<BusinessOpportunity[]> {
  const suffix = status
    ? `?status=${encodeURIComponent(status)}`
    : ''
  return request<BusinessOpportunity[]>(`/business/opportunities${suffix}`)
}

export function getBusinessOpportunity(
  opportunityId: number,
): Promise<BusinessOpportunity> {
  return request<BusinessOpportunity>(`/business/opportunities/${opportunityId}`)
}

export function updateBusinessOpportunity(
  opportunityId: number,
  status: BusinessOpportunityStatus,
): Promise<BusinessOpportunity> {
  return request<BusinessOpportunity>(`/business/opportunities/${opportunityId}`, {
    method: 'PATCH',
    body: JSON.stringify({ status }),
  })
}

export function generateBusinessOpportunities(
  focus: string,
  count = 4,
): Promise<BusinessOpportunity[]> {
  return request<BusinessOpportunity[]>('/business/generate', {
    method: 'POST',
    body: JSON.stringify({
      focus: focus.trim() || null,
      count,
    }),
  })
}

export function getBusinessRadarRuns(): Promise<BusinessRadarRun[]> {
  return request<BusinessRadarRun[]>('/business/radar')
}

export function runBusinessRadar(
  focus: string,
  count = 4,
): Promise<BusinessRadarResponse> {
  return request<BusinessRadarResponse>('/business/radar', {
    method: 'POST',
    body: JSON.stringify({ focus, count }),
  })
}

export function getBusinessAIOutputs(
  opportunityId: number,
): Promise<BusinessAIOutput[]> {
  return request<BusinessAIOutput[]>(`/business/opportunities/${opportunityId}/ai`)
}

export function runBusinessAIAnalysis(
  opportunityId: number,
  mode: BusinessAIMode,
): Promise<BusinessAIOutput> {
  return request<BusinessAIOutput>(`/business/opportunities/${opportunityId}/ai/${mode}`, {
    method: 'POST',
  })
}

export function convertBusinessOpportunityToIdea(
  opportunityId: number,
): Promise<Idea> {
  return request<Idea>(`/business/opportunities/${opportunityId}/to-idea`, {
    method: 'POST',
  })
}
