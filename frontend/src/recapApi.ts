import type {
  DailyRecap,
} from './types'

export async function getDailyRecap(): Promise<DailyRecap> {
  const response = await fetch(
    '/api/assistant/recap',
    {
      credentials: 'same-origin',
    },
  )

  if (!response.ok) {
    let message = `HTTP ${response.status}`

    try {
      const body = await response.json()
      if (body.detail) {
        message = body.detail
      }
    } catch {
      // Ignore non-JSON error bodies.
    }

    throw new Error(message)
  }

  return response.json()
}
