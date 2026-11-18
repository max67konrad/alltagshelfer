import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { compareAIModels, getAIModelConfig, getAIUsage, selectAIModel } from '../aiModelsApi'
import type { AIComparison, AIModelConfig, AIModelKey, AIUsage } from '../aiModelsApi'
import Icon from '../ui/Icon'
import { errorMessage } from '../pages/dailyUtils'

const SAMPLE = 'Ich habe heute zwei dringende Aufgaben, ein Kundengespräch um 13 Uhr und eine ' +
  'Stunde freie Zeit. Wie sollte ich meinen Vormittag planen und was erledige ich zuerst?'

function cost(value: number | null) {
  return value === null ? 'Keine Tokenkosten verfügbar' : 'ca. $' + value.toFixed(5)
}

export default function AIModelControl({ compact = false }: { compact?: boolean }) {
  const [config, setConfig] = useState<AIModelConfig | null>(null)
  const [usage, setUsage] = useState<AIUsage | null>(null)
  const [question, setQuestion] = useState(SAMPLE)
  const [modelA, setModelA] = useState<AIModelKey>('groq')
  const [modelB, setModelB] = useState<AIModelKey>('openai_sol')
  const [comparison, setComparison] = useState<AIComparison | null>(null)
  const [busy, setBusy] = useState(false)
  const [comparing, setComparing] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  useEffect(() => {
    let active = true
    void getAIModelConfig().then(data => {
      if (!active) return
      setConfig(data)
      const ready = data.models.filter(item => item.available)
      if (ready.length > 1) {
        setModelA(ready[0].id)
        setModelB(ready[1].id)
      }
    }).catch(err => { if (active) setError(errorMessage(err)) })
    if (!compact) void getAIUsage()
      .then(data => { if (active) setUsage(data) }).catch(() => {})
    return () => { active = false }
  }, [compact])

  async function select(key: AIModelKey) {
    if (!config || busy || config.selected === key) return
    const next = config.models.find(item => item.id === key)
    const current = config.models.find(item => item.id === config.selected)
    if (!next?.available) return
    if (next.provider !== current?.provider && !window.confirm(
      'Wirklich zu ' + next.provider + ' wechseln?\n\n' +
      'Deine nächsten KI-Nachrichten können Chatverlauf, Kalender- und Aufgabeninformationen ' +
      'enthalten und werden an diesen Anbieter übertragen. Es gibt keinen automatischen Fallback.'
    )) return
    setBusy(true); setError(''); setNotice('')
    try {
      setConfig(await selectAIModel(key))
      setNotice('Aktiv: ' + next.label)
    } catch (err) { setError(errorMessage(err)) }
    finally { setBusy(false) }
  }

  async function compare(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (comparing || modelA === modelB || question.trim().length < 20) return
    setComparing(true); setError(''); setComparison(null)
    try {
      setComparison(await compareAIModels(modelA, modelB, question.trim()))
      void getAIUsage().then(setUsage).catch(() => {})
    } catch (err) { setError(errorMessage(err)) }
    finally { setComparing(false) }
  }

  const ready = config?.models.filter(item => item.available) || []

  if (compact) return <div className="ah20-compact">
    <Icon name="sparkle" size={16}/>
    <label htmlFor="ah20-chat-select">KI-Modell</label>
    {config
      ? <select id="ah20-chat-select" value={config.selected} disabled={busy}
          onChange={event => void select(event.target.value as AIModelKey)}>
          {config.models.map(item => <option key={item.id} value={item.id}
            disabled={!item.available}>
            {item.label}{item.available ? '' : ' (nicht eingerichtet)'}
          </option>)}
        </select>
      : <span>Wird geladen …</span>}
    {notice && <span className="ah20-notice" role="status">{notice}</span>}
    {error && <span className="ah20-error" role="alert">{error}</span>}
  </div>

  return <section className="ah-card ah20-model-lab">
    <div className="ah-section-heading"><div>
      <span className="ah-card-kicker">KI-UPGRADE · v0.20</span>
      <h2>Modelle & Qualitätsvergleich</h2>
    </div><Icon name="sparkle" size={22}/></div>
    <p className="ah-muted">
      Groq bleibt dein Standard. Weitere Anbieter aktivierst du über ihre
      API-Schlüssel auf dem Server, nicht im Browser. Die Auswahl gilt
      für neue Antworten im KI-Chat, nicht für automatische Kalenderaktionen.
    </p>
    {error && <p className="ah-notice ah-error" role="alert">{error}</p>}
    {notice && <p className="ah-notice" role="status">{notice}</p>}
    {!config && !error && <p className="ah-muted">KI-Einstellungen werden geladen …</p>}
    {config && <>
      <div className="ah20-model-grid">
        {config.models.map(item => <div key={item.id} className={
          'ah20-model-card' + (config.selected === item.id ? ' is-active' : '')
        }>
          <div className="ah20-model-header"><span>{item.provider}</span>
            <span className={item.available ? 'is-ready' : 'is-missing'}>
              {item.available ? 'Bereit' : 'Key fehlt'}
            </span>
          </div>
          <b>{item.label}</b>
          <p>{item.description}</p>
          <small>{item.price_input_usd_per_million} USD Eingabe /
            {item.price_output_usd_per_million} USD Ausgabe je Mio. Token (Richtwerte)</small>
          <button type="button" className="ah-secondary-action"
            disabled={busy || !item.available || config.selected === item.id}
            onClick={() => void select(item.id)}>
            {config.selected === item.id ? 'Aktuell ausgewählt'
              : item.available ? 'Im Chat verwenden' : 'Nicht eingerichtet'}
          </button>
        </div>)}
      </div>
      <p className="ah-hint">
        Falls ein API-Key fehlt: OPENAI_API_KEY bzw. ANTHROPIC_API_KEY
        in der .env deiner VM setzen und den API-Container neu starten.
        Nie Schlüssel in GitHub oder in Chat-Nachrichten schreiben.
        Richtpreise: Stand 18.11.2026, Änderungen beim Anbieter möglich.
      </p>
      <div className="ah20-rule"/>
      <h3>Zwei Modelle vergleichen</h3>
      <p className="ah-muted">
        Die gleiche Testfrage geht an beide Modelle, ohne Chatverlauf
        und ohne Aktionen. Der Vergleich verursacht zwei kostenpflichtige
        API-Anfragen; höchstens fünf Vergleiche pro 24 Stunden.
      </p>
      <form className="ah20-compare-form" onSubmit={event => void compare(event)}>
        <label>Testfrage (20–700 Zeichen)
          <textarea rows={3} minLength={20} maxLength={700} required
            value={question} onChange={event => setQuestion(event.target.value)}/>
        </label>
        <div className="ah20-compare-pair">
          <label>Modell A
            <select value={modelA} onChange={event => setModelA(event.target.value as AIModelKey)}>
              {ready.map(item => <option key={item.id} value={item.id}>{item.label}</option>)}
            </select>
          </label>
          <label>Modell B
            <select value={modelB} onChange={event => setModelB(event.target.value as AIModelKey)}>
              {ready.map(item => <option key={item.id} value={item.id}>{item.label}</option>)}
            </select>
          </label>
        </div>
        <button type="submit" className="ah-primary-action"
          disabled={ready.length < 2 || modelA === modelB || comparing || question.trim().length < 20}>
          {comparing ? 'Vergleich läuft …' : 'Jetzt vergleichen'}
        </button>
      </form>
      {ready.length < 2 && <p className="ah-hint">
        Ein zweiter konfigurierter Anbieter ist für den Vergleich nötig.
      </p>}
      {comparison && <div className="ah20-comparison" aria-live="polite">
        {comparison.results.map(result => <article key={result.model_key} className="ah20-result">
          <h4>{config.models.find(model => model.id === result.model_key)?.label || result.model_key}</h4>
          {result.success ? <>
            <div className="ah20-result-meta">
              <span>{(result.duration_ms / 1000).toFixed(1)} s</span>
              <span>{result.input_tokens ?? '–'} Input-Token</span>
              <span>{result.output_tokens ?? '–'} Output-Token</span>
              <span>{cost(result.estimated_usd)}</span>
            </div>
            <p>{result.answer}</p>
            <button type="button" className="ah-secondary-action"
              disabled={busy || config.selected === result.model_key}
              onClick={() => void select(result.model_key)}>
              Dieses Modell verwenden
            </button>
          </> : <p className="ah20-error">{result.error || 'Anfrage fehlgeschlagen'}</p>}
        </article>)}
      </div>}
      <div className="ah20-rule"/>
      <h3>Nutzung der letzten 30 Tage</h3>
      {usage?.models.length ? <div className="ah20-usage">
        {usage.models.map(item => <div key={item.model_key} className="ah20-usage-row">
          <b>{config.models.find(model => model.id === item.model_key)?.label || item.model_key}</b>
          <span>{item.requests} Anfragen</span><span>{item.failed} Fehler</span>
          <span>{item.cost_known_requests
            ? 'Mindestens ca. $' + item.estimated_usd.toFixed(4)
            : 'Kosten nicht erfasst'}</span>
        </div>)}
      </div> : <p className="ah-muted">Seit dem Update sind noch keine KI-Metriken vorhanden.</p>}
      <p className="ah-hint">
        In der KI-Nutzungsstatistik werden keine Prompts, Antworten oder
        Zugangsdaten gespeichert. Kosten sind nur grobe Schätzungen aus
        gelieferten Tokenzahlen, keine Anbieter-Rechnung.
      </p>
    </>}
  </section>
}
