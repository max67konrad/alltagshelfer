import {
  useState,
} from 'react'

import type {
  FormEvent,
} from 'react'

import {
  Link,
} from 'react-router'

import {
  askMemory,
  searchMemory,
} from '../memoryApi'

import type {
  MemoryAskResponse,
  MemoryKind,
  MemorySearchResult,
} from '../types'


const KIND_LABELS: Record<MemoryKind, string> = {
  idea: '💡 Idee',
  project: '🔨 Projekt',
  task: '✅ Aufgabe',
  note: '📝 Notiz',
  decision: '🧭 Entscheidung',
  business: '💼 Businesschance',
  event: '📅 Termin',
  reminder: '⏰ Erinnerung',
  plan: '🗓️ Tagesplan',
  document: '📄 Dokument',
  news: '📰 News',
}

export default function MemoryPage() {
  const [query, setQuery] = useState('')
  const [results, setResults] = useState<MemorySearchResult[]>([])
  const [answer, setAnswer] = useState<MemoryAskResponse | null>(null)
  const [loadingSearch, setLoadingSearch] = useState(false)
  const [loadingAsk, setLoadingAsk] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function handleSearch(event?: FormEvent) {
    event?.preventDefault()
    if (query.trim().length < 2 || loadingSearch) return
    setLoadingSearch(true)
    setError(null)
    setAnswer(null)
    try {
      setResults(await searchMemory(query.trim()))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Suche fehlgeschlagen.')
    } finally {
      setLoadingSearch(false)
    }
  }

  async function handleAsk() {
    if (query.trim().length < 2 || loadingAsk) return
    setLoadingAsk(true)
    setError(null)
    try {
      const response = await askMemory(query.trim())
      setAnswer(response)
      setResults(response.sources)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Memory-Assistent konnte nicht antworten.')
    } finally {
      setLoadingAsk(false)
    }
  }

  return (
    <div className="daily-page memory-page">
      <div className="page-heading">
        <div>
          <span className="eyebrow">MEMORY BETA</span>
          <h1>Gedächtnis</h1>
          <p>Ideen, Projekte, Aufgaben, Notizen, Entscheidungen, Businesschancen, Kalender, Erinnerungen, Tagespläne und Dokumente und aktuelle Meldungen gemeinsam durchsuchen.</p>
        </div>
      </div>

      {error && <div className="banner error">{error}</div>}

      <form className="memory-search-box" onSubmit={handleSearch}>
        <textarea
          rows={3}
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="z. B. Was hatten wir zum Download Organizer entschieden?"
        />
        <div className="memory-actions">
          <button className="secondary" disabled={loadingSearch || query.trim().length < 2}>
            {loadingSearch ? 'Suche ...' : '🔍 Durchsuchen'}
          </button>
          <button
            type="button"
            className="primary"
            disabled={loadingAsk || query.trim().length < 2}
            onClick={() => void handleAsk()}
          >
            {loadingAsk ? 'KI denkt ...' : '🧠 Memory fragen'}
          </button>
        </div>
      </form>

      {answer && (
        <section className="memory-answer-card">
          <span className="eyebrow">ASSISTENT</span>
          <h2>Antwort aus deinem gespeicherten Kontext</h2>
          <p>{answer.answer}</p>
        </section>
      )}

      <section className="memory-results-section">
        <div className="section-title-row">
          <div><span className="eyebrow">QUELLEN</span><h2>Gefundener Kontext</h2></div>
          <span className="work-count">{results.length}</span>
        </div>
        <div className="memory-results">
          {results.map((result) => (
            <Link key={`${result.kind}-${result.id}`} to={result.path} className="memory-result-card">
              <div className="memory-result-top">
                <span>{KIND_LABELS[result.kind]}</span>
                <strong>{result.score}%</strong>
              </div>
              <h3>{result.title}</h3>
              <p>{result.snippet}</p>
            </Link>
          ))}
          {results.length === 0 && (
            <div className="work-empty">
              Frage nach Ideen, Projekten, Aufgaben, Terminen, Erinnerungen, Entscheidungen oder anderen gespeicherten Informationen.
            </div>
          )}
        </div>
      </section>
    </div>
  )
}
