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
  getProjects,
} from '../projectApi'

import {
  createGlobalTask,
  deleteGlobalTask,
  getTasks,
  updateGlobalTask,
} from '../taskApi'

import type {
  TaskScope,
} from '../taskApi'

import type {
  GlobalTask,
  Project,
  ProjectTaskPriority,
  ProjectTaskStatus,
} from '../types'


type ViewMode = 'list' | 'board'

const SCOPES: { value: TaskScope; label: string }[] = [
  { value: 'open', label: 'Offen' },
  { value: 'today', label: 'Heute' },
  { value: 'overdue', label: 'Überfällig' },
  { value: 'week', label: '7 Tage' },
  { value: 'doing', label: 'In Arbeit' },
  { value: 'done', label: 'Erledigt' },
  { value: 'archived', label: 'Archiv' },
  { value: 'all', label: 'Alle' },
]

const PRIORITIES: { value: ProjectTaskPriority; label: string }[] = [
  { value: 'low', label: 'Niedrig' },
  { value: 'normal', label: 'Normal' },
  { value: 'high', label: 'Hoch' },
]

const STATUS_LABELS: Record<ProjectTaskStatus, string> = {
  todo: 'Offen',
  doing: 'In Arbeit',
  done: 'Erledigt',
  archived: 'Archiviert',
}

function toDatePayload(value: string): string | null {
  if (!value) return null
  return new Date(`${value}T12:00:00`).toISOString()
}

function dateInput(value: string | null): string {
  if (!value) return ''
  const date = new Date(value)
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

function formatDate(value: string | null): string {
  if (!value) return 'Ohne Termin'
  return new Intl.DateTimeFormat('de-DE', {
    dateStyle: 'medium',
  }).format(new Date(value))
}

function isOverdue(task: GlobalTask): boolean {
  return Boolean(
    task.due_date
    && task.status !== 'done'
    && task.status !== 'archived'
    && new Date(task.due_date).getTime() < Date.now(),
  )
}

export default function TasksPage() {
  const [searchParams, setSearchParams] = useSearchParams()

  const initialScope = (searchParams.get('scope') as TaskScope | null)
    ?? 'open'

  const [scope, setScope] = useState<TaskScope>(initialScope)
  const [view, setView] = useState<ViewMode>('list')
  const [tasks, setTasks] = useState<GlobalTask[]>([])
  const [allTasks, setAllTasks] = useState<GlobalTask[]>([])
  const [projects, setProjects] = useState<Project[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  const [newTitle, setNewTitle] = useState('')
  const [newProjectId, setNewProjectId] = useState('')
  const [newPriority, setNewPriority] =
    useState<ProjectTaskPriority>('normal')
  const [newDueDate, setNewDueDate] = useState('')
  const [creating, setCreating] = useState(false)

  const [selectedId, setSelectedId] = useState<number | null>(() => {
    const value = Number(searchParams.get('task'))
    return Number.isInteger(value) && value > 0 ? value : null
  })
  const [editTitle, setEditTitle] = useState('')
  const [editDescription, setEditDescription] = useState('')
  const [editPriority, setEditPriority] =
    useState<ProjectTaskPriority>('normal')
  const [editStatus, setEditStatus] =
    useState<ProjectTaskStatus>('todo')
  const [editDueDate, setEditDueDate] = useState('')
  const [saving, setSaving] = useState(false)

  const selected = allTasks.find((task) => task.id === selectedId) ?? null

  const counts = useMemo(() => ({
    open: allTasks.filter((task) => task.status !== 'done' && task.status !== 'archived').length,
    doing: allTasks.filter((task) => task.status === 'doing').length,
    done: allTasks.filter((task) => task.status === 'done').length,
    overdue: allTasks.filter(isOverdue).length,
    archived: allTasks.filter((task) => task.status === 'archived').length,
  }), [allTasks])

  async function load(nextScope: TaskScope = scope) {
    setLoading(true)
    setError(null)
    try {
      const [taskData, allTaskData, projectData] = await Promise.all([
        getTasks(nextScope),
        getTasks('all'),
        getProjects(),
      ])
      setTasks(taskData)
      setAllTasks(allTaskData)
      setProjects(projectData.filter(
        (project) => project.status !== 'archived',
      ))

      const requestedTask = Number(searchParams.get('task'))
      if (
        Number.isInteger(requestedTask)
        && requestedTask > 0
        && !allTaskData.some((task) => task.id === requestedTask)
      ) {
        setSelectedId(null)
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Aufgaben konnten nicht geladen werden.',
      )
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void load(initialScope)
    // Initial load only; scope changes are handled explicitly.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    if (!selected) return
    setEditTitle(selected.title)
    setEditDescription(selected.description ?? '')
    setEditPriority(selected.priority)
    setEditStatus(selected.status)
    setEditDueDate(dateInput(selected.due_date))
  }, [selected])

  async function changeScope(nextScope: TaskScope) {
    setScope(nextScope)
    const params = new URLSearchParams(searchParams)
    params.set('scope', nextScope)
    setSearchParams(params, { replace: true })
    await load(nextScope)
  }

  async function handleCreate(event: FormEvent) {
    event.preventDefault()
    if (!newTitle.trim() || !newProjectId || creating) return

    setCreating(true)
    setError(null)
    try {
      const created = await createGlobalTask({
        project_id: Number(newProjectId),
        title: newTitle.trim(),
        priority: newPriority,
        due_date: toDatePayload(newDueDate),
      })
      setNewTitle('')
      setNewDueDate('')
      setNewPriority('normal')
      setNotice('Aufgabe angelegt.')
      setAllTasks((current) => [created, ...current])
      if (scope === 'open' || scope === 'all') {
        setTasks((current) => [created, ...current])
      } else {
        await load(scope)
      }
      openTask(created.id)
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Aufgabe konnte nicht erstellt werden.',
      )
    } finally {
      setCreating(false)
    }
  }

  function openTask(taskId: number) {
    setSelectedId(taskId)
    const params = new URLSearchParams(searchParams)
    params.set('task', String(taskId))
    params.set('scope', scope)
    setSearchParams(params, { replace: true })
  }

  function closeTask() {
    setSelectedId(null)
    const params = new URLSearchParams(searchParams)
    params.delete('task')
    setSearchParams(params, { replace: true })
  }

  async function patchTask(
    taskId: number,
    update: Parameters<typeof updateGlobalTask>[1],
  ) {
    try {
      const updated = await updateGlobalTask(taskId, update)
      setTasks((current) => current.map(
        (task) => task.id === taskId ? updated : task,
      ))
      setAllTasks((current) => current.map(
        (task) => task.id === taskId ? updated : task,
      ))
      if (scope !== 'all') {
        await load(scope)
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Aufgabe konnte nicht geändert werden.',
      )
    }
  }

  async function handleSave() {
    if (!selected || !editTitle.trim() || saving) return
    setSaving(true)
    setError(null)
    try {
      const updated = await updateGlobalTask(selected.id, {
        title: editTitle.trim(),
        description: editDescription.trim() || null,
        priority: editPriority,
        status: editStatus,
        due_date: toDatePayload(editDueDate),
      })
      setTasks((current) => current.map(
        (task) => task.id === selected.id ? updated : task,
      ))
      setAllTasks((current) => current.map(
        (task) => task.id === selected.id ? updated : task,
      ))
      setNotice('Aufgabe gespeichert.')
      if (scope !== 'all') await load(scope)
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Aufgabe konnte nicht gespeichert werden.',
      )
    } finally {
      setSaving(false)
    }
  }

  async function handleDelete(taskId: number) {
    if (!window.confirm('Aufgabe wirklich löschen?')) return
    try {
      await deleteGlobalTask(taskId)
      setTasks((current) => current.filter((task) => task.id !== taskId))
      setAllTasks((current) => current.filter((task) => task.id !== taskId))
      if (selectedId === taskId) closeTask()
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Aufgabe konnte nicht gelöscht werden.',
      )
    }
  }

  function TaskCard({ task }: { task: GlobalTask }) {
    return (
      <article
        className={`global-task-card ${task.status} ${isOverdue(task) ? 'overdue' : ''}`}
        onClick={() => openTask(task.id)}
      >
        <button
          type="button"
          className="task-check"
          onClick={(event) => {
            event.stopPropagation()
            void patchTask(task.id, {
              status: task.status === 'done' ? 'todo' : 'done',
            })
          }}
        >
          {task.status === 'done' ? '✓' : '○'}
        </button>
        <div className="global-task-main">
          <strong>{task.title}</strong>
          <div className="task-meta">
            <Link
              to={`/projects/${task.project_id}`}
              onClick={(event) => event.stopPropagation()}
            >
              {task.project_title}
            </Link>
            <span className={`priority ${task.priority}`}>
              {task.priority === 'high'
                ? 'Hoch'
                : task.priority === 'low'
                  ? 'Niedrig'
                  : 'Normal'}
            </span>
            <span className={isOverdue(task) ? 'overdue-text' : ''}>
              📅 {formatDate(task.due_date)}
            </span>
          </div>
        </div>
        <select
          value={task.status}
          onClick={(event) => event.stopPropagation()}
          onChange={(event) => {
            event.stopPropagation()
            void patchTask(task.id, {
              status: event.target.value as ProjectTaskStatus,
            })
          }}
        >
          <option value="todo">Offen</option>
          <option value="doing">In Arbeit</option>
          <option value="done">Erledigt</option>
          <option value="archived">Archiviert</option>
        </select>
      </article>
    )
  }

  const boardGroups: { status: ProjectTaskStatus; title: string }[] = [
    { status: 'todo', title: 'Offen' },
    { status: 'doing', title: 'In Arbeit' },
    { status: 'done', title: 'Erledigt' },
  ]

  return (
    <div className="daily-page tasks-page">
      <div className="page-heading">
        <div>
          <span className="eyebrow">DAILY ASSISTANT</span>
          <h1>Aufgaben</h1>
          <p>Alle Projekte in einer Arbeitsansicht statt einzeln durchsuchen.</p>
        </div>
        <div className="view-switch">
          <button
            type="button"
            className={view === 'list' ? 'active' : ''}
            onClick={() => setView('list')}
          >
            Liste
          </button>
          <button
            type="button"
            className={view === 'board' ? 'active' : ''}
            onClick={() => setView('board')}
          >
            Board
          </button>
        </div>
      </div>

      {(error || notice) && (
        <div className={error ? 'banner error' : 'banner notice'}>
          {error ?? notice}
        </div>
      )}

      <div className="daily-summary-grid">
        <button onClick={() => void changeScope('open')}>
          <span>Offen</span><strong>{counts.open}</strong>
        </button>
        <button onClick={() => void changeScope('doing')}>
          <span>In Arbeit</span><strong>{counts.doing}</strong>
        </button>
        <button onClick={() => void changeScope('overdue')}>
          <span>Überfällig</span><strong>{counts.overdue}</strong>
        </button>
        <button onClick={() => void changeScope('done')}>
          <span>Erledigt</span><strong>{counts.done}</strong>
        </button>
        <button onClick={() => void changeScope('archived')}>
          <span>Archiv</span><strong>{counts.archived}</strong>
        </button>
      </div>

      <form className="global-task-create" onSubmit={handleCreate}>
        <input
          value={newTitle}
          onChange={(event) => setNewTitle(event.target.value)}
          placeholder="Neue Aufgabe ..."
        />
        <select
          value={newProjectId}
          onChange={(event) => setNewProjectId(event.target.value)}
        >
          <option value="">Projekt auswählen</option>
          {projects.map((project) => (
            <option key={project.id} value={project.id}>
              {project.title}
            </option>
          ))}
        </select>
        <select
          value={newPriority}
          onChange={(event) =>
            setNewPriority(event.target.value as ProjectTaskPriority)
          }
        >
          {PRIORITIES.map((item) => (
            <option key={item.value} value={item.value}>{item.label}</option>
          ))}
        </select>
        <input
          type="date"
          value={newDueDate}
          onChange={(event) => setNewDueDate(event.target.value)}
        />
        <button
          className="primary"
          disabled={creating || !newTitle.trim() || !newProjectId}
        >
          {creating ? '...' : '+ Aufgabe'}
        </button>
      </form>

      <div className="task-scope-tabs">
        {SCOPES.map((item) => (
          <button
            key={item.value}
            type="button"
            className={scope === item.value ? 'active' : ''}
            onClick={() => void changeScope(item.value)}
          >
            {item.label}
          </button>
        ))}
      </div>

      {loading ? (
        <div className="work-empty">Lade Aufgaben ...</div>
      ) : view === 'list' ? (
        <div className="global-task-list">
          {tasks.map((task) => <TaskCard key={task.id} task={task} />)}
          {tasks.length === 0 && (
            <div className="work-empty">Keine Aufgaben in dieser Ansicht.</div>
          )}
        </div>
      ) : (
        <div className="task-board">
          {boardGroups.map((group) => {
            const groupTasks = allTasks.filter(
              (task) => task.status === group.status,
            )
            return (
              <section key={group.status} className="task-board-column">
                <div className="task-board-head">
                  <strong>{group.title}</strong>
                  <span>{groupTasks.length}</span>
                </div>
                <div className="task-board-cards">
                  {groupTasks.map((task) => (
                    <TaskCard key={task.id} task={task} />
                  ))}
                  {groupTasks.length === 0 && (
                    <div className="board-empty">Leer</div>
                  )}
                </div>
              </section>
            )
          })}
        </div>
      )}

      {selected && (
        <div className="task-drawer-backdrop" onClick={closeTask}>
          <aside
            className="task-drawer"
            onClick={(event) => event.stopPropagation()}
          >
            <div className="task-drawer-head">
              <div>
                <span className="eyebrow">AUFGABE #{selected.id}</span>
                <strong>{selected.project_title}</strong>
              </div>
              <button className="secondary" onClick={closeTask}>×</button>
            </div>

            <label>
              <span>Titel</span>
              <input
                value={editTitle}
                onChange={(event) => setEditTitle(event.target.value)}
              />
            </label>
            <label>
              <span>Beschreibung / Notizen</span>
              <textarea
                rows={7}
                value={editDescription}
                onChange={(event) => setEditDescription(event.target.value)}
                placeholder="Details, Kontext, Links ..."
              />
            </label>
            <div className="task-drawer-grid">
              <label>
                <span>Status</span>
                <select
                  value={editStatus}
                  onChange={(event) =>
                    setEditStatus(event.target.value as ProjectTaskStatus)
                  }
                >
                  {Object.entries(STATUS_LABELS).map(([value, label]) => (
                    <option key={value} value={value}>{label}</option>
                  ))}
                </select>
              </label>
              <label>
                <span>Priorität</span>
                <select
                  value={editPriority}
                  onChange={(event) =>
                    setEditPriority(event.target.value as ProjectTaskPriority)
                  }
                >
                  {PRIORITIES.map((item) => (
                    <option key={item.value} value={item.value}>{item.label}</option>
                  ))}
                </select>
              </label>
            </div>
            <label>
              <span>Fällig</span>
              <input
                type="date"
                value={editDueDate}
                onChange={(event) => setEditDueDate(event.target.value)}
              />
            </label>

            <div className="task-drawer-actions">
              <button
                className="primary"
                disabled={saving || !editTitle.trim()}
                onClick={() => void handleSave()}
              >
                {saving ? 'Speichere ...' : 'Speichern'}
              </button>
              <Link
                className="secondary button-link"
                to={`/reminders?task=${selected.id}`}
              >
                ⏰ Erinnern
              </Link>
              <Link
                className="secondary button-link"
                to={`/projects/${selected.project_id}`}
              >
                Projekt öffnen
              </Link>
              <button
                className="secondary"
                onClick={() => void patchTask(selected.id, {
                  status: selected.status === 'done' ? 'todo' : 'done',
                })}
              >
                {selected.status === 'done' ? '↩ Wieder öffnen' : '✓ Erledigt'}
              </button>
              <button
                className="secondary"
                onClick={() => void patchTask(selected.id, {
                  status: selected.status === 'archived' ? 'todo' : 'archived',
                })}
              >
                {selected.status === 'archived' ? '↩ Wiederherstellen' : '📦 Archivieren'}
              </button>
              <button
                className="danger"
                onClick={() => void handleDelete(selected.id)}
              >
                🗑 Löschen
              </button>
            </div>
          </aside>
        </div>
      )}
    </div>
  )
}
