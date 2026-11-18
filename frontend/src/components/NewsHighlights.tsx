import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { getNewsHighlights } from '../liveNewsApi'
import type { EditorialArticle } from '../liveNewsApi'
import Icon from '../ui/Icon'
import { recordPerformance } from '../performanceMetrics'

export default function NewsHighlights() {
  const [articles, setArticles] = useState<EditorialArticle[]>([])
  const [loaded, setLoaded] = useState(false)
  const [stale, setStale] = useState(false)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let active = true
    const started = performance.now()
    void getNewsHighlights().then(data => {
      recordPerformance('Nachrichten', started, true)
      if (!active) return
      setArticles(data.items)
      setStale(data.stale)
      setLoaded(true)
    }).catch(() => {
      recordPerformance('Nachrichten', started, false)
      if (active) { setFailed(true); setLoaded(true) }
    })
    return () => { active = false }
  }, [])

  return <section className="ah-card ah19-home" aria-label="Deine Nachrichten">
    <div className="ah-section-heading">
      <div>
        <span className="ah-card-kicker">AUS ECHTEN NACHRICHTENQUELLEN</span>
        <h2>Interessant für dich</h2>
      </div>
      <Link to="/news" aria-label="Alle Nachrichten anzeigen"><Icon name="news" size={20}/></Link>
    </div>
    {!loaded && <p className="ah-muted">Nachrichten werden geprüft …</p>}
    {loaded && articles.length === 0 && <p className="ah-muted">
      {failed || stale
        ? 'Meldungen derzeit nicht erreichbar – versuche es später erneut.'
        : 'Für deine gewählten Themen gibt es gerade keine aktuellen Meldungen.'}
    </p>}
    <div className="ah19-home-list">
      {articles.slice(0, 4).map((item, index) =>
        <div className="ah19-home-item" key={item.id}>
          <span className="ah19-home-index">{index + 1}</span>
          <a href={item.url} target="_blank" rel="noopener noreferrer" referrerPolicy="no-referrer">
            <b>{item.title}</b>
            <small>{item.source} · {item.published_at
              ? new Date(item.published_at).toLocaleString('de-DE', {
                day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit',
              })
              : 'Datum unbekannt'}</small>
          </a>
        </div>)}
    </div>
    {stale && articles.length > 0 && <p className="ah19-home-status">
      Zwischengespeicherte Nachrichten. Die Quellen waren zuletzt nicht erreichbar.
    </p>}
    <div className="ah19-home-footer">
      <span>Keine KI-erfundenen Schlagzeilen</span>
      <Link to="/news">Alle News <Icon name="news" size={14}/></Link>
    </div>
  </section>
}
