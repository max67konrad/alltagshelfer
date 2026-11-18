export type AIModelKey = 'groq' | 'openai_luna' | 'openai_sol' | 'claude_sonnet'

export interface AIModel {
  id: AIModelKey
  label: string
  provider: string
  description: string
  available: boolean
  price_input_usd_per_million: number
  price_output_usd_per_million: number
}

export interface AIModelConfig {
  selected: AIModelKey
  selected_available: boolean
  description: string
  models: AIModel[]
}

export interface AICompareResult {
  model_key: AIModelKey
  success: boolean
  answer: string
  error?: string
  duration_ms: number
  input_tokens: number | null
  output_tokens: number | null
  estimated_usd: number | null
}

export interface AIComparison {
  results: AICompareResult[]
  prompt_is_stored: boolean
  selection_changed: boolean
  note: string
}

export interface AIUsage {
  period_days: number
  models: {
    model_key: string
    requests: number
    failed: number
    known_input_tokens: number
    known_output_tokens: number
    cost_known_requests: number
    estimated_usd: number
  }[]
  note: string
}

async function request<T>(path: string, method: string, body?: object): Promise<T> {
  const response = await fetch('/api/ai-models' + path, {
    method,
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json' },
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
  })
  if (!response.ok) {
    let message = 'HTTP ' + response.status
    try {
      const payload = await response.json()
      if (typeof payload.detail === 'string') message = payload.detail
    } catch { /* response may be empty or offline */ }
    throw new Error(message)
  }
  return await response.json() as T
}

export const getAIModelConfig = () => request<AIModelConfig>('', 'GET')
export const selectAIModel = (model_key: AIModelKey) =>
  request<AIModelConfig>('', 'PATCH', { model_key })
export const getAIUsage = () => request<AIUsage>('/usage', 'GET')
export const compareAIModels = (model_a: AIModelKey, model_b: AIModelKey, prompt: string) =>
  request<AIComparison>('/compare', 'POST', { model_a, model_b, prompt })
