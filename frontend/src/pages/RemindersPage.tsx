import {
  useEffect,
  useMemo,
  useState,
} from 'react'

import type {
  FormEvent,
} from 'react'

import {
  Link,
  useSearchParams,
} from 'react-router'

import {
  getIdeas,
} from '../api'

import {
  getProjects,
} from '../projectApi'

import {
  createReminder,
  deleteReminder,
  getReminders,
  updateReminder,
} from '../reminderApi'

import {
  getTasks,
} from '../taskApi'

import type {
  GlobalTask,
  Idea,
  Project,
  Reminder,
  ReminderRepeat,
} from '../types'


function localDateTimeInput(date: Date): string {
  const pad = (value: number) => String(value).padStart(2, '0')
  return [
    date.getFullYear(),
    '-',
    pad(date.getMonth() + 1),
    '-',
    pad(date.getDate()),
    'T',
    pad(date.getHours()),
    ':',
    pad(date.getMinutes()),
  ].join('')
}

function formatDateTime(value: string): string {
  return new Intl.DateTimeFormat('de-DE', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(new Date(value))
}

function repeatLabel(value: ReminderRepeat | null): string {
  if (value === 'daily') return 'täglich'
  if (value === 'weekly') return 'wöchentlich'
  if (value === 'monthly') return 'monatlich'
  return 'einmalig'
}

export default function RemindersPage() {
  const [searchParams] = useSearchParams()
  const taskParam = Number(searchParams.get('task'))

  const [reminders, setReminders] = useState<Reminder[]>([])
  const [tasks, setTasks] = useState<GlobalTask[]>([])
  const [projects, setProjects] = useState<Project[]>([])
  const [ideas, setIdeas] = useState<Idea[]>([])
  const [includeDone, setIncludeDone] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  const [title, setTitle] = useState('')
  const [message, setMessage] = useState('')
  const [dueAt, setDueAt] = useState(
    localDateTimeInput(new Date(Date.now() + 60 * 60 * 1000)),
  )
  const [repeatRule, setRepeatRule] = useState<ReminderRepeat | ''>('')
  const [linkType, setLinkType] = useState<'free' | 'task' | 'project' | 'idea'>(
    Number.isInteger(taskParam) && taskParam > 0 ? 'task' : 'free',
  )
  const [linkId, setLinkId] = useState(
    Number.isInteger(taskParam) && taskParam > 0 ? String(taskParam) : '',
  )
  const [creating, setCreating] = useState(false)

  const linkedTask = useMemo(
    () => tasks.find((task) => task.id === Number(linkId)),
    [tasks, linkId],
  )

  async function load(nextIncludeDone = includeDone) {
    setLoading(true)
    try {
      const [reminderData, taskData, projectData, ideaData] = await Promise.all([
        getReminders(nextIncludeDone),
        getTasks('all'),
        getProjects(),
        getIdeas(),
      ])
      setReminders(reminderData)
      setTasks(taskData)
      setProjects(projectData.filter((project) => project.status !== 'archived'))
      setIdeas(ideaData.filter((idea) => idea.status !== 'archived'))

      if (
        Number.isInteger(taskParam)
        && taskParam > 0
        && !title
      ) {
        const task = taskData.find((item) => item.id === taskParam)
        if (task) {
          setTitle(task.title)
          setMessage(`Aufgabe im Projekt ${task.project_title}`)
        }
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Erinnerungen konnten nicht geladen werden.',
      )
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void load(false)
    // Initial load only.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  async function handleCreate(event: FormEvent) {
    event.preventDefault()
    if (!title.trim() || !dueAt || creating) return

    setCreating(true)
    setError(null)
    try {
      const numericId = linkId ? Number(linkId) : null
      await createReminder({
        title: title.trim(),
        message: message.trim() || null,
        due_at: new Date(dueAt).toISOString(),
        repeat_rule: repeatRule || null,
        task_id: linkType === 'task' ? numericId : null,
        project_id: linkType === 'project' ? numericId : (
          linkType === 'task' ? linkedTask?.project_id ?? null : null
        ),
        idea_id: linkType === 'idea' ? numericId : null,
      })
      setTitle('')
      setMessage('')
      setLinkType('free')
      setLinkId('')
      setRepeatRule('')
      setDueAt(localDateTimeInput(new Date(Date.now() + 60 * 60 * 1000)))
      setNotice('Erinnerung angelegt.')
      await load(includeDone)
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Erinnerung konnte nicht erstellt werden.',
      )
    } finally {
      setCreating(false)
    }
  }

  async function markDone(reminder: Reminder) {
    try {
      await updateReminder(reminder.id, { status: 'done' })
      await load(includeDone)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Erinnerung konnte nicht geändert werden.')
    }
  }

  async function archiveReminder(reminder: Reminder) {
    try {
      await updateReminder(reminder.id, {
        status: reminder.status === 'archived' ? 'pending' : 'archived',
      })
      await load(includeDone)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Erinnerung konnte nicht archiviert werden.')
    }
  }

  async function handleDelete(reminderId: number) {
    if (!window.confirm('Erinnerung wirklich endgültig löschen?')) return
    try {
      await deleteReminder(reminderId)
      await load(includeDone)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Erinnerung konnte nicht gelöscht werden.')
    }
  }

  function linkedLabel(reminder: Reminder): string | null {
    if (reminder.task_id) {
      const task = tasks.find((item) => item.id === reminder.task_id)
      return task ? `Aufgabe: ${task.title}` : `Aufgabe #${reminder.task_id}`
    }
    if (reminder.project_id) {
      const project = projects.find((item) => item.id === reminder.project_id)
      return project ? `Projekt: ${project.title}` : `Projekt #${reminder.project_id}`
    }
    if (reminder.idea_id) {
      const idea = ideas.find((item) => item.id === reminder.idea_id)
      return idea ? `Idee: ${idea.title}` : `Idee #${reminder.idea_id}`
    }
    return null
  }

  const overdue = reminders.filter(
    (reminder) => reminder.status === 'pending'
      && new Date(reminder.due_at).getTime() < Date.now(),
  ).length

  return (
    <div className="daily-page reminders-page">
      <div className="page-heading">
        <div>
          <span className="eyebrow">ZEIT</span>
          <h1>Erinnerungen</h1>
          <p>Web-Übersicht hier, aktive Zustellung über Telegram.</p>
        </div>
        <label className="history-toggle">
          <input
            type="checkbox"
            checked={includeDone}
            onChange={(event) => {
              const next = event.target.checked
              setIncludeDone(next)
              void load(next)
            }}
          />
          Verlauf & Archiv anzeigen
        </label>
      </div>

      {(error || notice) && (
        <div className={error ? 'banner error' : 'banner notice'}>
          {error ?? notice}
        </div>
      )}

      <div className="reminder-summary">
        <div><span>Aktiv</span><strong>{reminders.filter((r) => r.status === 'pending').length}</strong></div>
        <div><span>Überfällig</span><strong>{overdue}</strong></div>
        <div><span>Wiederkehrend</span><strong>{reminders.filter((r) => r.status === 'pending' && r.repeat_rule).length}</strong></div>
      </div>

      <form className="reminder-create-card" onSubmit={handleCreate}>
        <div className="section-title-row">
          <div><span className="eyebrow">NEU</span><h2>Erinnerung anlegen</h2></div>
        </div>
        <div className="reminder-form-grid">
          <label className="wide">
            <span>Titel</span>
            <input value={title} onChange={(event) => setTitle(event.target.value)} placeholder="Woran soll ich dich erinnern?" />
          </label>
          <label>
            <span>Zeitpunkt</span>
            <input type="datetime-local" value={dueAt} onChange={(event) => setDueAt(event.target.value)} />
          </label>
          <label>
            <span>Wiederholen</span>
            <select value={repeatRule} onChange={(event) => setRepeatRule(event.target.value as ReminderRepeat | '')}>
              <option value="">Einmalig</option>
              <option value="daily">Täglich</option>
              <option value="weekly">Wöchentlich</option>
              <option value="monthly">Monatlich</option>
            </select>
          </label>
          <label>
            <span>Verknüpfen mit</span>
            <select
              value={linkType}
              onChange={(event) => {
                setLinkType(event.target.value as typeof linkType)
                setLinkId('')
              }}
            >
              <option value="free">Frei</option>
              <option value="task">Aufgabe</option>
              <option value="project">Projekt</option>
              <option value="idea">Idee</option>
            </select>
          </label>
          {linkType !== 'free' && (
            <label>
              <span>Eintrag</span>
              <select value={linkId} onChange={(event) => setLinkId(event.target.value)}>
                <option value="">Auswählen ...</option>
                {linkType === 'task' && tasks.map((task) => (
                  <option key={task.id} value={task.id}>{task.project_title} · {task.title}</option>
                ))}
                {linkType === 'project' && projects.map((project) => (
                  <option key={project.id} value={project.id}>{project.title}</option>
                ))}
                {linkType === 'idea' && ideas.map((idea) => (
                  <option key={idea.id} value={idea.id}>#{idea.id} {idea.title}</option>
                ))}
              </select>
            </label>
          )}
          <label className="wide">
            <span>Zusatztext</span>
            <textarea rows={3} value={message} onChange={(event) => setMessage(event.target.value)} placeholder="Optionaler Kontext ..." />
          </label>
        </div>
        <button className="primary" disabled={creating || !title.trim() || !dueAt}>
          {creating ? 'Speichere ...' : '⏰ Erinnerung speichern'}
        </button>
      </form>

      <section className="reminder-list-section">
        <div className="section-title-row">
          <div><span className="eyebrow">ZEITPLAN</span><h2>Erinnerungen</h2></div>
        </div>
        {loading ? (
          <div className="work-empty">Lade Erinnerungen ...</div>
        ) : (
          <div className="reminder-list">
            {reminders.map((reminder) => {
              const isLate = reminder.status === 'pending'
                && new Date(reminder.due_at).getTime() < Date.now()
              return (
                <article key={reminder.id} className={`reminder-card ${reminder.status} ${isLate ? 'overdue' : ''}`}>
                  <div className="reminder-time">
                    <strong>{formatDateTime(reminder.due_at)}</strong>
                    <span>{repeatLabel(reminder.repeat_rule)}</span>
                  </div>
                  <div className="reminder-main">
                    <strong>{reminder.title}</strong>
                    {reminder.message && <p>{reminder.message}</p>}
                    {linkedLabel(reminder) && <small>{linkedLabel(reminder)}</small>}
                  </div>
                  <div className="reminder-actions">
                    {reminder.task_id && <Link to={`/tasks?task=${reminder.task_id}`}>Öffnen</Link>}
                    {reminder.status === 'pending' && (
                      <button className="secondary" onClick={() => void markDone(reminder)}>✓ Erledigt</button>
                    )}
                    {reminder.status === 'done' && (
                      <button className="secondary" onClick={() => void updateReminder(reminder.id, { status: 'pending' }).then(() => load(includeDone))}>↩ Wieder öffnen</button>
                    )}
                    <button className="secondary" onClick={() => void archiveReminder(reminder)}>
                      {reminder.status === 'archived' ? '↩ Wiederherstellen' : '📦 Archivieren'}
                    </button>
                    <button className="task-delete" onClick={() => void handleDelete(reminder.id)} title="Endgültig löschen">×</button>
                  </div>
                </article>
              )
            })}
            {reminders.length === 0 && <div className="work-empty">Keine Erinnerungen.</div>}
          </div>
        )}
      </section>
    </div>
  )
}
