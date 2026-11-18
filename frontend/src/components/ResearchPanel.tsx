import type {
  ResearchMode,
  ResearchRun,
} from '../types'


function formatDate(
  value: string,
): string {
  return new Intl.DateTimeFormat(
    'de-DE',
    {
      dateStyle: 'medium',
      timeStyle: 'short',
    },
  ).format(new Date(value))
}


export default function ResearchPanel({
  runs,
  query,
  runningMode,
  onQueryChange,
  onRun,
}: {
  runs: ResearchRun[]
  query: string
  runningMode: ResearchMode | null
  onQueryChange: (value: string) => void
  onRun: (mode: ResearchMode) => void
}) {
  return (
    <details className="research-section research-collapsible">
      <summary className="research-main-summary">
        <div>
          <span className="research-summary-icon">
            🔎
          </span>
          <div>
            <span className="eyebrow">
              WEB-RECHERCHE
            </span>
            <strong>Recherche</strong>
          </div>
        </div>

        <span className="research-summary-meta">
          {runningMode
            ? 'läuft ...'
            : runs.length > 0
              ? `${runs.length} gespeichert`
              : 'bei Bedarf öffnen'}
        </span>
      </summary>

      <div className="research-body">
        <p className="muted research-intro">
          Kurze Recherche sucht gezielt nach aktuellen Quellen.
          Deep Research sucht breiter. Beides startet nur auf
          deinen Klick.
        </p>

        <label className="research-query-field">
          <span>Optionaler Recherchefokus</span>
          <input
            value={query}
            onChange={(event) =>
              onQueryChange(event.target.value)
            }
            placeholder="z. B. Produkte, Open Source, Preise"
          />
        </label>

        <div className="research-actions">
          <button
            type="button"
            className="secondary"
            disabled={runningMode !== null}
            onClick={() => onRun('quick')}
          >
            {runningMode === 'quick'
              ? 'Recherchiere ...'
              : '🔎 Kurz recherchieren'}
          </button>

          <button
            type="button"
            className="primary"
            disabled={runningMode !== null}
            onClick={() => onRun('deep')}
          >
            {runningMode === 'deep'
              ? 'Deep Research läuft ...'
              : '🔬 Deep Research'}
          </button>
        </div>

        {runs.length > 0 && (
          <div className="research-history">
            <div className="section-title-row compact">
              <div>
                <span className="eyebrow">
                  VERLAUF
                </span>
                <h3>Gespeicherte Ergebnisse</h3>
              </div>
            </div>

            {runs.map((run) => (
              <details
                key={run.id}
                className="research-card"
              >
                <summary className="research-card-head">
                  <div>
                    <strong>
                      {run.mode === 'deep'
                        ? 'Deep Research'
                        : 'Kurze Recherche'}
                    </strong>
                    <span>{formatDate(run.created_at)}</span>
                  </div>

                  <small>
                    {run.sources.length} Quellen
                  </small>
                </summary>

                <div className="research-card-body">
                  <div className="research-query">
                    {run.query}
                  </div>

                  <p className="research-summary">
                    {run.summary}
                  </p>

                  <details className="research-sources">
                    <summary>
                      Quellen anzeigen
                    </summary>

                    <div className="research-source-list">
                      {run.sources.map((source, index) => (
                        <a
                          key={source.id}
                          href={source.url}
                          target="_blank"
                          rel="noreferrer"
                          className="research-source"
                        >
                          <strong>
                            [{index + 1}] {source.title}
                          </strong>
                          {source.snippet && (
                            <span>{source.snippet}</span>
                          )}
                          <small>{source.url}</small>
                        </a>
                      ))}
                    </div>
                  </details>
                </div>
              </details>
            ))}
          </div>
        )}
      </div>
    </details>
  )
}
