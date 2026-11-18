import { useState } from 'react'
import Icon from '../ui/Icon'
import {
  loadAppearance, saveAppearance,
  type AppearancePreferences, type ThemePreference,
} from '../appearance'

const choices: { id: ThemePreference; label: string; subtitle: string }[] = [
  { id: 'system', label: 'Automatisch', subtitle: 'Wie dein Gerät' },
  { id: 'dark', label: 'Dunkel', subtitle: 'Ruhig & kontrastreich' },
  { id: 'light', label: 'Hell', subtitle: 'Klar & freundlich' },
]

export default function AppearanceSettings() {
  const [preferences, setPreferences] = useState<AppearancePreferences>(loadAppearance)
  const update = (next: AppearancePreferences) => {
    setPreferences(next)
    saveAppearance(next)
  }

  return <section className="ah-card ah22-settings" aria-labelledby="ah22-appearance-heading">
    <div className="ah-section-heading">
      <div><span className="ah-card-kicker">DESIGN & DARSTELLUNG</span>
        <h2 id="ah22-appearance-heading">Dein Alltagshelfer</h2></div>
      <Icon name="sparkle" size={22} />
    </div>
    <p className="ah-muted">Wähle deinen Look. Die Einstellungen gelten nur auf diesem Gerät, werden sofort übernommen und benötigen keine Verbindung zum Server.</p>
    <fieldset className="ah22-appearance-fieldset">
      <legend>Farbschema</legend>
      <div className="ah22-theme-choices">
        {choices.map(choice => <label key={choice.id}
          className={'ah22-theme-option' + (preferences.theme === choice.id ? ' is-selected' : '')}>
          <input type="radio" name="alltagshelfer-theme" value={choice.id}
            checked={preferences.theme === choice.id}
            onChange={() => update({ ...preferences, theme: choice.id })} />
          <span className={'ah22-theme-preview ah22-preview-' + choice.id} aria-hidden="true">
            <i className="ah22-preview-bar" /><i className="ah22-preview-card" />
          </span>
          <b>{choice.label}</b>
          <small>{choice.subtitle}</small>
        </label>)}
      </div>
    </fieldset>
    <label className="ah-setting-line ah22-glass-toggle">
      <span><b>Glaseffekte reduzieren</b>
        <small>Weniger Transparenz und Unschärfe – besonders angenehm auf älteren Geräten.</small>
      </span>
      <input type="checkbox"
        checked={preferences.glass === 'reduced'}
        onChange={event => update({ ...preferences, glass: event.target.checked ? 'reduced' : 'balanced' })}/>
    </label>
    <p className="ah-hint">Bei aktivierter Einstellung „Bewegung reduzieren“ auf deinem Gerät verzichtet die App auf zusätzliche Animationen. Bei fehlender Browser-Unterstützung bleiben alle Flächen lesbar.</p>
  </section>
}
