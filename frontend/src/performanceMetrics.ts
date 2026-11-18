/** Volatile client-side timings. No URL, payload, prompt, calendar content or user IDs.
 * We deliberately do NOT persist this across logins or send any telemetry.
 */
export type PerformanceArea = 'Kalender' | 'Aufgaben' | 'Erinnerungen' | 'Homelab' | 'Nachrichten'
export type PerformanceSample = {
  area: PerformanceArea
  durationMs: number
  ok: boolean
  at: number
}
export const PERFORMANCE_UPDATED = 'alltagshelfer:performance-updated'
const MAX_SAMPLES = 30
const samples: PerformanceSample[] = []

export function recordPerformance(area: PerformanceArea, startedAt: number, ok: boolean, endedAt = performance.now()): void {
  if (!Number.isFinite(startedAt) || !Number.isFinite(endedAt) || endedAt < startedAt) return
  samples.unshift({
    area,
    durationMs: Math.round(endedAt - startedAt),
    ok,
    at: Date.now(),
  })
  if (samples.length > MAX_SAMPLES) samples.length = MAX_SAMPLES
  if (typeof window !== 'undefined') window.dispatchEvent(new Event(PERFORMANCE_UPDATED))
}

export function getPerformanceSamples(): PerformanceSample[] {
  return samples.map(sample => ({ ...sample }))
}

export function resetPerformanceSamples(): void {
  samples.length = 0
  if (typeof window !== 'undefined') window.dispatchEvent(new Event(PERFORMANCE_UPDATED))
}

export function recentPerformanceSummary(list: PerformanceSample[]): Array<{
  area: PerformanceArea; latestMs: number; averageMs: number; count: number; ok: boolean
}> {
  const grouped = new Map<PerformanceArea, PerformanceSample[]>()
  for (const sample of list) {
    const group = grouped.get(sample.area) ?? []
    group.push(sample)
    grouped.set(sample.area, group)
  }
  return Array.from(grouped.entries()).map(([area, entries]) => ({
    area,
    latestMs: entries[0].durationMs,
    averageMs: Math.round(entries.reduce((total, entry) => total + entry.durationMs, 0) / entries.length),
    count: entries.length,
    ok: entries[0].ok,
  }))
}
