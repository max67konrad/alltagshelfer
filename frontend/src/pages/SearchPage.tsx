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
  aiSearchIdeas,
  searchIdeas,
} from '../assistantApi'

import type {
  Idea,
  IdeaSearchMatch,
} from '../types'


type SearchMode =
  | 'normal'
  | 'ai'


export default function SearchPage() {
  const [query, setQuery] =
    useState('')

  const [mode, setMode] =
    useState<SearchMode>('normal')

  const [normalResults, setNormalResults] =
    useState<Idea[]>([])

  const [aiResults, setAiResults] =
    useState<IdeaSearchMatch[]>([])

  const [loading, setLoading] =
    useState(false)

  const [includeArchived, setIncludeArchived] =
    useState(false)

  const [searched, setSearched] =
    useState(false)

  const [error, setError] =
    useState<string | null>(null)


  async function handleSearch(
    event: FormEvent,
  ) {
    event.preventDefault()

    const text = query.trim()

    if (text.length < 2 || loading) {
      return
    }

    setLoading(true)
    setError(null)
    setSearched(true)

    try {
      if (mode === 'normal') {
        const results =
          await searchIdeas(
            text,
            includeArchived,
          )

        setNormalResults(results)
        setAiResults([])
      } else {
        const results =
          await aiSearchIdeas(
            text,
            includeArchived,
          )

        setAiResults(results)
        setNormalResults([])
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Suche fehlgeschlagen.',
      )
    } finally {
      setLoading(false)
    }
  }


  const resultCount =
    mode === 'normal'
      ? normalResults.length
      : aiResults.length


  return (
    <div className="search-page">
      <div className="page-heading">
        <div>
          <span className="eyebrow">
            GEDAECHTNIS
          </span>

          <h1>Suche</h1>

          <p>
            Finde alte Ideen per Stichwort oder
            beschreibe bei der KI-Suche einfach,
            woran du dich erinnerst.
          </p>
        </div>
      </div>

      <div className="search-mode-tabs">
        <button
          type="button"
          className={
            mode === 'normal'
              ? 'search-mode active'
              : 'search-mode'
          }
          onClick={() => {
            setMode('normal')
            setSearched(false)
            setError(null)
          }}
        >
          Stichwortsuche
        </button>

        <button
          type="button"
          className={
            mode === 'ai'
              ? 'search-mode active'
              : 'search-mode'
          }
          onClick={() => {
            setMode('ai')
            setSearched(false)
            setError(null)
          }}
        >
          KI-Suche
        </button>
      </div>

      <form
        className="search-form"
        onSubmit={handleSearch}
      >
        <input
          value={query}
          onChange={(event) =>
            setQuery(event.target.value)
          }
          placeholder={
            mode === 'normal'
              ? 'z. B. telegram, download, automation'
              : 'z. B. die Idee, bei der Dateien automatisch sortiert werden'
          }
        />

        <button
          className="primary"
          disabled={
            loading
            || query.trim().length < 2
          }
        >
          {loading
            ? mode === 'ai'
              ? 'KI sucht ...'
              : 'Suche ...'
            : 'Suchen'}
        </button>
      </form>

      <div className="search-options">
        <label className="search-archive-toggle">
          <input
            type="checkbox"
            checked={includeArchived}
            onChange={(event) => {
              setIncludeArchived(event.target.checked)
              setSearched(false)
            }}
          />
          Archivierte Ideen einbeziehen
        </label>

        {mode === 'ai' && (
          <p className="search-hint">
            Die KI-Suche nutzt Bedeutung statt nur
            exakte Woerter. Sie wird nur gestartet,
            wenn du auf Suchen klickst.
          </p>
        )}
      </div>

      {error && (
        <div className="banner error search-banner">
          {error}
        </div>
      )}

      {searched && !loading && !error && (
        <div className="search-result-heading">
          <strong>
            {resultCount} Treffer
          </strong>
        </div>
      )}

      <div className="search-results">
        {mode === 'normal'
          ? normalResults.map((idea) => (
              <IdeaResult
                key={idea.id}
                idea={idea}
              />
            ))
          : aiResults.map((match) => (
              <IdeaResult
                key={match.idea.id}
                idea={match.idea}
                score={match.score}
                reason={match.reason}
              />
            ))}
      </div>

      {searched
        && !loading
        && !error
        && resultCount === 0
        && (
          <div className="search-empty">
            Keine passende Idee gefunden.
          </div>
        )}
    </div>
  )
}


function IdeaResult({
  idea,
  score,
  reason,
}: {
  idea: Idea
  score?: number
  reason?: string
}) {
  return (
    <Link
      to={
        idea.status === 'archived'
          ? `/ideas/archive/${idea.id}`
          : `/ideas/${idea.id}`
      }
      className="search-result-card"
    >
      <div className="search-result-main">
        <div className="search-result-title">
          <strong>{idea.title}</strong>

          {idea.is_favorite && (
            <span title="Favorit">
              &#9733;
            </span>
          )}
        </div>

        <p>{idea.original_text}</p>

        {reason && (
          <div className="search-reason">
            {reason}
          </div>
        )}
      </div>

      <div className="search-result-meta">
        {score !== undefined && (
          <strong>{score}%</strong>
        )}

        <span>#{idea.id}</span>
        <span>{idea.status}</span>
      </div>
    </Link>
  )
}
