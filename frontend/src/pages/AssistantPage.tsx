import {
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react'
import type { CSSProperties, FormEvent } from 'react'
import {
  Link,
  useNavigate,
} from 'react-router'

import {
  cancelAssistantAction,
  clearAssistantMessages,
  confirmAssistantAction,
  getAssistantMessages,
  sendAssistantMessage,
} from '../centralAssistantApi'
import { getProjects } from '../projectApi'
import { getTasks } from '../taskApi'
import {
  getCalendarDay,
  getCalendarPreferences,
} from '../calendarApi'
import { getLatestNews } from '../newsApi'
import { getBusinessOpportunities } from '../businessApi'
import Icon from '../ui/Icon'
import type { IconName } from '../ui/Icon'
import RobotMark from '../ui/RobotMark'
import type {
  CentralAssistantMessage,
  Project,
} from '../types'

const QUICK_PROMPTS: Array<{ label: string; prompt: string; icon: IconName }> = [
  { label: 'Was steht heute an?', prompt: 'Was steht heute an?', icon: 'calendar' },
  { label: 'Was ist aktuell überfällig?', prompt: 'Was ist aktuell überfällig?', icon: 'clock' },
  { label: 'Woran sollte ich als Nächstes arbeiten?', prompt: 'Woran sollte ich als Nächstes arbeiten?', icon: 'target' },
  { label: 'Was habe ich morgen im Kalender?', prompt: 'Was habe ich morgen im Kalender?', icon: 'calendar' },
  { label: 'Welche Businesschance ist aktuell am stärksten?', prompt: 'Welche Businesschance ist aktuell am stärksten?', icon: 'chart' },
  { label: 'Ist im Homelab alles okay?', prompt: 'Ist im Homelab alles okay?', icon: 'homelab' },
]

interface AssistantInsights {
  openTasks: number
  overdueTasks: number
  completion: number
  todayEvents: number
  tomorrowEvents: number
  newsCount: number
  businessCount: number
  topBusinessScore: number | null
  focusMinutes: number
}

const EMPTY_INSIGHTS: AssistantInsights = {
  openTasks: 0,
  overdueTasks: 0,
  completion: 0,
  todayEvents: 0,
  tomorrowEvents: 0,
  newsCount: 0,
  businessCount: 0,
  topBusinessScore: null,
  focusMinutes: 60,
}

function dateKey(date: Date): string {
  return [
    date.getFullYear(),
    String(date.getMonth() + 1).padStart(2, '0'),
    String(date.getDate()).padStart(2, '0'),
  ].join('-')
}


function sameLocalDay(value: string, target: Date): boolean {
  const date = new Date(value)
  return date.getFullYear() === target.getFullYear()
    && date.getMonth() === target.getMonth()
    && date.getDate() === target.getDate()
}

function messageTime(value: string): string {
  return new Intl.DateTimeFormat('de-DE', {
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(value))
}

export default function AssistantPage() {
  const navigate = useNavigate()
  const [messages, setMessages] = useState<CentralAssistantMessage[]>([])
  const [projects, setProjects] = useState<Project[]>([])
  const [projectId, setProjectId] = useState<number | null>(null)
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(true)
  const [sending, setSending] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [insights, setInsights] = useState<AssistantInsights>(EMPTY_INSIGHTS)
  const [insightsLoading, setInsightsLoading] = useState(true)
  const endRef = useRef<HTMLDivElement | null>(null)

  const activeProjects = useMemo(
    () => projects.filter((project) => project.status !== 'archived'),
    [projects],
  )

  const today = useMemo(() => new Date(), [])
  const tomorrow = useMemo(() => {
    const value = new Date(today)
    value.setDate(value.getDate() + 1)
    return value
  }, [today])

  const dateLabel = useMemo(() => new Intl.DateTimeFormat('de-DE', {
    weekday: 'long',
    day: '2-digit',
    month: 'long',
  }).format(today), [today])

  useEffect(() => {
    async function load() {
      try {
        const [messageData, projectData] = await Promise.all([
          getAssistantMessages(),
          getProjects(),
        ])
        setMessages(messageData)
        setProjects(projectData)
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Assistant konnte nicht geladen werden.')
      } finally {
        setLoading(false)
      }
    }

    async function loadInsights() {
      const results = await Promise.allSettled([
        getTasks('all'),
        getCalendarDay(dateKey(today)),
        getCalendarDay(dateKey(tomorrow)),
        getLatestNews(),
        getBusinessOpportunities(),
        getCalendarPreferences(),
      ])

      const taskData = results[0].status === 'fulfilled' ? results[0].value : []
      const calendarToday = results[1].status === 'fulfilled' ? results[1].value : null
      const calendarTomorrow = results[2].status === 'fulfilled' ? results[2].value : null
      const news = results[3].status === 'fulfilled' ? results[3].value : null
      const business = results[4].status === 'fulfilled' ? results[4].value : []
      const preferences = results[5].status === 'fulfilled' ? results[5].value : null

      const activeTasks = taskData.filter((task) => task.status !== 'archived')
      const doneTasks = activeTasks.filter((task) => task.status === 'done').length
      const openTasks = activeTasks.filter((task) => task.status !== 'done')
      const now = Date.now()
      const overdueTasks = openTasks.filter((task) => task.due_date && new Date(task.due_date).getTime() < now && !sameLocalDay(task.due_date, today)).length
      const completion = activeTasks.length ? Math.round((doneTasks / activeTasks.length) * 100) : 0
      const activeBusiness = business.filter((item) => item.status !== 'rejected')
      const topBusinessScore = activeBusiness.length
        ? Math.max(...activeBusiness.map((item) => item.total_score))
        : null

      setInsights({
        openTasks: openTasks.length,
        overdueTasks,
        completion,
        todayEvents: calendarToday?.events.length ?? 0,
        tomorrowEvents: calendarTomorrow?.events.length ?? 0,
        newsCount: news?.items.length ?? 0,
        businessCount: activeBusiness.length,
        topBusinessScore,
        focusMinutes: preferences?.default_focus_minutes ?? 60,
      })
      setInsightsLoading(false)
    }

    void load()
    void loadInsights()
  }, [today, tomorrow])

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [messages, sending])

  async function submitMessage(value: string) {
    const content = value.trim()
    if (!content || sending) return

    setSending(true)
    setError(null)
    setInput('')

    try {
      const response = await sendAssistantMessage(content, projectId)
      setMessages((current) => [
        ...current,
        response.user_message,
        response.assistant_message,
      ])
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Nachricht konnte nicht gesendet werden.')
      setInput(content)
    } finally {
      setSending(false)
    }
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    await submitMessage(input)
  }

  async function handleClear() {
    if (!window.confirm('Zentralen Assistant-Chat wirklich leeren?')) return
    try {
      await clearAssistantMessages()
      setMessages([])
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Chat konnte nicht geleert werden.')
    }
  }

  async function handleConfirmation(id: number, confirm: boolean) {
    setError(null)
    try {
      const result = confirm
        ? await confirmAssistantAction(id)
        : await cancelAssistantAction(id)
      const fresh = await getAssistantMessages()
      setMessages([...fresh, ...(fresh.some((item) => item.id === result.id) ? [] : [result])])
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Aktion konnte nicht verarbeitet werden.')
    }
  }

  if (loading) {
    return (
      <div className="assistant-page assistant-loading-screen">
        <RobotMark />
        <div className="assistant-loading">Assistant wird initialisiert ...</div>
      </div>
    )
  }

  return (
    <div className="assistant-page assistant-v011">
      <div className="assistant-layout-v011">
        <div className="assistant-primary-column">
          <header className="assistant-hero assistant-hero-v011">
            <div className="assistant-hero-visual">
              <RobotMark />
              <div className="assistant-hero-copy">
                <span className="eyebrow neon-eyebrow">ZENTRALE KI</span>
                <h1>Assistant</h1>
                <p>
                  Dein persönlicher KI-Kern für Kalender, Aufgaben, Projekte, Ideen,
                  Wissen, Business, Memory und Aktuelles.
                </p>
              </div>
            </div>

            <button
              type="button"
              className="secondary assistant-clear-button"
              onClick={handleClear}
              disabled={messages.length === 0}
            >
              <Icon name="trash" size={15} />
              Chat leeren
            </button>
          </header>

          <section className="assistant-context-bar assistant-context-v011">
            <div className="assistant-context-copy">
              <span className="assistant-context-icon"><Icon name="globe" size={18} /></span>
              <div>
                <strong>Kontext</strong>
                <span>Wähle optional ein Projekt als Fokus für diese Unterhaltung.</span>
              </div>
            </div>
            <label className="assistant-context-select">
              <Icon name="globe" size={16} />
              <select
                value={projectId ?? ''}
                onChange={(event) => setProjectId(event.target.value ? Number(event.target.value) : null)}
              >
                <option value="">Globaler Assistant</option>
                {activeProjects.map((project) => (
                  <option key={project.id} value={project.id}>
                    #{project.id} · {project.title}
                  </option>
                ))}
              </select>
            </label>
          </section>

          {error && <div className="assistant-error">{error}</div>}

          <div className="assistant-quick-prompts assistant-quick-prompts-v011">
            {QUICK_PROMPTS.map((item) => (
              <button
                type="button"
                key={item.prompt}
                onClick={() => void submitMessage(item.prompt)}
                disabled={sending}
              >
                <Icon name={item.icon} size={15} />
                {item.label}
                <span>›</span>
              </button>
            ))}
          </div>

          <section className="assistant-chat-shell assistant-chat-v011">
            <div className="assistant-chat-messages">
              {messages.length === 0 && (
                <div className="assistant-empty assistant-empty-v011">
                  <RobotMark />
                  <span className="eyebrow neon-eyebrow">BEREIT</span>
                  <h2>Was soll ich für dich tun?</h2>
                  <p>
                    Frag nach deinem Tag, deinem Wissen oder lass den Assistant direkt
                    Termine, Erinnerungen, Ideen, Projekte und Aufgaben anlegen.
                  </p>
                  <div className="assistant-examples">
                    <span>„Erinnere mich morgen um 18 Uhr ans Backup.“</span>
                    <span>„Was weiß ich über Server Orion?“</span>
                    <span>„Plane meinen Abend sinnvoll.“</span>
                  </div>
                </div>
              )}

              {messages.map((message) => (
                <article
                  key={message.id}
                  className={`assistant-message ${message.role === 'user' ? 'user' : 'assistant'}`}
                >
                  <div className="assistant-message-avatar">
                    {message.role === 'user'
                      ? <span className="assistant-user-avatar"><Icon name="user" size={16} /></span>
                      : <RobotMark compact />}
                  </div>
                  <div className="assistant-message-bubble">
                    <div className="assistant-message-meta">
                      <span>{message.role === 'user' ? 'Du' : 'Assistant'}</span>
                      <time>{messageTime(message.created_at)}</time>
                    </div>
                    <div className="assistant-message-content">{message.content}</div>

                    {message.actions.length > 0 && (
                      <div className="assistant-action-list">
                        {message.actions.map((action, index) => (
                          <button
                            type="button"
                            key={`${message.id}-action-${index}`}
                            className="assistant-action-result"
                            onClick={() => action.url && navigate(action.url)}
                            disabled={!action.url}
                          >
                            <span>{action.status === 'failed' ? '⚠' : '✓'}</span>
                            <span>
                              <strong>{action.title}</strong>
                              <small>{action.message}</small>
                            </span>
                          </button>
                        ))}
                      </div>
                    )}

                    {message.confirmation && (
                      <div className={`assistant-confirmation ${message.confirmation.status}`}>
                        <strong>Bestätigung erforderlich</strong>
                        <span>{message.confirmation.prompt}</span>
                        {message.confirmation.status === 'pending' ? (
                          <div>
                            <button
                              type="button"
                              className="danger"
                              onClick={() => void handleConfirmation(message.confirmation!.id, true)}
                            >
                              Endgültig löschen
                            </button>
                            <button
                              type="button"
                              className="secondary"
                              onClick={() => void handleConfirmation(message.confirmation!.id, false)}
                            >
                              Abbrechen
                            </button>
                          </div>
                        ) : (
                          <small>Status: {message.confirmation.status}</small>
                        )}
                      </div>
                    )}

                    {message.sources.length > 0 && (
                      <details className="assistant-sources">
                        <summary>Quellen aus deinem System · {message.sources.length}</summary>
                        <div>
                          {message.sources.map((source) => (
                            <button
                              type="button"
                              key={`${source.kind}-${source.id}`}
                              onClick={() => navigate(source.path)}
                            >
                              <span>{source.kind}</span>
                              <strong>{source.title}</strong>
                              <small>{source.snippet}</small>
                            </button>
                          ))}
                        </div>
                      </details>
                    )}
                  </div>
                </article>
              ))}

              {sending && (
                <article className="assistant-message assistant">
                  <div className="assistant-message-avatar"><RobotMark compact /></div>
                  <div className="assistant-message-bubble">
                    <div className="assistant-message-meta"><span>Assistant</span><time>denkt</time></div>
                    <div className="assistant-typing"><span /><span /><span /></div>
                  </div>
                </article>
              )}
              <div ref={endRef} />
            </div>

            <form className="assistant-composer assistant-composer-v011" onSubmit={handleSubmit}>
              <div className="assistant-composer-field">
                <Icon name="sparkle" size={17} />
                <textarea
                  value={input}
                  onChange={(event) => setInput(event.target.value)}
                  placeholder="Frag deinen Assistant oder gib ihm eine Aufgabe ..."
                  rows={2}
                  onKeyDown={(event) => {
                    if (event.key === 'Enter' && !event.shiftKey) {
                      event.preventDefault()
                      void submitMessage(input)
                    }
                  }}
                />
              </div>
              <button type="submit" className="assistant-send-button" disabled={sending || !input.trim()}>
                <Icon name="send" size={20} />
                <span>{sending ? 'Denke ...' : 'Senden'}</span>
              </button>
            </form>
          </section>
        </div>

        <aside className="assistant-insights-rail" aria-label="Assistant Überblick">
          <section className="insight-card insight-date-card">
            <div className="insight-card-head"><span><Icon name="calendar" size={15} /> Heute</span></div>
            <div className="insight-date-main">
              <strong>{String(today.getDate()).padStart(2, '0')}</strong>
              <div>
                <span>{new Intl.DateTimeFormat('de-DE', { month: 'long' }).format(today)}</span>
                <small>{today.getFullYear()}</small>
              </div>
            </div>
            <p>{dateLabel}</p>
          </section>

          <Link to="/tasks" className="insight-card insight-link-card">
            <div className="insight-card-head"><span><Icon name="tasks" size={15} /> Offene Aufgaben</span><b>•••</b></div>
            <div className="insight-split">
              <div><strong>{insightsLoading ? '–' : insights.openTasks}</strong><small>{insights.overdueTasks} überfällig</small></div>
              <div className="progress-orb" style={{ '--progress': `${insights.completion}%` } as CSSProperties}>
                <span>{insights.completion}%</span>
              </div>
            </div>
          </Link>

          <Link to="/calendar" className="insight-card insight-link-card">
            <div className="insight-card-head"><span><Icon name="calendar" size={15} /> Kalender</span><b>•••</b></div>
            <div className="insight-metric-pair">
              <div><strong>{insightsLoading ? '–' : insights.todayEvents}</strong><small>heute</small></div>
              <span />
              <div><strong>{insightsLoading ? '–' : insights.tomorrowEvents}</strong><small>morgen</small></div>
            </div>
          </Link>

          <Link to="/news" className="insight-card insight-link-card insight-news-card">
            <div className="insight-card-head"><span><Icon name="news" size={15} /> News</span><b>•••</b></div>
            <div className="insight-split">
              <div><strong>{insightsLoading ? '–' : insights.newsCount}</strong><small>kuratierte Meldungen</small></div>
              <span className="insight-wave" aria-hidden="true"><i /><i /><i /><i /><i /></span>
            </div>
          </Link>

          <Link to="/business" className="insight-card insight-link-card">
            <div className="insight-card-head"><span><Icon name="chart" size={15} /> Business-Chancen</span><b>•••</b></div>
            <div className="insight-split">
              <div><strong>{insightsLoading ? '–' : insights.businessCount}</strong><small>aktive Chancen</small></div>
              <div className="insight-score"><span>Top</span><strong>{insights.topBusinessScore === null ? '–' : insights.topBusinessScore.toFixed(1)}</strong></div>
            </div>
          </Link>

          <Link to="/calendar" className="insight-card insight-link-card insight-focus-card">
            <div className="insight-card-head"><span><Icon name="target" size={15} /> Fokus</span><b>•••</b></div>
            <div className="insight-split">
              <div><strong className="insight-focus-title">Tiefarbeit</strong><small>empfohlener Fokusblock</small></div>
              <div className="focus-ring"><strong>{insights.focusMinutes}</strong><small>min</small></div>
            </div>
          </Link>
        </aside>
      </div>
    </div>
  )
}
