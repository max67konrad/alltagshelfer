import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  getEditorialNews, getNewsSettings, getSavedNews, saveNewsSettings,
  updateNewsState,
} from '../liveNewsApi'
import type {
  EditorialArticle, NewsPageResult, NewsSettings, NewsSort,
  NewsTopic, NewsTopicFilter,
} from '../liveNewsApi'
import Icon from '../ui/Icon'
import { errorMessage } from './dailyUtils'

const FILTERS: { id: NewsTopicFilter | 'saved'; label: string }[] = [
  { id: 'for_you', label: 'Für dich' },
  { id: 'all', label: 'Alle Meldungen' },
  { id: 'it', label: 'IT & Technik' },
  { id: 'sicherheit', label: 'Sicherheit' },
  { id: 'ki', label: 'KI' },
  { id: 'deutschland', label: 'Deutschland' },
  { id: 'welt', label: 'Welt' },
  { id: 'wirtschaft', label: 'Wirtschaft' },
  { id: 'saved', label: 'Gemerkte' },
]

const labels: Record<string, string> = {
  it: 'IT', sicherheit: 'Sicherheit', ki: 'KI',
  deutschland: 'Deutschland', welt: 'Welt', wirtschaft: 'Wirtschaft',
}

function dateLabel(value: string | null): string {
  if (!value) return 'Datum unbekannt'
  const date = new Date(value)
  if (Number.isNaN(date.valueOf())) return 'Datum unbekannt'
  const hours = Math.floor((Date.now() - date.valueOf()) / 3_600_000)
  if (hours >= 0 && hours < 1) return 'Vor weniger als 1 Stunde'
  if (hours >= 1 && hours < 24) return 'Vor ' + hours + (hours === 1 ? ' Stunde' : ' Stunden')
  return date.toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit', year: 'numeric' })
}

export default function DailyNewsPage() {
  const [settings, setSettings] = useState<NewsSettings | null>(null)
  const [data, setData] = useState<NewsPageResult | null>(null)
  const [saved, setSaved] = useState<EditorialArticle[]>([])
  const [tab, setTab] = useState<NewsTopicFilter | 'saved'>('for_you')
  const [sort, setSort] = useState<NewsSort>('relevant')
  const [source, setSource] = useState('all')
  const [unreadOnly, setUnreadOnly] = useState(false)
  const [search, setSearch] = useState('')
  const [loading, setLoading] = useState(true)
  const [editingSettings, setEditingSettings] = useState(false)
  const [workingId, setWorkingId] = useState<string | null>(null)
  const [error, setError] = useState('')

  const load = useCallback(async (refresh = false) => {
    setLoading(true)
    setError('')
    try {
      if (tab === 'saved') {
        const result = await getSavedNews()
        setSaved(result.items)
      } else {
        const result = await getEditorialNews({
          topic: tab, sort, source, unreadOnly, refresh,
        })
        setData(result)
      }
    } catch (err) {
      setError(errorMessage(err, 'Nachrichten konnten nicht geladen werden.'))
    } finally { setLoading(false) }
  }, [tab, sort, source, unreadOnly])

  useEffect(() => {
    let mounted = true
    void getNewsSettings().then(value => {
      if (mounted) setSettings(value)
    }).catch(err => { if (mounted) setError(errorMessage(err)) })
    return () => { mounted = false }
  }, [])

  useEffect(() => {
    void load()
  }, [load])

  async function changePreference(key: 'topics' | 'sources', id: string, checked: boolean) {
    if (!settings || editingSettings) return
    const current = settings[key]
    const next = checked
      ? [...current.filter(value => value !== id), id]
      : current.filter(value => value !== id)
    setEditingSettings(true)
    setError('')
    try {
      const updated = await saveNewsSettings({ [key]: next })
      setSettings(updated)
      if (tab !== 'saved') await load()
    } catch (err) {
      setError(errorMessage(err, 'Einstellung konnte nicht gespeichert werden.'))
    } finally { setEditingSettings(false) }
  }

  async function mark(item: EditorialArticle, key: 'saved' | 'read', value: boolean) {
    if (workingId) return
    setWorkingId(item.id)
    try {
      const result = await updateNewsState(item.id, { [key]: value })
      setData(current => current ? {
        ...current,
        items: current.items.map(story => story.id === item.id
          ? { ...story, saved: result.saved, read: result.read } : story),
      } : current)
      setSaved(current => current
        .map(story => story.id === item.id
          ? { ...story, saved: result.saved, read: result.read } : story)
        .filter(story => story.saved))
    } catch (err) { setError(errorMessage(err, 'Markierung konnte nicht gespeichert werden.')) }
    finally { setWorkingId(null) }
  }

  const items = tab === 'saved' ? saved : data?.items || []
  const visible = useMemo(() => {
    const term = search.trim().toLocaleLowerCase('de-DE')
    if (!term) return items
    return items.filter(item => (item.title + ' ' + item.summary + ' ' + item.source)
      .toLocaleLowerCase('de-DE').includes(term))
  }, [items, search])

  const problems = data?.sources.filter(entry => entry.status === 'unavailable') || []
  const activeSources = settings?.source_options.filter(entry => settings.sources.includes(entry.id)) || []

  return <div className="ah-page ah19-news">
    <div className="ah-page-heading ah19-heading">
      <div>
        <span className="ah-kicker">LIVE AUS REDAKTIONELLEN QUELLEN</span>
        <h1>Deine <em>Nachrichten.</em></h1>
        <p>Wichtige Meldungen aus echten Redaktionen, statt KI-erfundener Schlagzeilen.</p>
      </div>
      <button type="button" className="ah-secondary-action ah19-refresh"
        disabled={loading} onClick={() => void load(true)}>
        <Icon name="activity" size={17}/>
        {loading ? 'Lädt …' : 'Aktualisieren'}
      </button>
    </div>

    <div className="ah19-info-bar">
      <div className="ah19-signal"><span/> Echte RSS- & Atom-Feeds</div>
      <div className="ah19-publisher-list">
        <span>tagesschau</span><span>Deutschlandfunk</span><span>heise</span>
      </div>
      <small>Nur Überschrift, Kurztext und Link zur Originalquelle</small>
    </div>

    {error && <div className="ah-notice ah-error" role="alert">
      {error} <button type="button" onClick={() => void load()}>Erneut versuchen</button>
    </div>}
    {data?.stale && tab !== 'saved' && <div className="ah-notice ah19-warning" role="status">
      Die Nachrichtenquellen sind gerade nicht vollständig erreichbar. Du siehst eventuell ältere, zwischengespeicherte Meldungen.
    </div>}
    {problems.length > 0 && tab !== 'saved' && <p className="ah19-source-warning" role="status">
      <Icon name="activity" size={15}/> {problems.length} von {data?.sources.length} Feeds momentan nicht erreichbar.
      Erreichbare Quellen werden weiterhin angezeigt.
    </p>}

    <section className="ah19-controls" aria-label="Nachrichten filtern">
      <div className="ah19-chips" role="group" aria-label="Themen">
        {FILTERS.map(filter => <button type="button" key={filter.id}
          className={tab === filter.id ? 'is-active' : ''}
          aria-pressed={tab === filter.id}
          onClick={() => { setTab(filter.id); setSearch('') }}>
          {filter.label}
        </button>)}
      </div>
      <div className="ah19-fine-filters">
        <label className="ah19-search"><Icon name="search" size={17}/>
          <input type="search" placeholder="Meldungen durchsuchen" value={search}
            aria-label="Angezeigte Meldungen durchsuchen"
            onChange={event => setSearch(event.target.value)}/>
        </label>
        {tab !== 'saved' && <>
          <label className="ah19-select-label">
            <span>Quelle</span>
            <select aria-label="Nachrichtenquelle" value={source}
              onChange={event => setSource(event.target.value)}>
              <option value="all">Alle Quellen</option>
              {activeSources.map(entry => <option key={entry.id} value={entry.id}>
                {entry.publisher} · {entry.name}
              </option>)}
            </select>
          </label>
          <label className="ah19-select-label">
            <span>Reihenfolge</span>
            <select aria-label="Sortierung" value={sort}
              onChange={event => setSort(event.target.value as NewsSort)}>
              <option value="relevant">Relevanz</option>
              <option value="latest">Neueste zuerst</option>
            </select>
          </label>
          <label className="ah19-unread">
            <input type="checkbox" checked={unreadOnly}
              onChange={event => setUnreadOnly(event.target.checked)}/>
            Nur ungelesene
          </label>
        </>}
      </div>
    </section>

    <details className="ah19-personalize">
      <summary><Icon name="settings" size={17}/> Meine Themen & Quellen anpassen
        <span>Alles bleibt in deinem Alltagshelfer-Konto gespeichert.</span></summary>
      {!settings ? <p className="ah-muted">Einstellungen werden geladen …</p> : <div className="ah19-personal-grid">
        <div>
          <h3>Meine Interessengebiete</h3>
          <p>Diese Themen bestimmen den persönlichen Nachrichtenstrom.</p>
          {settings.topic_options.map(opt =>
            <label key={opt.id} className="ah19-setting">
              <input type="checkbox" checked={settings.topics.includes(opt.id)}
                disabled={editingSettings}
                onChange={event => void changePreference('topics', opt.id, event.target.checked)}/>
              <span>{opt.label}</span>
            </label>)}
        </div>
        <div>
          <h3>Aktive Nachrichtenfeeds</h3>
          <p>Nur ausgewählte Quellen erscheinen in deinem Feed.</p>
          {settings.source_options.map(opt =>
            <label key={opt.id} className="ah19-setting">
              <input type="checkbox" checked={settings.sources.includes(opt.id)}
                disabled={editingSettings}
                onChange={event => void changePreference('sources', opt.id, event.target.checked)}/>
              <span>{opt.publisher} <small>· {opt.name}</small></span>
            </label>)}
        </div>
      </div>}
    </details>

    <div className="ah19-result-heading">
      <div><span className="ah-card-kicker">{tab === 'saved' ? 'DEINE MERKLISTE' :
        tab === 'for_you' ? 'PERSÖNLICHE AUSWAHL' : 'REDAKTIONELLE MELDUNGEN'}</span>
        <h2>{tab === 'saved' ? 'Für später gespeichert' : 'Jetzt lesenswert'}</h2></div>
      <small>{loading ? 'Quellen werden geprüft …' :
        visible.length + (visible.length === 1 ? ' Meldung' : ' Meldungen')}
        {data?.updated_at && tab !== 'saved' ? ' · Stand ' +
          new Date(data.updated_at).toLocaleTimeString('de-DE', {
            hour: '2-digit', minute: '2-digit',
          }) : ''}</small>
    </div>

    {loading && !items.length && <div className="ah19-empty" role="status">
      <Icon name="news" size={25}/> Echte Meldungen werden geladen …
    </div>}
    {!loading && visible.length === 0 && <div className="ah19-empty">
      <Icon name={tab === 'saved' ? 'star' : 'news'} size={26}/>
      <b>{tab === 'saved' ? 'Noch nichts vorgemerkt' : data?.stale
        ? 'Die Quellen antworten gerade nicht' : 'Für diese Auswahl keine Meldungen'}</b>
      <p>{tab === 'saved' ? 'Tippe auf „Merken“, um Artikel für später zu speichern.' :
        'Passe Themen oder Quellen an, oder probiere „Alle Meldungen“.'}</p>
    </div>}

    <div className="ah19-story-list">
      {visible.map((item, i) => <article key={item.id}
        className={'ah19-story' + (item.read ? ' is-read' : '') +
          (i === 0 && tab !== 'saved' ? ' is-featured' : '')}>
        <div className="ah19-story-main">
          <div className="ah19-story-meta">
            <span className="ah19-publisher">{item.source}</span>
            <span>{item.section}</span>
            <span aria-label="Veröffentlichungszeit">{dateLabel(item.published_at)}</span>
          </div>
          <a href={item.url} target="_blank" rel="noopener noreferrer" referrerPolicy="no-referrer"
            className="ah19-story-title" onClick={() => { if (!item.read) void mark(item, 'read', true) }}>
            {item.title}
            <Icon name="globe" size={17}/>
          </a>
          {item.summary && <p className="ah19-summary">{item.summary}</p>}
          <div className="ah19-tags">{item.topics.map(tag =>
            <span key={tag}>{labels[tag] || tag}</span>)}</div>
        </div>
        <div className="ah19-story-actions">
          <button type="button" className={item.saved ? 'is-saved' : ''}
            disabled={workingId === item.id}
            aria-label={item.saved ? 'Artikel nicht mehr merken' : 'Artikel merken'}
            aria-pressed={item.saved}
            onClick={() => void mark(item, 'saved', !item.saved)}>
            <Icon name="star" size={17}/> {item.saved ? 'Gemerkt' : 'Merken'}
          </button>
          <button type="button" disabled={workingId === item.id}
            aria-label={item.read ? 'Als ungelesen markieren' : 'Als gelesen markieren'}
            onClick={() => void mark(item, 'read', !item.read)}>
            <Icon name="tasks" size={17}/> {item.read ? 'Ungelesen' : 'Gelesen'}
          </button>
        </div>
      </article>)}
    </div>
    <p className="ah19-footnote">
      Inhalte stammen direkt aus den ausgewählten Feeds. Quelle, Zeitstempel und Link werden angezeigt.
      Alltagshelfer erfindet keine Nachrichten, wertet keine vollständigen Artikel aus und zeigt keine fremden Bilder.
      Bei einem Quellenfehler können Meldungen fehlen oder veraltet sein.
    </p>
  </div>
}
