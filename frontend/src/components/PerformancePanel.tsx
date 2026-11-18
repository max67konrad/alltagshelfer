import { useEffect, useState } from 'react'
import Icon from '../ui/Icon'
import {
  PERFORMANCE_UPDATED, getPerformanceSamples, recentPerformanceSummary, resetPerformanceSamples,
} from '../performanceMetrics'

/** Diagnostic data exists in memory only; no background uploads or tracking. */
export default function PerformancePanel() {
  const [samples, setSamples] = useState(getPerformanceSamples)
  useEffect(() => {
    const update = () => setSamples(getPerformanceSamples())
    window.addEventListener(PERFORMANCE_UPDATED, update)
    return () => window.removeEventListener(PERFORMANCE_UPDATED, update)
  }, [])
  const summary = recentPerformanceSummary(samples)
  return <section className="ah-card ah23-perf-panel" aria-labelledby="ah23-perf-heading">
    <div className="ah-section-heading">
      <div><span className="ah-card-kicker">PERFORMANCE</span><h2 id="ah23-perf-heading">Ladezeiten auf diesem Gerät</h2></div>
      <Icon name="activity" size={22}/>
    </div>
    <p className="ah-muted">Gemessen werden nur die Laufzeiten von Datenabfragen seit dem Öffnen der App – keine Inhalte, Zugänge oder persönlichen Daten. Bei einem App-Neustart sind die Werte wieder leer.</p>
    {summary.length === 0
      ? <p className="ah-hint">Noch keine Messwerte. Öffne einmal „Heute“ und kehre dann hierher zurück.</p>
      : <div className="ah23-perf-rows" role="list">
          {summary.map(item => <div className="ah-setting-line" role="listitem" key={item.area}>
            <span>{item.area}<small>{item.count} Messung{item.count === 1 ? '' : 'en'} · Ø {item.averageMs} ms</small></span>
            <b>{item.ok ? item.latestMs + ' ms' : 'Fehler'}</b>
          </div>)}
        </div>}
    <div className="ah-form-actions">
      <button type="button" className="ah-secondary-action" onClick={() => resetPerformanceSamples()}
        disabled={samples.length === 0}>Messwerte zurücksetzen</button>
    </div>
    <p className="ah-hint">Das sind API-Antwortzeiten, keine vollständigen Seitenladezeiten. Für eine aussagekräftige Messung dieselben Schritte mehrfach über WLAN und VPN testen.</p>
  </section>
}
