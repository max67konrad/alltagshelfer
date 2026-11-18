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
    <p className="ah-muted">Wähle deinen Look und die Intensität der dynamischen Glasoberfläche. Alles gilt nur auf diesem Gerät und benötigt keine Verbindung zum Server.</p>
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
    <fieldset className="ah-liquid-quality-controls">
      <legend>Glasqualität</legend>
      <div className="ah-liquid-quality-options" role="group" aria-label="Qualität der Glaseffekte">
        {([
          ['immersive', 'Immersiv', '60 FPS · WebGL und Lichtbrechung'],
          ['balanced', 'Ausgewogen', '30 FPS · weniger GPU-Last'],
          ['reduced', 'Reduziert', 'Ohne animierte Glasflächen'],
        ] as const).map(([value, label, description]) => <label key={value}
          className={'ah-liquid-quality-option' + (preferences.glass === value ? ' is-selected' : '')}>
          <input type="radio" name="alltagshelfer-liquid-quality" value={value}
            checked={preferences.glass === value}
            onChange={() => update({ ...preferences, glass: value })}/>
          <span className="ah-liquid-quality-indicator" aria-hidden="true"/>
          <span><b>{label}</b><small>{description}</small></span>
        </label>)}
      </div>
    </fieldset>
    <p className="ah-hint">Im immersiven Modus zeichnet deine GPU den Hintergrund in Echtzeit. Bei „Bewegung reduzieren“ wird die Animation automatisch angehalten. Text und Bedienelemente bleiben auch ohne WebGL nutzbar.</p>
  </section>
}
