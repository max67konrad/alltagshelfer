import {
  useEffect,
  useMemo,
  useState,
} from 'react'
import { Link } from 'react-router'

import { getIdeas } from '../api'
import { getProjects } from '../projectApi'
import { getDailyRecap } from '../recapApi'
import { getTasks } from '../taskApi'
import { getReminders } from '../reminderApi'
import { getBusinessOpportunities } from '../businessApi'
import {
  getLatestDailyBrief,
  getLatestNews,
} from '../newsApi'
import { getCalendarDay } from '../calendarApi'
import { useAuth } from '../auth/AuthContext'
import { getHomelabOverview } from '../homelabApi'
import Icon from '../ui/Icon'
import RobotMark from '../ui/RobotMark'

import type {
  BusinessOpportunity,
  CalendarDay,
  DailyBriefV06,
  DailyRecap,
  GlobalTask,
  Idea,
  NewsRun,
  Project,
  Reminder,
  HomelabOverview,
} from '../types'

function sameLocalDay(value: string, target: Date): boolean {
  const date = new Date(value)
  return date.getFullYear() === target.getFullYear()
    && date.getMonth() === target.getMonth()
    && date.getDate() === target.getDate()
}

function formatDue(value: string | null): string {
  if (!value) return 'ohne Termin'
  return new Intl.DateTimeFormat('de-DE', { dateStyle: 'short' }).format(new Date(value))
}

function formatReminder(value: string): string {
  return new Intl.DateTimeFormat('de-DE', {
    dateStyle: 'short',
    timeStyle: 'short',
  }).format(new Date(value))
}

function greeting(): string {
  const hour = new Date().getHours()
  if (hour < 11) return 'Guten Morgen'
  if (hour < 18) return 'Guten Tag'
  return 'Guten Abend'
}

export default function DashboardPage() {
  const { user } = useAuth()
  const [ideas, setIdeas] = useState<Idea[]>([])
  const [projects, setProjects] = useState<Project[]>([])
  const [tasks, setTasks] = useState<GlobalTask[]>([])
  const [reminders, setReminders] = useState<Reminder[]>([])
  const [businessOpportunities, setBusinessOpportunities] = useState<BusinessOpportunity[]>([])
  const [news, setNews] = useState<NewsRun | null>(null)
  const [dailyBrief, setDailyBrief] = useState<DailyBriefV06 | null>(null)
  const [calendarDay, setCalendarDay] = useState<CalendarDay | null>(null)
  const [recap, setRecap] = useState<DailyRecap | null>(null)
  const [homelab, setHomelab] = useState<HomelabOverview | null>(null)
  const [loading, setLoading] = useState(true)
  const [loadingRecap, setLoadingRecap] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    async function load() {
      try {
        const today = new Date()
        const todayKey = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}`
        const [ideaData, projectData, taskData, reminderData, businessData, newsData, briefData, calendarData, homelabData] = await Promise.all([
          getIdeas(),
          getProjects(),
          getTasks('all'),
          getReminders(false),
          getBusinessOpportunities(),
          getLatestNews(),
          getLatestDailyBrief(),
          getCalendarDay(todayKey),
          getHomelabOverview(),
        ])
        setIdeas(ideaData)
        setProjects(projectData)
        setTasks(taskData)
        setReminders(reminderData)
        setBusinessOpportunities(businessData)
        setNews(newsData)
        setDailyBrief(briefData)
        setCalendarDay(calendarData)
        setHomelab(homelabData)
      } catch {
        setError('Dashboard konnte nicht vollständig geladen werden.')
      } finally {
        setLoading(false)
      }
    }
    void load()
  }, [])

  const activeIdeas = ideas.filter((idea) => idea.status !== 'archived')
  const inboxCount = activeIdeas.filter((idea) => idea.status === 'inbox').length
  const activeProjects = projects.filter((project) => ['planning', 'active'].includes(project.status))
  const now = new Date()
  const todayTasks = tasks.filter((task) => task.status !== 'done' && task.status !== 'archived' && task.due_date && sameLocalDay(task.due_date, now))
  const overdueTasks = tasks.filter((task) => task.status !== 'done' && task.status !== 'archived' && task.due_date && new Date(task.due_date).getTime() < now.getTime() && !sameLocalDay(task.due_date, now))
  const doingTasks = tasks.filter((task) => task.status === 'doing')

  const nextTasks = useMemo(() => {
    const priorityRank = { high: 0, normal: 1, low: 2 }
    return tasks
      .filter((task) => task.status !== 'done' && task.status !== 'archived')
      .sort((a, b) => {
        const overdueA = a.due_date && new Date(a.due_date).getTime() < Date.now() ? 0 : 1
        const overdueB = b.due_date && new Date(b.due_date).getTime() < Date.now() ? 0 : 1
        if (overdueA !== overdueB) return overdueA - overdueB
        if (priorityRank[a.priority] !== priorityRank[b.priority]) return priorityRank[a.priority] - priorityRank[b.priority]
        const dueA = a.due_date ? new Date(a.due_date).getTime() : Number.MAX_SAFE_INTEGER
        const dueB = b.due_date ? new Date(b.due_date).getTime() : Number.MAX_SAFE_INTEGER
        return dueA - dueB
      })
      .slice(0, 6)
  }, [tasks])

  const upcomingReminders = reminders
    .filter((reminder) => reminder.status === 'pending')
    .sort((a, b) => new Date(a.due_at).getTime() - new Date(b.due_at).getTime())
    .slice(0, 4)

  const interestingBusiness = businessOpportunities.filter((item) => item.status !== 'rejected')
  const topBusiness = [...interestingBusiness].sort((a, b) => b.total_score - a.total_score).slice(0, 3)
  const recentProjects = activeProjects.slice(0, 4)
  const recentIdeas = activeIdeas.slice(0, 4)
  const todayLabel = new Intl.DateTimeFormat('de-DE', {
    weekday: 'long',
    day: '2-digit',
    month: 'long',
    year: 'numeric',
  }).format(now)


  const homelabIssueCount = useMemo(() => {
    if (!homelab) return 0
    return (homelab.proxmox.error ? 1 : 0)
      + homelab.proxmox.nodes.filter((item) => item.status !== 'online').length
      + homelab.services.filter((item) => item.status !== 'online').length
  }, [homelab])

  async function handleRecap() {
    if (loadingRecap) return
    setLoadingRecap(true)
    setError(null)
    try {
      setRecap(await getDailyRecap())
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Tagesrückblick konnte nicht erstellt werden.')
    } finally {
      setLoadingRecap(false)
    }
  }

  return (
    <div className="dashboard-page dashboard-v2 dashboard-v011">
      <section className="dashboard-command-hero">
        <div className="dashboard-command-visual">
          <RobotMark />
          <div>
            <span className="eyebrow neon-eyebrow">PERSONAL COMMAND CENTER</span>
            <h1>{greeting()}, {user?.username ?? 'Max'}.</h1>
            <p>{todayLabel} · Dein Assistant hat deinen Tag, deine Projekte und offenen Punkte im Blick.</p>
          </div>
        </div>
        <div className="dashboard-command-actions">
          <Link to="/assistant" className="dashboard-primary-link"><Icon name="sparkle" size={17} /> Assistant fragen</Link>
          <Link to="/ideas/inbox" className="secondary button-link"><Icon name="idea" size={16} /> Idee erfassen</Link>
        </div>
        <div className="dashboard-command-scan" aria-hidden="true" />
      </section>

      {error && <div className="banner error">{error}</div>}

      <section className="dashboard-metrics-v011">
        <Link to="/calendar" className="today-hero-card metric-cyan">
          <span className="metric-icon"><Icon name="calendar" size={18} /></span>
          <div><span>Kalender</span><strong>{loading ? '–' : (calendarDay?.events.length ?? 0)}</strong><small>Termine heute</small></div>
        </Link>
        <Link to="/tasks?scope=today" className="today-hero-card metric-blue">
          <span className="metric-icon"><Icon name="tasks" size={18} /></span>
          <div><span>Heute fällig</span><strong>{loading ? '–' : todayTasks.length}</strong><small>Aufgaben</small></div>
        </Link>
        <Link to="/tasks?scope=overdue" className={`today-hero-card metric-danger ${overdueTasks.length ? 'warning' : ''}`}>
          <span className="metric-icon"><Icon name="clock" size={18} /></span>
          <div><span>Überfällig</span><strong>{loading ? '–' : overdueTasks.length}</strong><small>Aufmerksamkeit</small></div>
        </Link>
        <Link to="/projects" className="today-hero-card metric-violet">
          <span className="metric-icon"><Icon name="projects" size={18} /></span>
          <div><span>Projekte</span><strong>{loading ? '–' : activeProjects.length}</strong><small>aktiv / Planung</small></div>
        </Link>
        <Link to="/business" className="today-hero-card metric-purple">
          <span className="metric-icon"><Icon name="chart" size={18} /></span>
          <div><span>Business</span><strong>{loading ? '–' : interestingBusiness.length}</strong><small>aktive Chancen</small></div>
        </Link>
        <Link to="/news" className="today-hero-card metric-cyan">
          <span className="metric-icon"><Icon name="news" size={18} /></span>
          <div><span>Aktuelles</span><strong>{loading ? '–' : (news?.items.length ?? 0)}</strong><small>kuratierte Meldungen</small></div>
        </Link>
        <Link to="/homelab" className={`today-hero-card metric-blue ${homelabIssueCount ? 'warning' : ''}`}>
          <span className="metric-icon"><Icon name="homelab" size={18} /></span>
          <div><span>Homelab</span><strong>{loading ? '–' : homelabIssueCount}</strong><small>{homelabIssueCount ? 'Auffälligkeiten' : 'alles ruhig'}</small></div>
        </Link>
      </section>

      <div className="dashboard-status-strip">
        <Link to="/tasks?scope=doing"><Icon name="activity" size={14} /> {doingTasks.length} in Arbeit</Link>
        <Link to="/reminders"><Icon name="reminders" size={14} /> {reminders.length} Reminder</Link>
        <Link to="/ideas/inbox"><Icon name="inbox" size={14} /> {inboxCount} Inbox</Link>
        <Link to="/homelab"><Icon name="homelab" size={14} /> {homelab?.proxmox.connected ? `${homelabIssueCount} Homelab-Hinweise` : 'Homelab einrichten'}</Link>
      </div>

      <div className="dashboard-two-column dashboard-primary-grid-v011">
        <section className="dashboard-section dashboard-calendar-section">
          <div className="dashboard-section-head">
            <div><span className="eyebrow neon-eyebrow">KALENDER</span><h2>Heute im Zeitplan</h2></div>
            <Link to="/calendar">Tagesplanung öffnen →</Link>
          </div>
          <div className="dashboard-calendar-list">
            {(calendarDay?.events ?? []).slice(0, 5).map((event) => (
              <Link key={event.id} to="/calendar" className="dashboard-calendar-row">
                <span>{event.all_day ? 'Tag' : new Intl.DateTimeFormat('de-DE', { hour: '2-digit', minute: '2-digit' }).format(new Date(event.start_at))}</span>
                <div><strong>{event.title}</strong><small>{event.location || event.project_title || (event.source === 'planner' ? 'KI-Fokusblock' : 'Termin')}</small></div>
              </Link>
            ))}
            {!loading && !(calendarDay?.events.length) && <div className="dashboard-empty">Heute stehen noch keine festen Termine im Kalender.</div>}
          </div>
        </section>

        <section className="dashboard-section dashboard-focus-section">
          <div className="dashboard-section-head">
            <div><span className="eyebrow neon-eyebrow">FOKUS</span><h2>Nächste Aufgaben</h2></div>
            <Link to="/tasks">Alle →</Link>
          </div>
          <div className="dashboard-task-list">
            {nextTasks.map((task) => (
              <Link key={task.id} to={`/tasks?task=${task.id}`} className="dashboard-task-row">
                <span className={`task-priority-dot ${task.priority}`} />
                <div><strong>{task.title}</strong><small>{task.project_title} · {formatDue(task.due_date)}</small></div>
                <span>{task.status === 'doing' ? '▶' : '○'}</span>
              </Link>
            ))}
            {!loading && nextTasks.length === 0 && <div className="dashboard-empty">Keine offenen Aufgaben.</div>}
          </div>
        </section>
      </div>

      <div className="dashboard-two-column">
        <section className="dashboard-section">
          <div className="dashboard-section-head">
            <div><span className="eyebrow neon-eyebrow">ZEIT</span><h2>Nächste Erinnerungen</h2></div>
            <Link to="/reminders">Alle →</Link>
          </div>
          <div className="dashboard-reminder-list">
            {upcomingReminders.map((reminder) => (
              <Link key={reminder.id} to="/reminders" className="dashboard-reminder-row">
                <span><Icon name="reminders" size={17} /></span>
                <div><strong>{reminder.title}</strong><small>{formatReminder(reminder.due_at)}</small></div>
              </Link>
            ))}
            {!loading && upcomingReminders.length === 0 && <div className="dashboard-empty">Keine aktiven Erinnerungen.</div>}
          </div>
        </section>

        <section className="dashboard-section dashboard-assistant-panel-v011">
          <div className="dashboard-section-head">
            <div><span className="eyebrow neon-eyebrow">ASSISTENT</span><h2>Tagesrückblick</h2></div>
            <button type="button" className="secondary" disabled={loadingRecap} onClick={() => void handleRecap()}>
              {loadingRecap ? 'Assistant denkt ...' : 'Zusammenfassen'}
            </button>
          </div>
          {recap ? (
            <div className="daily-recap-card">
              <div className="daily-recap-metrics"><span>{recap.new_ideas} neue Ideen</span><span>{recap.changed_ideas} bearbeitet</span><span>{recap.active_projects} Projekte aktiv</span></div>
              <p>{recap.content}</p>
            </div>
          ) : (
            <Link to="/assistant" className="assistant-preview assistant-preview-v011">
              <RobotMark compact />
              <div><strong>Dein Assistant ist bereit.</strong><p>Lass den Tag einordnen oder frag direkt, worauf du dich als Nächstes konzentrieren solltest.</p></div>
            </Link>
          )}
        </section>
      </div>

      <section className="dashboard-section">
        <div className="dashboard-section-head">
          <div><span className="eyebrow neon-eyebrow">AKTUELLES</span><h2>News & Daily Brief</h2></div>
          <Link to="/news">Aktuelles öffnen →</Link>
        </div>
        <div className="dashboard-two-column">
          <Link to="/news" className="dashboard-news-card">
            <span className="dashboard-card-icon"><Icon name="news" size={18} /></span>
            <strong>Wichtigste Meldungen</strong>
            <p>{news ? [...news.items].sort((a, b) => b.personal_relevance_score - a.personal_relevance_score || b.importance_score - a.importance_score).slice(0, 3).map((item) => item.headline).join(' · ') : 'Noch kein aktueller News-Lauf. Im Bereich Aktuelles kannst du ihn starten.'}</p>
          </Link>
          <Link to="/news" className="dashboard-news-card">
            <span className="dashboard-card-icon"><Icon name="sparkle" size={18} /></span>
            <strong>Daily Brief</strong>
            <p>{dailyBrief ? dailyBrief.content.slice(0, 360) + (dailyBrief.content.length > 360 ? ' …' : '') : 'Noch kein Daily Brief erstellt. Er verbindet News mit deinem heutigen Arbeitsstand.'}</p>
          </Link>
        </div>
      </section>

      <section className="dashboard-section">
        <div className="dashboard-section-head">
          <div><span className="eyebrow neon-eyebrow">PROJEKTE</span><h2>Weitermachen</h2></div>
          <Link to="/projects">Alle →</Link>
        </div>
        <div className="dashboard-projects">
          {recentProjects.map((project) => (
            <Link key={project.id} to={`/projects/${project.id}`} className="dashboard-project-card">
              <div className="project-card-topline"><strong>{project.title}</strong><span>{project.progress_percent}%</span></div>
              <div className="mini-progress"><span style={{ width: `${project.progress_percent}%` }} /></div>
              <small>{project.task_done}/{project.task_total} Aufgaben · {project.milestone_done}/{project.milestone_total} Meilensteine</small>
            </Link>
          ))}
          {!loading && recentProjects.length === 0 && <div className="dashboard-empty">Noch kein aktives Projekt.</div>}
        </div>
      </section>

      <section className="dashboard-section">
        <div className="dashboard-section-head">
          <div><span className="eyebrow neon-eyebrow">BUSINESS</span><h2>Stärkste Chancen</h2></div>
          <Link to="/business">Business Assistant →</Link>
        </div>
        <div className="dashboard-business-grid">
          {topBusiness.map((item) => (
            <Link key={item.id} to={`/business/${item.id}`} className="dashboard-business-card">
              <div className="dashboard-business-topline"><span>{item.source === 'radar' ? 'Radar' : 'KI-Idee'}</span><strong>{item.total_score}/10</strong></div>
              <h3>{item.title}</h3><p>{item.tagline}</p>
              <small>{item.recommendation === 'pursue' ? 'Verfolgen' : item.recommendation === 'watch' ? 'Beobachten' : 'Eher nicht'}</small>
            </Link>
          ))}
          {!loading && topBusiness.length === 0 && <div className="dashboard-empty">Noch keine Businesschancen bewertet.</div>}
        </div>
      </section>

      <section className="dashboard-section compact-dashboard-ideas">
        <div className="dashboard-section-head">
          <div><span className="eyebrow neon-eyebrow">IDEEN</span><h2>Zuletzt</h2></div>
          <Link to="/ideas">Alle →</Link>
        </div>
        <div className="recent-ideas">
          {recentIdeas.map((idea) => (
            <Link key={idea.id} to={`/ideas/${idea.id}`} className="recent-idea">
              <div><strong>{idea.title}</strong><p>{idea.original_text}</p></div><span>#{idea.id} →</span>
            </Link>
          ))}
        </div>
      </section>
    </div>
  )
}
