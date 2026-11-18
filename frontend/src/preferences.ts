/** UI-only preferences, never stores tokens, calendar events, notes or drafts. */
export type HomeSection = 'calendar' | 'tasks' | 'reminders' | 'homelab' | 'news'
export type HomePreferences = Record<HomeSection, boolean>
export const DEFAULT_HOME_PREFERENCES: HomePreferences = {
  calendar: true, tasks: true, reminders: true, homelab: true, news: true,
}
const STORAGE_KEY = 'alltagshelfer.home.v1'
export const PREFERENCES_CHANGED = 'alltagshelfer:preferences-changed'

export function loadHomePreferences(): HomePreferences {
  try {
    const parsed: unknown = JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}')
    if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) {
      const values = parsed as Record<string, unknown>
      return {
        calendar: typeof values.calendar === 'boolean' ? values.calendar : true,
        tasks: typeof values.tasks === 'boolean' ? values.tasks : true,
        reminders: typeof values.reminders === 'boolean' ? values.reminders : true,
        homelab: typeof values.homelab === 'boolean' ? values.homelab : true,
        news: typeof values.news === 'boolean' ? values.news : true,
      }
    }
  } catch { /* Storage can be unavailable in private mode. */ }
  return { ...DEFAULT_HOME_PREFERENCES }
}

export function saveHomePreferences(value: HomePreferences): void {
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify(value)) } catch { /* Do not block the app. */ }
  window.dispatchEvent(new Event(PREFERENCES_CHANGED))
}
