/** Client-only visual preferences. Never stores user content, tokens or API data. */
export type ThemePreference = 'system' | 'dark' | 'light'
export type GlassPreference = 'balanced' | 'reduced'

export interface AppearancePreferences {
  theme: ThemePreference
  glass: GlassPreference
}

const STORAGE_KEY = 'alltagshelfer.appearance.v1'
export const APPEARANCE_CHANGED = 'alltagshelfer:appearance-changed'

export const DEFAULT_APPEARANCE: AppearancePreferences = {
  theme: 'system',
  glass: 'balanced',
}

export function parseAppearance(value: unknown): AppearancePreferences {
  if (!value || typeof value !== 'object' || Array.isArray(value)) {
    return { ...DEFAULT_APPEARANCE }
  }
  const record = value as Record<string, unknown>
  return {
    theme: record.theme === 'light' || record.theme === 'dark' ? record.theme : 'system',
    glass: record.glass === 'reduced' ? 'reduced' : 'balanced',
  }
}

export function resolveAppearanceTheme(
  theme: ThemePreference,
  systemPrefersDark: boolean,
): 'dark' | 'light' {
  return theme === 'system' ? (systemPrefersDark ? 'dark' : 'light') : theme
}

export function loadAppearance(): AppearancePreferences {
  try {
    return parseAppearance(JSON.parse(window.localStorage.getItem(STORAGE_KEY) ?? 'null'))
  } catch {
    return { ...DEFAULT_APPEARANCE }
  }
}

export function applyAppearance(preferences: AppearancePreferences): void {
  const prefersDark = window.matchMedia?.('(prefers-color-scheme: dark)')?.matches ?? true
  const resolved = resolveAppearanceTheme(preferences.theme, prefersDark)
  document.documentElement.dataset.ahTheme = resolved
  document.documentElement.dataset.ahGlass = preferences.glass
  document.documentElement.style.colorScheme = resolved

  // Keep the iPhone browser/status-bar background in sync with the active appearance.
  const meta = document.querySelector<HTMLMetaElement>('meta[name="theme-color"]')
  meta?.setAttribute('content', resolved === 'dark' ? '#101728' : '#f0f4fc')
}

export function saveAppearance(preferences: AppearancePreferences): void {
  const normalized = parseAppearance(preferences)
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(normalized))
  } catch {
    // Some private browsing modes disallow storage; still apply this session.
  }
  applyAppearance(normalized)
  window.dispatchEvent(new CustomEvent(APPEARANCE_CHANGED, { detail: normalized }))
}

export function initializeAppearance(): void {
  applyAppearance(loadAppearance())
  // Set up once before React mounts; the setting reacts to system mode changes.
  const media = window.matchMedia?.('(prefers-color-scheme: dark)')
  media?.addEventListener?.('change', () => {
    const preferences = loadAppearance()
    if (preferences.theme === 'system') applyAppearance(preferences)
  })
}
