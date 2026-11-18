import {
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react'

import type {
  FormEvent,
} from 'react'

import {
  Link,
  useNavigate,
  useParams,
} from 'react-router'

import './App.css'

import ResearchPanel from './components/ResearchPanel'

import {
  analyzeIdea,
  createIdea,
  deleteIdea,
  getIdea,
  getIdeas,
  getMessages,
  sendIdeaMessage,
} from './api'

import {
  findSimilarIdeas,
  getIdeaAIOutputs,
  runIdeaAIMode,
} from './assistantApi'

import {
  getCategories,
  getIdeaTags,
  replaceIdeaTags,
  updateIdeaOrganization,
} from './organizationApi'

import {
  createProjectFromIdea,
} from './projectApi'

import {
  getIdeaResearch,
  runIdeaResearch,
} from './researchApi'

import type {
  Category,
  Idea,
  IdeaAIMode,
  IdeaAIOutput,
  IdeaMessage,
  IdeaSearchMatch,
  IdeaStatus,
  ResearchMode,
  ResearchRun,
  Tag,
} from './types'


interface IdeasAppProps {
  pageTitle?: string
  filterStatus?: string
  filterFavorite?: boolean
  listBasePath?: string
}


const STATUS_OPTIONS: {
  value: IdeaStatus
  label: string
}[] = [
  {
    value: 'inbox',
    label: 'Inbox',
  },
  {
    value: 'developing',
    label: 'In Entwicklung',
  },
  {
    value: 'implementing',
    label: 'In Umsetzung',
  },
  {
    value: 'done',
    label: 'Erledigt',
  },
  {
    value: 'archived',
    label: 'Archiviert',
  },
]


const AI_MODES: {
  mode: IdeaAIMode
  icon: string
  title: string
  description: string
}[] = [
  {
    mode: 'develop',
    icon: '\u2728',
    title: 'Weiterdenken',
    description: 'Neue Richtungen und sinnvolle Erweiterungen.',
  },
  {
    mode: 'critique',
    icon: '\u26a0',
    title: 'Schwachstellen',
    description: 'Annahmen, Risiken und Gegenargumente pruefen.',
  },
  {
    mode: 'mvp',
    icon: '\ud83e\uddf1',
    title: 'MVP',
    description: 'Die kleinstmoegliche sinnvolle Version.',
  },
  {
    mode: 'technical',
    icon: '\u2699',
    title: 'Technik',
    description: 'Architektur, Stack und konkrete Umsetzung.',
  },
  {
    mode: 'effort',
    icon: '\u23f1',
    title: 'Aufwand',
    description: 'Arbeitspakete, Unsicherheiten und Schaetzung.',
  },
  {
    mode: 'business',
    icon: '\ud83d\udcb0',
    title: 'Business',
    description: 'Zielgruppe, Monetarisierung und Validierung.',
  },
  {
    mode: 'plan',
    icon: '\ud83d\udccb',
    title: 'Umsetzungsplan',
    description: 'Konkreter Plan, wenn du die Idee bauen willst.',
  },
]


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


function getStatusLabel(
  status: string,
): string {
  return (
    STATUS_OPTIONS.find(
      (item) => item.value === status,
    )?.label
    ?? status
  )
}


function getModeLabel(
  mode: IdeaAIMode,
): string {
  return (
    AI_MODES.find(
      (item) => item.mode === mode,
    )?.title
    ?? mode
  )
}


function IdeasApp({
  pageTitle = 'Ideen',
  filterStatus,
  filterFavorite = false,
  listBasePath = '/ideas',
}: IdeasAppProps) {
  const navigate = useNavigate()
  const { ideaId } = useParams()

  const [ideas, setIdeas] =
    useState<Idea[]>([])

  const [selectedIdea, setSelectedIdea] =
    useState<Idea | null>(null)

  const [messages, setMessages] =
    useState<IdeaMessage[]>([])

  const [categories, setCategories] =
    useState<Category[]>([])

  const [ideaTags, setIdeaTags] =
    useState<Tag[]>([])

  const [aiOutputs, setAiOutputs] =
    useState<IdeaAIOutput[]>([])

  const [similarIdeas, setSimilarIdeas] =
    useState<IdeaSearchMatch[]>([])

  const [researchRuns, setResearchRuns] =
    useState<ResearchRun[]>([])

  const [newIdea, setNewIdea] =
    useState('')

  const [chatInput, setChatInput] =
    useState('')

  const [tagInput, setTagInput] =
    useState('')

  const [aiInstruction, setAiInstruction] =
    useState('')

  const [researchQuery, setResearchQuery] =
    useState('')

  const [loadingIdeas, setLoadingIdeas] =
    useState(true)

  const [creating, setCreating] =
    useState(false)

  const [analyzing, setAnalyzing] =
    useState(false)

  const [chatting, setChatting] =
    useState(false)

  const [savingOrganization, setSavingOrganization] =
    useState(false)

  const [savingTags, setSavingTags] =
    useState(false)

  const [runningMode, setRunningMode] =
    useState<IdeaAIMode | null>(null)

  const [findingSimilar, setFindingSimilar] =
    useState(false)

  const [similarSearched, setSimilarSearched] =
    useState(false)

  const [runningResearch, setRunningResearch] =
    useState<ResearchMode | null>(null)

  const [convertingProject, setConvertingProject] =
    useState(false)

  const [error, setError] =
    useState<string | null>(null)

  const [notice, setNotice] =
    useState<string | null>(null)

  const messagesRef =
    useRef<HTMLDivElement | null>(null)

  const isArchiveView =
    filterStatus === 'archived'


  const visibleIdeas = useMemo(
    () => ideas.filter((idea) => {
      if (isArchiveView) {
        return idea.status === 'archived'
      }

      if (idea.status === 'archived') {
        return false
      }

      if (
        filterStatus
        && idea.status !== filterStatus
      ) {
        return false
      }

      if (
        filterFavorite
        && !idea.is_favorite
      ) {
        return false
      }

      return true
    }),
    [
      ideas,
      filterFavorite,
      filterStatus,
      isArchiveView,
    ],
  )


  async function refreshIdeas() {
    setIdeas(await getIdeas())
  }


  async function openIdea(
    id: number,
  ) {
    setError(null)
    setNotice(null)
    setSimilarIdeas([])
    setSimilarSearched(false)

    try {
      const [
        idea,
        ideaMessages,
        tags,
        outputs,
        research,
      ] = await Promise.all([
        getIdea(id),
        getMessages(id),
        getIdeaTags(id),
        getIdeaAIOutputs(id),
        getIdeaResearch(id),
      ])

      if (
        idea.status === 'archived'
        && !isArchiveView
      ) {
        navigate(
          `/ideas/archive/${idea.id}`,
          { replace: true },
        )
        return
      }

      if (
        idea.status !== 'archived'
        && isArchiveView
      ) {
        navigate(
          `/ideas/${idea.id}`,
          { replace: true },
        )
        return
      }

      setSelectedIdea(idea)
      setMessages(ideaMessages)
      setIdeaTags(tags)
      setAiOutputs(outputs)
      setResearchRuns(research)
      setResearchQuery('')
      setTagInput(
        tags
          .map((tag) => tag.name)
          .join(', '),
      )
    } catch (err) {
      setSelectedIdea(null)
      setMessages([])
      setIdeaTags([])
      setAiOutputs([])
      setResearchRuns([])
      setResearchQuery('')
      setTagInput('')

      setError(
        err instanceof Error
          ? err.message
          : 'Idee konnte nicht geladen werden.',
      )
    }
  }


  useEffect(() => {
    async function load() {
      try {
        const [
          ideaData,
          categoryData,
        ] = await Promise.all([
          getIdeas(),
          getCategories(),
        ])

        setIdeas(ideaData)
        setCategories(categoryData)
      } catch (err) {
        setError(
          err instanceof Error
            ? err.message
            : 'Ideen konnten nicht geladen werden.',
        )
      } finally {
        setLoadingIdeas(false)
      }
    }

    void load()
  }, [])


  useEffect(() => {
    if (!ideaId) {
      setSelectedIdea(null)
      setMessages([])
      setIdeaTags([])
      setAiOutputs([])
      setResearchRuns([])
      setResearchQuery('')
      setSimilarIdeas([])
      setSimilarSearched(false)
      setTagInput('')
      return
    }

    const id = Number(ideaId)

    if (
      !Number.isInteger(id)
      || id < 1
    ) {
      setSelectedIdea(null)
      setError('Ungueltige Ideen-ID.')
      return
    }

    void openIdea(id)
  }, [ideaId])


  useEffect(() => {
    const container = messagesRef.current

    if (!container) {
      return
    }

    container.scrollTop = container.scrollHeight
  }, [messages, selectedIdea?.id])


  function nextIdeaAfter(
    currentId: number,
  ): Idea | null {
    const index = visibleIdeas.findIndex(
      (idea) => idea.id === currentId,
    )

    if (index < 0) {
      return visibleIdeas[0] ?? null
    }

    return (
      visibleIdeas[index + 1]
      ?? visibleIdeas[index - 1]
      ?? null
    )
  }


  async function updateOrganization(
    update: {
      status?: IdeaStatus
      is_favorite?: boolean
      category_id?: number | null
    },
  ) {
    if (
      !selectedIdea
      || savingOrganization
    ) {
      return
    }

    const currentId = selectedIdea.id
    const fallbackIdea = nextIdeaAfter(currentId)

    setSavingOrganization(true)
    setError(null)
    setNotice(null)

    try {
      const updated =
        await updateIdeaOrganization(
          currentId,
          update,
        )

      setSelectedIdea(updated)
      setIdeas((current) =>
        current.map((idea) =>
          idea.id === updated.id
            ? updated
            : idea,
        ),
      )

      const leavesStatusFilter =
        Boolean(
          filterStatus
          && update.status
          && update.status !== filterStatus,
        )

      const leavesFavoriteFilter =
        Boolean(
          filterFavorite
          && update.is_favorite === false,
        )

      const leavesArchiveScope =
        Boolean(
          update.status
          && (
            (
              isArchiveView
              && update.status !== 'archived'
            )
            || (
              !isArchiveView
              && update.status === 'archived'
            )
          ),
        )

      if (
        leavesStatusFilter
        || leavesFavoriteFilter
        || leavesArchiveScope
      ) {
        if (fallbackIdea) {
          navigate(
            `${listBasePath}/${fallbackIdea.id}`,
          )
        } else {
          navigate(listBasePath)
        }
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Aenderung konnte nicht gespeichert werden.',
      )
    } finally {
      setSavingOrganization(false)
    }
  }


  async function handleSaveTags() {
    if (
      !selectedIdea
      || savingTags
    ) {
      return
    }

    const tags = tagInput
      .split(',')
      .map((tag) => tag.trim())
      .filter(Boolean)

    setSavingTags(true)
    setError(null)
    setNotice(null)

    try {
      const updatedTags =
        await replaceIdeaTags(
          selectedIdea.id,
          tags,
        )

      setIdeaTags(updatedTags)
      setTagInput(
        updatedTags
          .map((tag) => tag.name)
          .join(', '),
      )
      setNotice('Tags gespeichert.')
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Tags konnten nicht gespeichert werden.',
      )
    } finally {
      setSavingTags(false)
    }
  }


  async function handleCreate(
    event: FormEvent,
  ) {
    event.preventDefault()

    const text = newIdea.trim()

    if (!text || creating) {
      return
    }

    setCreating(true)
    setError(null)
    setNotice(null)

    try {
      const created =
        await createIdea(text)

      setNewIdea('')
      setSelectedIdea(created)
      setMessages([])
      setIdeaTags([])
      setAiOutputs([])
      setResearchRuns([])
      setResearchQuery('')
      setTagInput('')

      await refreshIdeas()

      navigate(
        `/ideas/inbox/${created.id}`,
      )

      setNotice(
        'Idee gespeichert und in die Inbox gelegt.',
      )
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Idee konnte nicht gespeichert werden.',
      )
    } finally {
      setCreating(false)
    }
  }


  async function handleAnalyze() {
    if (
      !selectedIdea
      || analyzing
    ) {
      return
    }

    setAnalyzing(true)
    setError(null)
    setNotice(null)

    try {
      const analyzed =
        await analyzeIdea(
          selectedIdea.id,
        )

      setSelectedIdea(analyzed)
      setIdeas((current) =>
        current.map((idea) =>
          idea.id === analyzed.id
            ? analyzed
            : idea,
        ),
      )
      setNotice(
        'Grundausarbeitung aktualisiert.',
      )
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'KI-Analyse fehlgeschlagen.',
      )
    } finally {
      setAnalyzing(false)
    }
  }


  async function handleRunMode(
    mode: IdeaAIMode,
  ) {
    if (
      !selectedIdea
      || runningMode
    ) {
      return
    }

    setRunningMode(mode)
    setError(null)
    setNotice(null)

    try {
      const output =
        await runIdeaAIMode(
          selectedIdea.id,
          mode,
          aiInstruction,
        )

      setAiOutputs((current) => [
        output,
        ...current,
      ])
      setNotice(
        `${getModeLabel(mode)} abgeschlossen.`,
      )
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'KI-Modus fehlgeschlagen.',
      )
    } finally {
      setRunningMode(null)
    }
  }


  async function handleFindSimilar() {
    if (
      !selectedIdea
      || findingSimilar
    ) {
      return
    }

    setFindingSimilar(true)
    setError(null)
    setSimilarSearched(true)

    try {
      setSimilarIdeas(
        await findSimilarIdeas(
          selectedIdea.id,
        ),
      )
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Aehnliche Ideen konnten nicht gesucht werden.',
      )
    } finally {
      setFindingSimilar(false)
    }
  }


  async function handleResearch(
    mode: ResearchMode,
  ) {
    if (
      !selectedIdea
      || runningResearch
    ) {
      return
    }

    setRunningResearch(mode)
    setError(null)
    setNotice(null)

    try {
      const run = await runIdeaResearch(
        selectedIdea.id,
        mode,
        researchQuery,
      )

      setResearchRuns((current) => [
        run,
        ...current,
      ])
      setNotice('Recherche gespeichert.')
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Recherche fehlgeschlagen.',
      )
    } finally {
      setRunningResearch(null)
    }
  }


  async function handleConvertToProject() {
    if (
      !selectedIdea
      || convertingProject
    ) {
      return
    }

    setConvertingProject(true)
    setError(null)

    try {
      const project = await createProjectFromIdea(
        selectedIdea.id,
      )
      navigate(`/projects/${project.id}`)
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Projekt konnte nicht erstellt werden.',
      )
    } finally {
      setConvertingProject(false)
    }
  }


  async function handleChat(
    event: FormEvent,
  ) {
    event.preventDefault()

    if (!selectedIdea) {
      return
    }

    const text = chatInput.trim()

    if (!text || chatting) {
      return
    }

    setChatting(true)
    setError(null)

    try {
      const response =
        await sendIdeaMessage(
          selectedIdea.id,
          text,
        )

      setMessages((current) => [
        ...current,
        response.user_message,
        response.assistant_message,
      ])
      setChatInput('')
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Nachricht konnte nicht gesendet werden.',
      )
    } finally {
      setChatting(false)
    }
  }


  async function handleArchiveToggle() {
    if (!selectedIdea || savingOrganization) {
      return
    }

    await updateOrganization({
      status:
        selectedIdea.status === 'archived'
          ? 'inbox'
          : 'archived',
    })
  }


  async function handleDelete() {
    if (!selectedIdea) {
      return
    }

    const confirmed = window.confirm(
      `Idee "${selectedIdea.title}" wirklich loeschen?`,
    )

    if (!confirmed) {
      return
    }

    try {
      await deleteIdea(selectedIdea.id)
      setSelectedIdea(null)
      setMessages([])
      setIdeaTags([])
      setAiOutputs([])
      setResearchRuns([])
      setResearchQuery('')
      await refreshIdeas()
      navigate(listBasePath)
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Idee konnte nicht geloescht werden.',
      )
    }
  }


  return (
    <div className="ideas-route">
      <div className="ideas-page-heading">
        <div>
          <span className="eyebrow">
            IDEEN
          </span>
          <h1>{pageTitle}</h1>
        </div>

        {filterStatus === 'inbox' && (
          <span className="inbox-counter">
            {visibleIdeas.length} offen
          </span>
        )}

        {isArchiveView && (
          <span className="archive-counter">
            {visibleIdeas.length} archiviert
          </span>
        )}
      </div>

      {(error || notice) && (
        <div
          className={
            error
              ? 'banner error'
              : 'banner notice'
          }
        >
          {error ?? notice}
        </div>
      )}

      <div className="layout">
        <aside className="sidebar">
          {isArchiveView ? (
            <div className="archive-sidebar-note">
              <strong>Archiv</strong>
              <p>
                Hier liegen Ideen, die gerade keine
                Aufmerksamkeit brauchen. Du kannst sie
                jederzeit wieder in die Inbox holen.
              </p>
            </div>
          ) : (
            <form
              className="new-idea"
              onSubmit={handleCreate}
            >
              <label htmlFor="new-idea">
                Neue Idee
              </label>

              <textarea
                id="new-idea"
                value={newIdea}
                onChange={(event) =>
                  setNewIdea(event.target.value)
                }
                placeholder="Was ist dir gerade eingefallen?"
                rows={5}
              />

              <button
                className="primary"
                disabled={
                  creating
                  || !newIdea.trim()
                }
              >
                {creating
                  ? 'Speichere ...'
                  : 'Sofort in Inbox speichern'}
              </button>

              <small className="muted">
                Keine KI-Wartezeit. Ausarbeiten nur auf Wunsch.
              </small>
            </form>
          )}

          <section className="idea-list">
            <div className="section-heading">
              <h2>
                {filterStatus || filterFavorite
                  ? pageTitle
                  : 'Meine Ideen'}
              </h2>
              <span>{visibleIdeas.length}</span>
            </div>

            {loadingIdeas && (
              <p className="muted">
                Lade Ideen ...
              </p>
            )}

            {!loadingIdeas
              && visibleIdeas.length === 0
              && (
                <p className="muted">
                  Keine Ideen gefunden.
                </p>
              )}

            {visibleIdeas.map((idea) => (
              <button
                key={idea.id}
                className={
                  selectedIdea?.id === idea.id
                    ? 'idea-card active'
                    : 'idea-card'
                }
                onClick={() =>
                  navigate(
                    `${listBasePath}/${idea.id}`,
                  )
                }
              >
                <div className="idea-card-title">
                  <strong>{idea.title}</strong>

                  {idea.is_favorite && (
                    <span
                      className="favorite-indicator"
                      title="Favorit"
                    >
                      &#9733;
                    </span>
                  )}
                </div>

                <span className="idea-meta">
                  {formatDate(idea.created_at)}
                </span>

                <span className="status">
                  {getStatusLabel(idea.status)}
                </span>
              </button>
            ))}
          </section>
        </aside>

        <section className="content">
          {!selectedIdea && (
            <div className="empty-state">
              <div className="empty-icon">
                &#128161;
              </div>

              <h2>
                {isArchiveView
                  ? 'Archivierte Ideen'
                  : 'Deine Ideen warten.'}
              </h2>
              <p>
                {isArchiveView
                  ? 'Wähle eine archivierte Idee aus oder stelle sie wieder her.'
                  : 'Speichere etwas Neues oder öffne eine bestehende Idee.'}
              </p>
            </div>
          )}

          {selectedIdea && (
            <>
              <article className="idea-detail">
                <div className="detail-header">
                  <div>
                    <span className="eyebrow">
                      IDEE #{selectedIdea.id}
                    </span>

                    <h2>{selectedIdea.title}</h2>

                    <p className="muted">
                      {formatDate(
                        selectedIdea.created_at,
                      )}
                    </p>
                  </div>

                  <div className="actions">
                    <button
                      className="secondary"
                      onClick={handleAnalyze}
                      disabled={analyzing}
                    >
                      {analyzing
                        ? 'KI arbeitet ...'
                        : selectedIdea.summary
                          ? 'Grundausarbeitung neu'
                          : 'Grundausarbeitung'}
                    </button>

                    {!isArchiveView && (
                      <button
                        className="project-convert-button"
                        disabled={convertingProject}
                        onClick={() =>
                          void handleConvertToProject()
                        }
                      >
                        {convertingProject
                          ? 'Erstelle Projekt ...'
                          : '🔨 Als Projekt umsetzen'}
                      </button>
                    )}

                    <button
                      type="button"
                      className="archive-action-button"
                      disabled={savingOrganization}
                      onClick={() =>
                        void handleArchiveToggle()
                      }
                    >
                      {isArchiveView
                        ? '↩ Wiederherstellen'
                        : '📦 Archivieren'}
                    </button>

                    <button
                      className="danger"
                      onClick={handleDelete}
                    >
                      L&ouml;schen
                    </button>
                  </div>
                </div>

                <section className="idea-organization">
                  <div className="organization-heading">
                    <div>
                      <span className="eyebrow">
                        ORGANISATION
                      </span>
                      <h3>Idee einordnen</h3>
                    </div>

                    <button
                      type="button"
                      className={
                        selectedIdea.is_favorite
                          ? 'favorite-button active'
                          : 'favorite-button'
                      }
                      disabled={savingOrganization}
                      onClick={() =>
                        void updateOrganization({
                          is_favorite:
                            !selectedIdea.is_favorite,
                        })
                      }
                    >
                      {selectedIdea.is_favorite
                        ? '\u2605 Favorit'
                        : '\u2606 Als Favorit markieren'}
                    </button>
                  </div>

                  <div className="organization-grid">
                    <label className="organization-field">
                      <span>Status</span>

                      <select
                        value={selectedIdea.status}
                        disabled={savingOrganization}
                        onChange={(event) =>
                          void updateOrganization({
                            status: event.target.value as IdeaStatus,
                          })
                        }
                      >
                        {STATUS_OPTIONS.map((option) => (
                          <option
                            key={option.value}
                            value={option.value}
                          >
                            {option.label}
                          </option>
                        ))}
                      </select>
                    </label>

                    <label className="organization-field">
                      <span>Kategorie</span>

                      <select
                        value={
                          selectedIdea.category_id
                          ?? ''
                        }
                        disabled={savingOrganization}
                        onChange={(event) =>
                          void updateOrganization({
                            category_id:
                              event.target.value
                                ? Number(
                                    event.target.value,
                                  )
                                : null,
                          })
                        }
                      >
                        <option value="">
                          Keine Kategorie
                        </option>

                        {categories.map((category) => (
                          <option
                            key={category.id}
                            value={category.id}
                          >
                            {category.name}
                          </option>
                        ))}
                      </select>
                    </label>
                  </div>

                  <div className="tag-editor">
                    <span className="organization-label">
                      Tags
                    </span>

                    {ideaTags.length > 0 ? (
                      <div className="tag-list">
                        {ideaTags.map((tag) => (
                          <span
                            key={tag.id}
                            className="tag-chip"
                          >
                            #{tag.name}
                          </span>
                        ))}
                      </div>
                    ) : (
                      <p className="muted">
                        Noch keine Tags.
                      </p>
                    )}

                    <div className="tag-input-row">
                      <input
                        type="text"
                        value={tagInput}
                        onChange={(event) =>
                          setTagInput(
                            event.target.value,
                          )
                        }
                        placeholder="python, automation, telegram"
                      />

                      <button
                        type="button"
                        className="secondary"
                        disabled={savingTags}
                        onClick={() =>
                          void handleSaveTags()
                        }
                      >
                        {savingTags
                          ? 'Speichere ...'
                          : 'Tags speichern'}
                      </button>
                    </div>

                    <small className="muted">
                      Mehrere Tags mit Komma trennen.
                      Maximal 10 Tags.
                    </small>
                  </div>
                </section>

                <section className="original">
                  <h3>Originalidee</h3>
                  <p>{selectedIdea.original_text}</p>
                </section>

                {!selectedIdea.summary && (
                  <div className="analysis-empty-callout">
                    <div>
                      <strong>
                        Noch keine Grundausarbeitung
                      </strong>
                      <p>
                        Die Idee wurde bewusst nur gespeichert.
                        Starte die KI erst, wenn du sie wirklich
                        genauer ansehen willst.
                      </p>
                    </div>

                    <button
                      className="primary"
                      disabled={analyzing}
                      onClick={() =>
                        void handleAnalyze()
                      }
                    >
                      {analyzing
                        ? 'KI arbeitet ...'
                        : '\u2728 Mit KI ausarbeiten'}
                    </button>
                  </div>
                )}

                <div className="analysis-grid">
                  <InfoBlock
                    title="Zusammenfassung"
                    content={selectedIdea.summary}
                  />
                  <InfoBlock
                    title="Problem"
                    content={selectedIdea.problem}
                  />
                  <InfoBlock
                    title="Umsetzung"
                    content={selectedIdea.solution}
                  />
                  <InfoBlock
                    title="MVP"
                    content={selectedIdea.mvp}
                  />
                  <InfoBlock
                    title="Schwierigkeiten"
                    content={selectedIdea.difficulties}
                  />
                  <InfoBlock
                    title="Naechste Schritte"
                    content={selectedIdea.next_steps}
                  />
                </div>
              </article>

              <section className="ai-tools-section">
                <div className="section-title-row">
                  <div>
                    <span className="eyebrow">
                      KI-WERKZEUGE
                    </span>
                    <h2>Was soll die KI tun?</h2>
                  </div>
                </div>

                <p className="muted ai-tools-intro">
                  Jeder Modus wird nur auf deinen Klick gestartet
                  und als Ergebnis bei dieser Idee gespeichert.
                </p>

                <label className="ai-instruction-field">
                  <span>
                    Optionaler Fokus f&uuml;r den n&auml;chsten Lauf
                  </span>
                  <input
                    value={aiInstruction}
                    onChange={(event) =>
                      setAiInstruction(
                        event.target.value,
                      )
                    }
                    placeholder="z. B. besonders auf Datenschutz achten"
                  />
                </label>

                <div className="ai-mode-grid">
                  {AI_MODES.map((item) => (
                    <button
                      key={item.mode}
                      type="button"
                      className="ai-mode-card"
                      disabled={Boolean(runningMode)}
                      onClick={() =>
                        void handleRunMode(item.mode)
                      }
                    >
                      <span className="ai-mode-icon">
                        {item.icon}
                      </span>
                      <strong>{item.title}</strong>
                      <small>{item.description}</small>
                      <span className="ai-mode-action">
                        {runningMode === item.mode
                          ? 'KI arbeitet ...'
                          : 'Starten ->'}
                      </span>
                    </button>
                  ))}
                </div>

                <div className="ai-output-list">
                  {aiOutputs.length > 0 && (
                    <div className="section-title-row compact">
                      <div>
                        <span className="eyebrow">
                          VERLAUF
                        </span>
                        <h3>Gespeicherte KI-Ergebnisse</h3>
                      </div>
                    </div>
                  )}

                  {aiOutputs.map((output) => (
                    <article
                      key={output.id}
                      className="ai-output-card"
                    >
                      <div className="ai-output-head">
                        <strong>
                          {getModeLabel(output.mode)}
                        </strong>
                        <span>
                          {formatDate(output.created_at)}
                        </span>
                      </div>
                      <p>{output.content}</p>
                    </article>
                  ))}
                </div>
              </section>

              <section className="similar-section">
                <div className="section-title-row">
                  <div>
                    <span className="eyebrow">
                      ZUSAMMENHAENGE
                    </span>
                    <h2>&Auml;hnliche Ideen</h2>
                  </div>

                  <button
                    className="secondary"
                    disabled={findingSimilar}
                    onClick={() =>
                      void handleFindSimilar()
                    }
                  >
                    {findingSimilar
                      ? 'KI vergleicht ...'
                      : 'Aehnliche Ideen finden'}
                  </button>
                </div>

                {!similarSearched && (
                  <p className="muted">
                    Die Suche wird nur auf Wunsch gestartet und
                    vergleicht die Bedeutung deiner Ideen.
                  </p>
                )}

                {similarSearched
                  && !findingSimilar
                  && similarIdeas.length === 0
                  && (
                    <div className="similar-empty">
                      Keine ausreichend &auml;hnliche Idee gefunden.
                    </div>
                  )}

                <div className="similar-list">
                  {similarIdeas.map((match) => (
                    <Link
                      key={match.idea.id}
                      to={`/ideas/${match.idea.id}`}
                      className="similar-card"
                    >
                      <div>
                        <strong>
                          {match.idea.title}
                        </strong>
                        <p>{match.reason}</p>
                      </div>
                      <span>{match.score}%</span>
                    </Link>
                  ))}
                </div>
              </section>

              <ResearchPanel
                runs={researchRuns}
                query={researchQuery}
                runningMode={runningResearch}
                onQueryChange={setResearchQuery}
                onRun={(mode) =>
                  void handleResearch(mode)
                }
              />

              <section className="chat">
                <div className="chat-header">
                  <span className="eyebrow">
                    FREIER CHAT
                  </span>
                  <h2>Chat zur Idee</h2>
                </div>

                <div
                  ref={messagesRef}
                  className="messages"
                >
                  {messages.length === 0 && (
                    <div className="chat-empty">
                      Frag frei nach oder diskutiere eine
                      Entscheidung zur Idee.
                    </div>
                  )}

                  {messages.map((message) => (
                    <div
                      key={message.id}
                      className={
                        `message ${message.role}`
                      }
                    >
                      <span className="message-role">
                        {message.role === 'user'
                          ? 'Du'
                          : 'KI'}
                      </span>
                      <p>{message.content}</p>
                    </div>
                  ))}
                </div>

                <form
                  className="chat-form"
                  onSubmit={handleChat}
                >
                  <textarea
                    value={chatInput}
                    onChange={(event) =>
                      setChatInput(
                        event.target.value,
                      )
                    }
                    placeholder="Was moechtest du zu dieser Idee besprechen?"
                    rows={3}
                  />

                  <button
                    className="primary"
                    disabled={
                      chatting
                      || !chatInput.trim()
                    }
                  >
                    {chatting
                      ? 'KI denkt ...'
                      : 'Senden'}
                  </button>
                </form>
              </section>
            </>
          )}
        </section>
      </div>
    </div>
  )
}


function InfoBlock({
  title,
  content,
}: {
  title: string
  content: string | null
}) {
  return (
    <section className="info-block">
      <h3>{title}</h3>
      <p
        className={
          !content
            ? 'muted'
            : undefined
        }
      >
        {content
          ?? 'Noch nicht von der KI ausgearbeitet.'}
      </p>
    </section>
  )
}


export default IdeasApp
