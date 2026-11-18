import { useEffect, useMemo, useState } from 'react'

import {
  createDailyBrief,
  getLatestDailyBrief,
  getLatestNews,
  getNewsPreferences,
  refreshNews,
  updateNewsPreferences,
} from '../newsApi'

import type {
  DailyBriefV06,
  NewsBriefLength,
  NewsItem,
  NewsPreference,
  NewsRun,
  NewsTopic,
} from '../types'

const TOPICS: { value: NewsTopic; label: string; icon: string }[] = [
  { value: 'germany', label: 'Deutschland', icon: '🇩🇪' },
  { value: 'world', label: 'Welt', icon: '🌍' },
  { value: 'tech', label: 'Technik & IT', icon: '💻' },
  { value: 'ai', label: 'KI', icon: '🤖' },
  { value: 'business', label: 'Wirtschaft & Business', icon: '💼' },
]

type NewsFilter = NewsTopic | 'all' | 'personal'

function formatDate(value: string): string {
  return new Intl.DateTimeFormat('de-DE', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(new Date(value))
}

function topicLabel(value: NewsTopic): string {
  const item = TOPICS.find((topic) => topic.value === value)
  return item ? `${item.icon} ${item.label}` : value
}

function toggleTopic(current: NewsTopic[], value: NewsTopic): NewsTopic[] {
  return current.includes(value)
    ? current.filter((item) => item !== value)
    : [...current, value]
}

function sourceDate(item: NewsItem): string {
  return item.source_published_at
    ? item.source_published_at
    : `abgerufen ${formatDate(item.fetched_at)}`
}

export default function NewsPage() {
  const [preferences, setPreferences] = useState<NewsPreference | null>(null)
  const [news, setNews] = useState<NewsRun | null>(null)
  const [brief, setBrief] = useState<DailyBriefV06 | null>(null)
  const [filter, setFilter] = useState<NewsFilter>('all')

  const [topics, setTopics] = useState<NewsTopic[]>([])
  const [customInterests, setCustomInterests] = useState('')
  const [briefTime, setBriefTime] = useState('07:30')
  const [briefLength, setBriefLength] = useState<NewsBriefLength>('normal')
  const [telegramEnabled, setTelegramEnabled] = useState(false)

  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [buildingBrief, setBuildingBrief] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  function applyPreferences(value: NewsPreference) {
    setPreferences(value)
    setTopics(value.topics)
    setCustomInterests(value.custom_interests ?? '')
    setBriefTime(value.brief_time)
    setBriefLength(value.brief_length)
    setTelegramEnabled(value.telegram_enabled)
  }

  useEffect(() => {
    async function load() {
      try {
        const [prefs, latestNews, latestBrief] = await Promise.all([
          getNewsPreferences(),
          getLatestNews(),
          getLatestDailyBrief(),
        ])
        applyPreferences(prefs)
        setNews(latestNews)
        setBrief(latestBrief)
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Aktuelles konnte nicht geladen werden.')
      } finally {
        setLoading(false)
      }
    }
    void load()
  }, [])

  const topicCounts = useMemo(() => {
    const counts: Record<NewsTopic, number> = {
      germany: 0,
      world: 0,
      tech: 0,
      ai: 0,
      business: 0,
    }
    for (const item of news?.items ?? []) counts[item.category] += 1
    return counts
  }, [news])

  const visibleItems = useMemo(() => {
    const filtered = (news?.items ?? []).filter((item) => {
      if (filter === 'all') return true
      if (filter === 'personal') return item.personal_relevance_score >= 7
      return item.category === filter
    })
    return [...filtered].sort((a, b) => {
      if (filter === 'personal') {
        return b.personal_relevance_score - a.personal_relevance_score
          || b.importance_score - a.importance_score
      }
      return b.importance_score - a.importance_score
        || b.personal_relevance_score - a.personal_relevance_score
    })
  }, [filter, news])

  async function handleRefresh() {
    if (refreshing || topics.length === 0) return
    setRefreshing(true)
    setError(null)
    setNotice(null)
    try {
      const updated = await refreshNews(topics)
      setNews(updated)
      setNotice(`${updated.items.length} Meldungen wurden neu recherchiert. Ziel sind bis zu 5 Meldungen pro aktivem Thema.`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'News-Aktualisierung ist fehlgeschlagen.')
    } finally {
      setRefreshing(false)
    }
  }

  async function handleSave() {
    if (saving || topics.length === 0) return
    setSaving(true)
    setError(null)
    setNotice(null)
    try {
      const updated = await updateNewsPreferences({
        topics,
        custom_interests: customInterests.trim() || null,
        brief_time: briefTime,
        brief_length: briefLength,
        telegram_enabled: telegramEnabled,
        timezone: preferences?.timezone ?? 'Europe/Berlin',
      })
      applyPreferences(updated)
      setNotice('Aktuelles-Einstellungen gespeichert.')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Einstellungen konnten nicht gespeichert werden.')
    } finally {
      setSaving(false)
    }
  }

  async function handleBrief(refreshFirst: boolean) {
    if (buildingBrief) return
    setBuildingBrief(true)
    setError(null)
    setNotice(null)
    try {
      const created = await createDailyBrief(refreshFirst)
      setBrief(created)
      if (refreshFirst) setNews(await getLatestNews())
      setNotice('Daily Brief erstellt.')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Daily Brief konnte nicht erstellt werden.')
    } finally {
      setBuildingBrief(false)
    }
  }

  return (
    <div className="news-page">
      <div className="page-heading news-page-heading">
        <div>
          <span className="eyebrow">EVERYDAY ASSISTANT</span>
          <h1>📰 Aktuelles</h1>
          <p>Deutschland, Welt, Technik, KI und Business – von aktuellen Webquellen recherchiert und für dich eingeordnet.</p>
        </div>
        <button className="primary" disabled={refreshing || topics.length === 0} onClick={() => void handleRefresh()}>
          {refreshing ? 'Suche & KI laufen ...' : '↻ Aktuelles aktualisieren'}
        </button>
      </div>

      {(error || notice) && <div className={error ? 'banner error' : 'banner notice'}>{error ?? notice}</div>}

      <section className="news-brief-card">
        <div className="news-section-head">
          <div><span className="eyebrow">DEIN TAG</span><h2>☀️ Daily Brief</h2></div>
          <div className="news-inline-actions">
            <button className="secondary" disabled={buildingBrief} onClick={() => void handleBrief(false)}>
              {buildingBrief ? 'Erstelle ...' : 'Brief erstellen'}
            </button>
            <button className="secondary" disabled={buildingBrief} onClick={() => void handleBrief(true)}>
              ↻ Frisch erstellen
            </button>
          </div>
        </div>
        {brief ? (
          <>
            <div className="brief-metrics">
              <span>✅ {brief.task_count} heute</span>
              <span className={brief.overdue_count > 0 ? 'urgent' : ''}>⚠ {brief.overdue_count} überfällig</span>
              <span>⏰ {brief.reminder_count} Reminder</span>
              <span>🔨 {brief.active_project_count} Projekte</span>
              <span>💡 {brief.inbox_count} Inbox</span>
            </div>
            <div className="daily-brief-content">{brief.content}</div>
            <small className="muted">Erstellt {formatDate(brief.created_at)}</small>
          </>
        ) : (
          <div className="news-empty-compact">Noch kein Daily Brief. Er verbindet News mit Aufgaben, Erinnerungen, Projekten, Ideen und Businesschancen.</div>
        )}
      </section>

      <details className="news-settings-card">
        <summary><div><strong>⚙ Aktuelles personalisieren</strong><span>{topics.length} Themen · Brief {briefTime} · Telegram {telegramEnabled ? 'an' : 'aus'}</span></div></summary>
        <div className="news-settings-body">
          <div className="news-settings-section">
            <span className="organization-label">Themen</span>
            <div className="news-topic-toggles">
              {TOPICS.map((topic) => (
                <label key={topic.value} className="news-topic-toggle">
                  <input type="checkbox" checked={topics.includes(topic.value)} onChange={() => setTopics((current) => toggleTopic(current, topic.value))} />
                  <span>{topic.icon} {topic.label}</span>
                </label>
              ))}
            </div>
          </div>

          <label className="organization-field news-interest-field">
            <span>Besonders interessant für dich</span>
            <textarea rows={3} value={customInterests} onChange={(event) => setCustomInterests(event.target.value)} placeholder="z. B. Proxmox, Docker, Cybersecurity, KI-Tools, Softwareentwicklung ..." />
          </label>

          <div className="news-settings-grid">
            <label className="organization-field"><span>Brief-Zeit</span><input type="time" value={briefTime} onChange={(event) => setBriefTime(event.target.value)} /></label>
            <label className="organization-field">
              <span>Umfang</span>
              <select value={briefLength} onChange={(event) => setBriefLength(event.target.value as NewsBriefLength)}>
                <option value="compact">Kompakt</option>
                <option value="normal">Normal</option>
                <option value="detailed">Ausführlich</option>
              </select>
            </label>
            <label className="news-telegram-toggle">
              <input type="checkbox" checked={telegramEnabled} onChange={(event) => setTelegramEnabled(event.target.checked)} />
              <span><strong>Telegram Daily Brief</strong><small>Automatisch ungefähr zur eingestellten Uhrzeit senden.</small></span>
            </label>
          </div>
          <div className="news-settings-actions"><button className="primary" disabled={saving || topics.length === 0} onClick={() => void handleSave()}>{saving ? 'Speichere ...' : 'Einstellungen speichern'}</button></div>
        </div>
      </details>

      <section className="news-feed-section">
        <div className="news-section-head">
          <div>
            <span className="eyebrow">NACHRICHTEN</span>
            <h2>Aktueller Überblick</h2>
            {news && <p className="muted">Stand {formatDate(news.created_at)} · {news.items.length} Meldungen · bis zu 5 pro aktivem Thema</p>}
          </div>
        </div>

        {news?.overview && <div className="news-overview">{news.overview}</div>}

        <div className="news-filter-tabs">
          <button className={filter === 'all' ? 'active' : ''} onClick={() => setFilter('all')}>Alle</button>
          <button className={filter === 'personal' ? 'active' : ''} onClick={() => setFilter('personal')}>⭐ Für mich relevant</button>
          {TOPICS.map((topic) => (
            <button key={topic.value} className={filter === topic.value ? 'active' : ''} onClick={() => setFilter(topic.value)}>
              {topic.icon} {topic.label}
              {news && <span className="news-tab-count">{topicCounts[topic.value]}</span>}
            </button>
          ))}
        </div>

        {loading && <div className="news-empty-compact">Aktuelles wird geladen ...</div>}
        {!loading && !news && <div className="news-empty-state"><span>📰</span><h3>Noch kein News-Lauf.</h3><p>Starte oben die Aktualisierung. SearXNG sucht aktuelle Quellen und die KI kuratiert daraus nur die wichtigsten Meldungen.</p></div>}
        {!loading && news && visibleItems.length === 0 && <div className="news-empty-compact">Für diesen Filter gibt es im aktuellen Lauf keine passende Meldung.</div>}

        <div className="news-feed-list">
          {visibleItems.map((item) => (
            <article key={item.id} className="news-item-card">
              <div className="news-item-topline">
                <span className="news-topic-badge">{topicLabel(item.category)}</span>
                <div className="news-score-row"><span>Wichtig {item.importance_score}/10</span><span className={item.personal_relevance_score >= 7 ? 'personal-high' : ''}>Für dich {item.personal_relevance_score}/10</span></div>
              </div>
              <h3>{item.headline}</h3>
              {item.bullet_points.length > 0 ? (
                <ul className="news-bullet-list">
                  {item.bullet_points.slice(0, 5).map((point, index) => (
                    <li key={`${item.id}-${index}`}>{point}</li>
                  ))}
                </ul>
              ) : (
                <p className="news-summary">{item.summary}</p>
              )}

              <details className="news-article-details">
                <summary>Beitrag aufklappen</summary>
                <div className="news-article-body">
                  <div>
                    <span className="eyebrow">AUSFÜHRLICHE ZUSAMMENFASSUNG</span>
                    <p>{item.detail_summary ?? item.summary}</p>
                  </div>
                  {item.why_relevant && (
                    <div className="news-relevance-box">
                      <strong>Warum relevant?</strong>
                      <span>{item.why_relevant}</span>
                    </div>
                  )}
                  {item.tags.length > 0 && (
                    <div className="tag-list news-tags">
                      {item.tags.map((tag) => <span className="tag-chip" key={tag}>#{tag}</span>)}
                    </div>
                  )}
                  {item.source_snippet && (
                    <details className="news-source-details">
                      <summary>Original-Snippet der Quelle</summary>
                      <p>{item.source_snippet}</p>
                    </details>
                  )}
                </div>
              </details>
              <div className="news-source-row">
                <div><span>Quelle: {item.source_title}</span><small>{sourceDate(item)}</small></div>
                <a href={item.source_url} target="_blank" rel="noreferrer" className="secondary news-source-link">Quelle öffnen ↗</a>
              </div>
            </article>
          ))}
        </div>
      </section>
    </div>
  )
}
