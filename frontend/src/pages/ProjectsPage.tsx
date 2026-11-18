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

import {
  getIdeas,
} from '../api'

import ResearchPanel from '../components/ResearchPanel'

import { getProjectDocuments } from '../documentApi'

import {
  addIdeaToProject,
  createProject,
  createProjectMilestone,
  createProjectTask,
  deleteProject,
  deleteProjectMilestone,
  deleteProjectTask,
  getProject,
  getProjectMessages,
  getProjectMilestones,
  getProjects,
  getProjectTasks,
  removeIdeaFromProject,
  sendProjectMessage,
  updateProject,
  updateProjectMilestone,
  updateProjectTask,
} from '../projectApi'

import {
  getProjectResearch,
  runProjectResearch,
} from '../researchApi'

import {
  createNote,
  createProjectDecision,
  deleteNote,
  deleteProjectDecision,
  getNotes,
  getProjectDecisions,
} from '../noteApi'

import type {
  Idea,
  Note,
  Project,
  ProjectDecision,
  ProjectMessage,
  ProjectMilestone,
  ProjectStatus,
  ProjectTask,
  ProjectTaskPriority,
  ProjectTaskStatus,
  ResearchMode,
  ResearchRun,
  KnowledgeDocument,
} from '../types'


const PROJECT_STATUSES: {
  value: ProjectStatus
  label: string
}[] = [
  { value: 'planning', label: 'Planung' },
  { value: 'active', label: 'Aktiv' },
  { value: 'paused', label: 'Pausiert' },
  { value: 'done', label: 'Erledigt' },
  { value: 'archived', label: 'Archiviert' },
]

const TASK_STATUSES: {
  value: ProjectTaskStatus
  label: string
}[] = [
  { value: 'todo', label: 'Offen' },
  { value: 'doing', label: 'In Arbeit' },
  { value: 'done', label: 'Erledigt' },
  { value: 'archived', label: 'Archiviert' },
]

const TASK_PRIORITIES: {
  value: ProjectTaskPriority
  label: string
}[] = [
  { value: 'low', label: 'Niedrig' },
  { value: 'normal', label: 'Normal' },
  { value: 'high', label: 'Hoch' },
]


type TaskFilter =
  | 'open'
  | 'all'
  | 'done'
  | 'archived'


function statusLabel(
  status: ProjectStatus,
): string {
  return (
    PROJECT_STATUSES.find(
      (item) => item.value === status,
    )?.label
    ?? status
  )
}


function formatDate(
  value: string | null,
): string {
  if (!value) {
    return 'Kein Termin'
  }

  return new Intl.DateTimeFormat(
    'de-DE',
    { dateStyle: 'medium' },
  ).format(new Date(value))
}


function toDatePayload(
  value: string,
): string | null {
  return value
    ? `${value}T12:00:00Z`
    : null
}


function priorityLabel(
  priority: ProjectTaskPriority,
): string {
  return (
    TASK_PRIORITIES.find(
      (item) => item.value === priority,
    )?.label
    ?? priority
  )
}


export default function ProjectsPage() {
  const navigate = useNavigate()
  const { projectId } = useParams()
  const chatEndRef = useRef<HTMLDivElement | null>(null)

  const [projects, setProjects] =
    useState<Project[]>([])
  const [ideas, setIdeas] =
    useState<Idea[]>([])
  const [selected, setSelected] =
    useState<Project | null>(null)

  const [tasks, setTasks] =
    useState<ProjectTask[]>([])
  const [milestones, setMilestones] =
    useState<ProjectMilestone[]>([])
  const [messages, setMessages] =
    useState<ProjectMessage[]>([])
  const [projectNotes, setProjectNotes] =
    useState<Note[]>([])
  const [decisions, setDecisions] =
    useState<ProjectDecision[]>([])
  const [projectDocuments, setProjectDocuments] =
    useState<KnowledgeDocument[]>([])

  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [goal, setGoal] = useState('')
  const [newProjectTitle, setNewProjectTitle] = useState('')
  const [addIdeaId, setAddIdeaId] = useState('')

  const [newTaskTitle, setNewTaskTitle] = useState('')
  const [newTaskPriority, setNewTaskPriority] =
    useState<ProjectTaskPriority>('normal')
  const [newTaskMilestone, setNewTaskMilestone] = useState('')
  const [newTaskDueDate, setNewTaskDueDate] = useState('')
  const [taskFilter, setTaskFilter] =
    useState<TaskFilter>('open')
  const [projectView, setProjectView] =
    useState<'active' | 'archived'>('active')

  const [newMilestoneTitle, setNewMilestoneTitle] = useState('')
  const [newMilestoneDate, setNewMilestoneDate] = useState('')

  const [newNoteTitle, setNewNoteTitle] = useState('')
  const [newNoteContent, setNewNoteContent] = useState('')
  const [newDecisionTitle, setNewDecisionTitle] = useState('')
  const [newDecisionText, setNewDecisionText] = useState('')
  const [newDecisionReason, setNewDecisionReason] = useState('')

  const [chatInput, setChatInput] = useState('')

  const [researchRuns, setResearchRuns] =
    useState<ResearchRun[]>([])
  const [researchQuery, setResearchQuery] = useState('')
  const [runningResearch, setRunningResearch] =
    useState<ResearchMode | null>(null)

  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [creating, setCreating] = useState(false)
  const [creatingTask, setCreatingTask] = useState(false)
  const [creatingMilestone, setCreatingMilestone] = useState(false)
  const [creatingNote, setCreatingNote] = useState(false)
  const [creatingDecision, setCreatingDecision] = useState(false)
  const [chatting, setChatting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)


  const ideaById = useMemo(
    () => new Map(
      ideas.map((idea) => [idea.id, idea]),
    ),
    [ideas],
  )

  const availableIdeas = useMemo(
    () => ideas.filter(
      (idea) =>
        idea.status !== 'archived'
        && !selected?.idea_ids.includes(idea.id),
    ),
    [ideas, selected],
  )

  const visibleTasks = useMemo(
    () => tasks.filter((task) => {
      if (taskFilter === 'open') {
        return task.status !== 'done' && task.status !== 'archived'
      }
      if (taskFilter === 'done') {
        return task.status === 'done'
      }
      if (taskFilter === 'archived') {
        return task.status === 'archived'
      }
      return true
    }),
    [tasks, taskFilter],
  )

  const openTasks = tasks.filter(
    (task) => task.status !== 'done' && task.status !== 'archived',
  ).length

  const visibleProjects = projects.filter((project) =>
    projectView === 'archived'
      ? project.status === 'archived'
      : project.status !== 'archived',
  )

  const milestoneById = useMemo(
    () => new Map(
      milestones.map((item) => [item.id, item]),
    ),
    [milestones],
  )


  async function refreshProjects() {
    setProjects(await getProjects())
  }


  async function refreshSelectedProject() {
    if (!selected) {
      return
    }

    const project = await getProject(selected.id)
    setSelected(project)
    await refreshProjects()
  }


  async function openProject(id: number) {
    setError(null)
    setNotice(null)
    setResearchRuns([])
    setTasks([])
    setMilestones([])
    setMessages([])
    setProjectNotes([])
    setDecisions([])
    setProjectDocuments([])

    try {
      // The project itself is the only critical request. Optional project
      // resources are loaded independently below so one transient endpoint
      // failure can no longer make an existing project look deleted.
      const project = await getProject(id)
      setSelected(project)
      setTitle(project.title)
      setDescription(project.description ?? '')
      setGoal(project.goal ?? '')
      setChatInput('')

      const results = await Promise.allSettled([
        getProjectResearch(id),
        getProjectTasks(id),
        getProjectMilestones(id),
        getProjectMessages(id),
        getNotes(id),
        getProjectDecisions(id),
        getProjectDocuments(id),
      ] as const)

      const failed: string[] = []
      const [
        researchResult,
        taskResult,
        milestoneResult,
        messageResult,
        noteResult,
        decisionResult,
        documentResult,
      ] = results

      if (researchResult.status === 'fulfilled') {
        setResearchRuns(researchResult.value)
      } else {
        failed.push('Recherche')
      }

      if (taskResult.status === 'fulfilled') {
        setTasks(taskResult.value)
      } else {
        failed.push('Aufgaben')
      }

      if (milestoneResult.status === 'fulfilled') {
        setMilestones(milestoneResult.value)
      } else {
        failed.push('Meilensteine')
      }

      if (messageResult.status === 'fulfilled') {
        setMessages(messageResult.value)
      } else {
        failed.push('Chat')
      }

      if (noteResult.status === 'fulfilled') {
        setProjectNotes(noteResult.value)
      } else {
        failed.push('Notizen')
      }

      if (decisionResult.status === 'fulfilled') {
        setDecisions(decisionResult.value)
      } else {
        failed.push('Entscheidungen')
      }

      if (documentResult.status === 'fulfilled') {
        setProjectDocuments(documentResult.value)
      } else {
        failed.push('Dokumente')
      }

      if (failed.length > 0) {
        setError(
          `Projekt wurde geladen, aber ${failed.join(', ')} konnten vorübergehend nicht geladen werden. Beim nächsten Öffnen wird es erneut versucht.`,
        )
      }
    } catch (err) {
      setSelected(null)
      setError(
        err instanceof Error
          ? err.message
          : 'Projekt konnte nicht geladen werden.',
      )
    }
  }

  useEffect(() => {
    async function load() {
      const [projectResult, ideaResult] = await Promise.allSettled([
        getProjects(),
        getIdeas(),
      ] as const)

      const failed: string[] = []
      if (projectResult.status === 'fulfilled') {
        setProjects(projectResult.value)
      } else {
        failed.push('Projekte')
      }

      if (ideaResult.status === 'fulfilled') {
        setIdeas(ideaResult.value)
      } else {
        failed.push('Ideen')
      }

      if (failed.length > 0) {
        setError(
          `${failed.join(' und ')} konnten vorübergehend nicht geladen werden.`,
        )
      }
      setLoading(false)
    }

    void load()
  }, [])

  useEffect(() => {
    if (!projectId) {
      setSelected(null)
      setResearchRuns([])
      setTasks([])
      setMilestones([])
      setMessages([])
      setProjectDocuments([])
      return
    }

    const id = Number(projectId)

    if (!Number.isInteger(id) || id < 1) {
      setError('Ungültige Projekt-ID.')
      return
    }

    void openProject(id)
  }, [projectId])


  useEffect(() => {
    chatEndRef.current?.scrollIntoView({
      behavior: 'smooth',
      block: 'nearest',
    })
  }, [messages.length])


  async function handleCreate(event: FormEvent) {
    event.preventDefault()
    const value = newProjectTitle.trim()

    if (!value || creating) {
      return
    }

    setCreating(true)
    setError(null)

    try {
      const project = await createProject(value)
      setNewProjectTitle('')
      await refreshProjects()
      navigate(`/projects/${project.id}`)
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Projekt konnte nicht erstellt werden.',
      )
    } finally {
      setCreating(false)
    }
  }


  async function handleSave() {
    if (!selected || saving) {
      return
    }

    setSaving(true)
    setError(null)
    setNotice(null)

    try {
      const updated = await updateProject(
        selected.id,
        {
          title: title.trim(),
          description: description.trim() || null,
          goal: goal.trim() || null,
        },
      )

      setSelected(updated)
      if (status === 'archived') {
        setProjectView('archived')
      } else if (selected.status === 'archived') {
        setProjectView('active')
      }
      await refreshProjects()
      setNotice('Projekt gespeichert.')
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Projekt konnte nicht gespeichert werden.',
      )
    } finally {
      setSaving(false)
    }
  }


  async function handleStatus(status: ProjectStatus) {
    if (!selected) {
      return
    }

    try {
      const updated = await updateProject(
        selected.id,
        { status },
      )
      setSelected(updated)
      if (status === 'archived') {
        setProjectView('archived')
      } else if (selected.status === 'archived') {
        setProjectView('active')
      }
      await refreshProjects()
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Status konnte nicht geändert werden.',
      )
    }
  }


  async function handleAddIdea() {
    if (!selected || !addIdeaId) {
      return
    }

    const id = Number(addIdeaId)
    if (!Number.isInteger(id)) {
      return
    }

    try {
      const updated = await addIdeaToProject(
        selected.id,
        id,
      )
      setSelected(updated)
      setAddIdeaId('')
      await refreshProjects()
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Idee konnte nicht hinzugefügt werden.',
      )
    }
  }


  async function handleRemoveIdea(ideaId: number) {
    if (!selected) {
      return
    }

    try {
      const updated = await removeIdeaFromProject(
        selected.id,
        ideaId,
      )
      setSelected(updated)
      if (status === 'archived') {
        setProjectView('archived')
      } else if (selected.status === 'archived') {
        setProjectView('active')
      }
      await refreshProjects()
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Idee konnte nicht entfernt werden.',
      )
    }
  }


  async function handleCreateTask(event: FormEvent) {
    event.preventDefault()
    if (!selected || !newTaskTitle.trim() || creatingTask) {
      return
    }

    setCreatingTask(true)
    setError(null)

    try {
      const task = await createProjectTask(
        selected.id,
        {
          title: newTaskTitle.trim(),
          priority: newTaskPriority,
          milestone_id: newTaskMilestone
            ? Number(newTaskMilestone)
            : null,
          due_date: toDatePayload(newTaskDueDate),
        },
      )

      setTasks((current) => [task, ...current])
      setNewTaskTitle('')
      setNewTaskPriority('normal')
      setNewTaskMilestone('')
      setNewTaskDueDate('')
      await refreshSelectedProject()
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Aufgabe konnte nicht erstellt werden.',
      )
    } finally {
      setCreatingTask(false)
    }
  }


  async function patchTask(
    taskId: number,
    update: Parameters<typeof updateProjectTask>[2],
  ) {
    if (!selected) {
      return
    }

    try {
      const updated = await updateProjectTask(
        selected.id,
        taskId,
        update,
      )
      setTasks((current) =>
        current.map((task) =>
          task.id === taskId ? updated : task,
        ),
      )
      await refreshSelectedProject()
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Aufgabe konnte nicht geändert werden.',
      )
    }
  }


  async function handleDeleteTask(taskId: number) {
    if (!selected) {
      return
    }

    try {
      await deleteProjectTask(selected.id, taskId)
      setTasks((current) =>
        current.filter((task) => task.id !== taskId),
      )
      await refreshSelectedProject()
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Aufgabe konnte nicht gelöscht werden.',
      )
    }
  }


  async function handleCreateMilestone(event: FormEvent) {
    event.preventDefault()
    if (
      !selected
      || !newMilestoneTitle.trim()
      || creatingMilestone
    ) {
      return
    }

    setCreatingMilestone(true)
    setError(null)

    try {
      const milestone = await createProjectMilestone(
        selected.id,
        {
          title: newMilestoneTitle.trim(),
          target_date: toDatePayload(newMilestoneDate),
        },
      )
      setMilestones((current) => [milestone, ...current])
      setNewMilestoneTitle('')
      setNewMilestoneDate('')
      await refreshSelectedProject()
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Meilenstein konnte nicht erstellt werden.',
      )
    } finally {
      setCreatingMilestone(false)
    }
  }


  async function handleMilestoneToggle(
    milestone: ProjectMilestone,
  ) {
    if (!selected) {
      return
    }

    try {
      const updated = await updateProjectMilestone(
        selected.id,
        milestone.id,
        {
          status: milestone.status === 'done'
            ? 'open'
            : 'done',
        },
      )
      setMilestones((current) =>
        current.map((item) =>
          item.id === milestone.id ? updated : item,
        ),
      )
      await refreshSelectedProject()
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Meilenstein konnte nicht geändert werden.',
      )
    }
  }


  async function handleDeleteMilestone(milestoneId: number) {
    if (!selected) {
      return
    }

    try {
      await deleteProjectMilestone(
        selected.id,
        milestoneId,
      )
      setMilestones((current) =>
        current.filter((item) => item.id !== milestoneId),
      )
      setTasks(await getProjectTasks(selected.id))
      await refreshSelectedProject()
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Meilenstein konnte nicht gelöscht werden.',
      )
    }
  }


  async function handleCreateNote(event: FormEvent) {
    event.preventDefault()
    if (!selected || !newNoteTitle.trim() || creatingNote) return

    setCreatingNote(true)
    setError(null)
    try {
      const note = await createNote({
        project_id: selected.id,
        title: newNoteTitle.trim(),
        content: newNoteContent.trim(),
      })
      setProjectNotes((current) => [note, ...current])
      setNewNoteTitle('')
      setNewNoteContent('')
      setNotice('Projektnotiz gespeichert.')
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Notiz konnte nicht gespeichert werden.',
      )
    } finally {
      setCreatingNote(false)
    }
  }


  async function handleDeleteNote(noteId: number) {
    try {
      await deleteNote(noteId)
      setProjectNotes((current) => current.filter((note) => note.id !== noteId))
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Notiz konnte nicht gelöscht werden.',
      )
    }
  }


  async function handleCreateDecision(event: FormEvent) {
    event.preventDefault()
    if (
      !selected
      || !newDecisionTitle.trim()
      || !newDecisionText.trim()
      || creatingDecision
    ) return

    setCreatingDecision(true)
    setError(null)
    try {
      const decision = await createProjectDecision(
        selected.id,
        {
          title: newDecisionTitle.trim(),
          decision: newDecisionText.trim(),
          reason: newDecisionReason.trim() || null,
        },
      )
      setDecisions((current) => [decision, ...current])
      setNewDecisionTitle('')
      setNewDecisionText('')
      setNewDecisionReason('')
      setNotice('Entscheidung dokumentiert.')
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Entscheidung konnte nicht gespeichert werden.',
      )
    } finally {
      setCreatingDecision(false)
    }
  }


  async function handleDeleteDecision(decisionId: number) {
    if (!selected) return
    try {
      await deleteProjectDecision(selected.id, decisionId)
      setDecisions((current) => current.filter((item) => item.id !== decisionId))
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Entscheidung konnte nicht gelöscht werden.',
      )
    }
  }


  async function sendChat(content: string) {
    if (!selected || chatting || !content.trim()) {
      return
    }

    setChatting(true)
    setError(null)

    try {
      const response = await sendProjectMessage(
        selected.id,
        content.trim(),
      )
      setMessages((current) => [
        ...current,
        response.user_message,
        response.assistant_message,
      ])
      setChatInput('')
      if (response.executed_actions.length > 0) {
        const created = response.executed_actions.filter(
          (item) => item.status === 'created',
        ).length
        const alreadyDone = response.executed_actions.filter(
          (item) => item.status === 'already_done',
        ).length
        const failed = response.executed_actions.filter(
          (item) => item.status === 'failed',
        ).length
        const parts = [
          created > 0 ? `${created} ausgeführt` : null,
          alreadyDone > 0 ? `${alreadyDone} bereits vorhanden` : null,
          failed > 0 ? `${failed} fehlgeschlagen` : null,
        ].filter(Boolean)
        setNotice(`KI-Aktionen: ${parts.join(' · ')}`)
      }
      await refreshSelectedProject()
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Projekt-Chat konnte nicht antworten.',
      )
    } finally {
      setChatting(false)
    }
  }


  async function handleChat(event: FormEvent) {
    event.preventDefault()
    await sendChat(chatInput)
  }


  async function handleResearch(mode: ResearchMode) {
    if (!selected || runningResearch) {
      return
    }

    setRunningResearch(mode)
    setError(null)
    setNotice(null)

    try {
      const run = await runProjectResearch(
        selected.id,
        mode,
        researchQuery,
      )
      setResearchRuns((current) => [run, ...current])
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


  async function handleDelete() {
    if (!selected) {
      return
    }

    if (!window.confirm(
      `Projekt "${selected.title}" wirklich löschen?`,
    )) {
      return
    }

    try {
      await deleteProject(selected.id)
      setSelected(null)
      await refreshProjects()
      navigate('/projects')
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Projekt konnte nicht gelöscht werden.',
      )
    }
  }


  return (
    <div className="projects-page">
      <div className="projects-heading">
        <div>
          <span className="eyebrow">UMSETZUNG</span>
          <h1>Projekte</h1>
          <p>
            Aufgaben, Meilensteine, Kontext und KI an einem Ort.
          </p>
        </div>
      </div>

      {(error || notice) && (
        <div className={error ? 'banner error' : 'banner notice'}>
          {error ?? notice}
        </div>
      )}

      <div className="projects-layout">
        <aside className="projects-sidebar">
          <form
            className="project-create-form"
            onSubmit={handleCreate}
          >
            <label>Neues Projekt</label>
            <input
              value={newProjectTitle}
              onChange={(event) =>
                setNewProjectTitle(event.target.value)
              }
              placeholder="Projektname"
            />
            <button
              className="primary"
              disabled={creating || !newProjectTitle.trim()}
            >
              {creating ? 'Erstelle ...' : '+ Projekt erstellen'}
            </button>
          </form>

          <div className="project-list-heading">
            <strong>{projectView === 'archived' ? 'Projekt-Archiv' : 'Meine Projekte'}</strong>
            <span>{visibleProjects.length}</span>
          </div>

          <div className="task-scope-tabs project-view-tabs">
            <button
              type="button"
              className={projectView === 'active' ? 'active' : ''}
              onClick={() => setProjectView('active')}
            >
              Aktiv
            </button>
            <button
              type="button"
              className={projectView === 'archived' ? 'active' : ''}
              onClick={() => setProjectView('archived')}
            >
              Archiv ({projects.filter((project) => project.status === 'archived').length})
            </button>
          </div>

          {loading && <p className="muted">Lade Projekte ...</p>}
          {!loading && visibleProjects.length === 0 && (
            <p className="muted">
              {projectView === 'archived' ? 'Keine archivierten Projekte.' : 'Noch keine Projekte.'}
            </p>
          )}

          <div className="project-list">
            {visibleProjects.map((project) => (
              <button
                key={project.id}
                type="button"
                className={
                  selected?.id === project.id
                    ? 'project-list-card active'
                    : 'project-list-card'
                }
                onClick={() =>
                  navigate(`/projects/${project.id}`)
                }
              >
                <div className="project-card-topline">
                  <strong>{project.title}</strong>
                  <span>{project.progress_percent}%</span>
                </div>
                <div className="mini-progress">
                  <span
                    style={{
                      width: `${project.progress_percent}%`,
                    }}
                  />
                </div>
                <span>{statusLabel(project.status)}</span>
                <small>
                  {project.task_done}/{project.task_total} Aufgaben ·{' '}
                  {project.idea_ids.length} Ideen
                </small>
              </button>
            ))}
          </div>
        </aside>

        <main className="project-content">
          {!selected && (
            <div className="project-empty">
              <div>🔨</div>
              <h2>Wähle ein Projekt.</h2>
              <p>
                Aus einer Idee wird hier konkrete Umsetzung.
              </p>
            </div>
          )}

          {selected && (
            <>
              <section className="project-overview-card">
                <div className="project-overview-head">
                  <div>
                    <span className="eyebrow">
                      PROJEKT #{selected.id}
                    </span>
                    <h2>{selected.title}</h2>
                  </div>
                  <span className="project-progress-number">
                    {selected.progress_percent}%
                  </span>
                </div>

                <div className="project-progress-bar">
                  <span
                    style={{
                      width: `${selected.progress_percent}%`,
                    }}
                  />
                </div>

                <div className="project-stats-row">
                  <div>
                    <strong>{openTasks}</strong>
                    <span>offene Aufgaben</span>
                  </div>
                  <div>
                    <strong>
                      {selected.task_done}/{selected.task_total}
                    </strong>
                    <span>Aufgaben erledigt</span>
                  </div>
                  <div>
                    <strong>
                      {selected.milestone_done}/{selected.milestone_total}
                    </strong>
                    <span>Meilensteine</span>
                  </div>
                  <div>
                    <strong>{selected.idea_ids.length}</strong>
                    <span>verknüpfte Ideen</span>
                  </div>
                </div>
              </section>

              <details className="project-detail-card project-collapsible">
                <summary>
                  <div>
                    <span className="eyebrow">PROJEKTDETAILS</span>
                    <strong>Beschreibung, Ziel & Status</strong>
                  </div>
                  <span>{statusLabel(selected.status)}</span>
                </summary>

                <div className="project-detail-body">
                  <div className="project-detail-head">
                    <div />
                    <div className="project-lifecycle-actions">
                      <button
                        className="secondary"
                        onClick={() => void handleStatus(
                          selected.status === 'archived' ? 'active' : 'archived',
                        )}
                      >
                        {selected.status === 'archived'
                          ? '↩ Wiederherstellen'
                          : '📦 Projekt archivieren'}
                      </button>
                      <button
                        className="danger"
                        onClick={() => void handleDelete()}
                      >
                        🗑 Projekt löschen
                      </button>
                    </div>
                  </div>

                  <div className="project-form-grid">
                    <label>
                      <span>Titel</span>
                      <input
                        value={title}
                        onChange={(event) =>
                          setTitle(event.target.value)
                        }
                      />
                    </label>

                    <label>
                      <span>Status</span>
                      <select
                        value={selected.status}
                        onChange={(event) =>
                          void handleStatus(
                            event.target.value as ProjectStatus,
                          )
                        }
                      >
                        {PROJECT_STATUSES.map((item) => (
                          <option key={item.value} value={item.value}>
                            {item.label}
                          </option>
                        ))}
                      </select>
                    </label>
                  </div>

                  <label className="project-long-field">
                    <span>Beschreibung / aktueller Stand</span>
                    <textarea
                      rows={4}
                      value={description}
                      onChange={(event) =>
                        setDescription(event.target.value)
                      }
                      placeholder="Was ist das Projekt und wo stehst du?"
                    />
                  </label>

                  <label className="project-long-field">
                    <span>Ziel</span>
                    <textarea
                      rows={3}
                      value={goal}
                      onChange={(event) =>
                        setGoal(event.target.value)
                      }
                      placeholder="Wann ist das Projekt erfolgreich?"
                    />
                  </label>

                  <div className="project-save-row">
                    <button
                      className="primary"
                      disabled={saving || !title.trim()}
                      onClick={() => void handleSave()}
                    >
                      {saving ? 'Speichere ...' : 'Projekt speichern'}
                    </button>
                  </div>
                </div>
              </details>

              <section className="project-work-section">
                <div className="section-title-row">
                  <div>
                    <span className="eyebrow">ARBEIT</span>
                    <h2>Aufgaben</h2>
                  </div>
                  <span className="work-count">
                    {openTasks} offen
                  </span>
                </div>

                <form
                  className="task-quick-create"
                  onSubmit={handleCreateTask}
                >
                  <input
                    className="task-title-input"
                    value={newTaskTitle}
                    onChange={(event) =>
                      setNewTaskTitle(event.target.value)
                    }
                    placeholder="Neue Aufgabe ..."
                  />
                  <select
                    value={newTaskPriority}
                    onChange={(event) =>
                      setNewTaskPriority(
                        event.target.value as ProjectTaskPriority,
                      )
                    }
                  >
                    {TASK_PRIORITIES.map((item) => (
                      <option key={item.value} value={item.value}>
                        {item.label}
                      </option>
                    ))}
                  </select>
                  <select
                    value={newTaskMilestone}
                    onChange={(event) =>
                      setNewTaskMilestone(event.target.value)
                    }
                  >
                    <option value="">Kein Meilenstein</option>
                    {milestones
                      .filter((item) => item.status !== 'done')
                      .map((item) => (
                        <option key={item.id} value={item.id}>
                          {item.title}
                        </option>
                      ))}
                  </select>
                  <input
                    type="date"
                    value={newTaskDueDate}
                    onChange={(event) =>
                      setNewTaskDueDate(event.target.value)
                    }
                    title="Fällig am"
                  />
                  <button
                    className="primary"
                    disabled={creatingTask || !newTaskTitle.trim()}
                  >
                    {creatingTask ? '...' : '+ Aufgabe'}
                  </button>
                </form>

                <div className="task-filter-row">
                  {([
                    ['open', 'Offen'],
                    ['all', 'Alle'],
                    ['done', 'Erledigt'],
                    ['archived', 'Archiv'],
                  ] as const).map(([value, label]) => (
                    <button
                      key={value}
                      type="button"
                      className={
                        taskFilter === value
                          ? 'task-filter active'
                          : 'task-filter'
                      }
                      onClick={() => setTaskFilter(value)}
                    >
                      {label}
                    </button>
                  ))}
                </div>

                <div className="task-list">
                  {visibleTasks.map((task) => (
                    <article
                      key={task.id}
                      className={`task-card ${task.status}`}
                    >
                      <button
                        type="button"
                        className="task-check"
                        title={
                          task.status === 'done'
                            ? 'Wieder öffnen'
                            : 'Als erledigt markieren'
                        }
                        onClick={() =>
                          void patchTask(
                            task.id,
                            {
                              status: task.status === 'done'
                                ? 'todo'
                                : 'done',
                            },
                          )
                        }
                      >
                        {task.status === 'done' ? '✓' : '○'}
                      </button>

                      <div className="task-main">
                        <strong>{task.title}</strong>
                        <div className="task-meta">
                          <span className={`priority ${task.priority}`}>
                            {priorityLabel(task.priority)}
                          </span>
                          {task.milestone_id && (
                            <span>
                              ◇ {milestoneById.get(task.milestone_id)?.title
                                ?? `Meilenstein #${task.milestone_id}`}
                            </span>
                          )}
                          {task.due_date && (
                            <span>📅 {formatDate(task.due_date)}</span>
                          )}
                        </div>
                      </div>

                      <div className="task-controls">
                        <select
                          value={task.status}
                          onChange={(event) =>
                            void patchTask(
                              task.id,
                              {
                                status: event.target.value as ProjectTaskStatus,
                              },
                            )
                          }
                        >
                          {TASK_STATUSES.map((item) => (
                            <option key={item.value} value={item.value}>
                              {item.label}
                            </option>
                          ))}
                        </select>

                        <select
                          value={task.priority}
                          onChange={(event) =>
                            void patchTask(
                              task.id,
                              {
                                priority: event.target.value as ProjectTaskPriority,
                              },
                            )
                          }
                        >
                          {TASK_PRIORITIES.map((item) => (
                            <option key={item.value} value={item.value}>
                              {item.label}
                            </option>
                          ))}
                        </select>

                        <select
                          value={task.milestone_id ?? ''}
                          onChange={(event) =>
                            void patchTask(
                              task.id,
                              {
                                milestone_id: event.target.value
                                  ? Number(event.target.value)
                                  : null,
                              },
                            )
                          }
                        >
                          <option value="">Ohne Meilenstein</option>
                          {milestones.map((item) => (
                            <option key={item.id} value={item.id}>
                              {item.title}
                            </option>
                          ))}
                        </select>

                        <button
                          type="button"
                          className="secondary task-archive-button"
                          onClick={() => void patchTask(task.id, {
                            status: task.status === 'archived' ? 'todo' : 'archived',
                          })}
                          title={task.status === 'archived' ? 'Aufgabe wiederherstellen' : 'Aufgabe archivieren'}
                        >
                          {task.status === 'archived' ? '↩' : '📦'}
                        </button>
                        <button
                          type="button"
                          className="task-delete"
                          onClick={() => void handleDeleteTask(task.id)}
                          title="Aufgabe löschen"
                        >
                          ×
                        </button>
                      </div>
                    </article>
                  ))}

                  {visibleTasks.length === 0 && (
                    <div className="work-empty">
                      {taskFilter === 'done'
                        ? 'Noch keine erledigten Aufgaben.'
                        : taskFilter === 'archived'
                          ? 'Keine archivierten Aufgaben.'
                          : 'Keine offenen Aufgaben. Zeit für den nächsten Schritt.'}
                    </div>
                  )}
                </div>
              </section>

              <section className="project-work-section">
                <div className="section-title-row">
                  <div>
                    <span className="eyebrow">ETAPPEN</span>
                    <h2>Meilensteine</h2>
                  </div>
                </div>

                <form
                  className="milestone-quick-create"
                  onSubmit={handleCreateMilestone}
                >
                  <input
                    value={newMilestoneTitle}
                    onChange={(event) =>
                      setNewMilestoneTitle(event.target.value)
                    }
                    placeholder="Neuer Meilenstein ..."
                  />
                  <input
                    type="date"
                    value={newMilestoneDate}
                    onChange={(event) =>
                      setNewMilestoneDate(event.target.value)
                    }
                  />
                  <button
                    className="secondary"
                    disabled={
                      creatingMilestone
                      || !newMilestoneTitle.trim()
                    }
                  >
                    {creatingMilestone ? '...' : '+ Meilenstein'}
                  </button>
                </form>

                <div className="milestone-grid">
                  {milestones.map((milestone) => (
                    <article
                      key={milestone.id}
                      className={`milestone-card ${milestone.status}`}
                    >
                      <button
                        type="button"
                        className="milestone-toggle"
                        onClick={() =>
                          void handleMilestoneToggle(milestone)
                        }
                      >
                        {milestone.status === 'done' ? '✓' : '◇'}
                      </button>
                      <div>
                        <strong>{milestone.title}</strong>
                        <span>{formatDate(milestone.target_date)}</span>
                        <small>
                          {tasks.filter(
                            (task) => task.milestone_id === milestone.id,
                          ).length} Aufgaben
                        </small>
                      </div>
                      <button
                        type="button"
                        className="task-delete"
                        onClick={() =>
                          void handleDeleteMilestone(milestone.id)
                        }
                        title="Meilenstein löschen"
                      >
                        ×
                      </button>
                    </article>
                  ))}

                  {milestones.length === 0 && (
                    <div className="work-empty">
                      Noch keine Meilensteine. Für kleine Projekte ist das völlig okay.
                    </div>
                  )}
                </div>
              </section>

              <section className="project-knowledge-grid">
                <details className="project-knowledge-card" open>
                  <summary>
                    <div>
                      <span className="eyebrow">WISSEN</span>
                      <strong>Projektnotizen</strong>
                    </div>
                    <span>{projectNotes.length}</span>
                  </summary>
                  <div className="project-knowledge-body">
                    <form className="knowledge-create" onSubmit={handleCreateNote}>
                      <input
                        value={newNoteTitle}
                        onChange={(event) => setNewNoteTitle(event.target.value)}
                        placeholder="Kurzer Titel ..."
                      />
                      <textarea
                        rows={3}
                        value={newNoteContent}
                        onChange={(event) => setNewNoteContent(event.target.value)}
                        placeholder="Gedanke, Erkenntnis, Link, technischer Hinweis ..."
                      />
                      <button
                        className="secondary"
                        disabled={creatingNote || !newNoteTitle.trim()}
                      >
                        {creatingNote ? '...' : '+ Notiz'}
                      </button>
                    </form>
                    <div className="knowledge-list">
                      {projectNotes.slice(0, 8).map((note) => (
                        <article key={note.id} className="knowledge-item">
                          <div>
                            <Link to={`/notes/${note.id}`}><strong>{note.title}</strong></Link>
                            <p>{note.content || 'Leere Notiz'}</p>
                          </div>
                          <button
                            type="button"
                            className="task-delete"
                            onClick={() => void handleDeleteNote(note.id)}
                          >
                            ×
                          </button>
                        </article>
                      ))}
                      {projectNotes.length === 0 && (
                        <div className="work-empty">Noch keine Projektnotizen.</div>
                      )}
                    </div>
                  </div>
                </details>

                <details className="project-knowledge-card">
                  <summary>
                    <div>
                      <span className="eyebrow">ENTSCHEIDUNGEN</span>
                      <strong>Warum machen wir es so?</strong>
                    </div>
                    <span>{decisions.length}</span>
                  </summary>
                  <div className="project-knowledge-body">
                    <form className="knowledge-create" onSubmit={handleCreateDecision}>
                      <input
                        value={newDecisionTitle}
                        onChange={(event) => setNewDecisionTitle(event.target.value)}
                        placeholder="z. B. PostgreSQL statt SQLite"
                      />
                      <textarea
                        rows={2}
                        value={newDecisionText}
                        onChange={(event) => setNewDecisionText(event.target.value)}
                        placeholder="Was wurde entschieden?"
                      />
                      <textarea
                        rows={2}
                        value={newDecisionReason}
                        onChange={(event) => setNewDecisionReason(event.target.value)}
                        placeholder="Warum? (optional)"
                      />
                      <button
                        className="secondary"
                        disabled={
                          creatingDecision
                          || !newDecisionTitle.trim()
                          || !newDecisionText.trim()
                        }
                      >
                        {creatingDecision ? '...' : '+ Entscheidung'}
                      </button>
                    </form>
                    <div className="knowledge-list">
                      {decisions.map((decision) => (
                        <article key={decision.id} className="knowledge-item decision-item">
                          <div>
                            <strong>{decision.title}</strong>
                            <p>{decision.decision}</p>
                            {decision.reason && <small>Grund: {decision.reason}</small>}
                          </div>
                          <button
                            type="button"
                            className="task-delete"
                            onClick={() => void handleDeleteDecision(decision.id)}
                          >
                            ×
                          </button>
                        </article>
                      ))}
                      {decisions.length === 0 && (
                        <div className="work-empty">Noch keine Entscheidungen dokumentiert.</div>
                      )}
                    </div>
                  </div>
                </details>
              </section>

              <details className="project-ideas-section project-collapsible">
                <summary>
                  <div>
                    <span className="eyebrow">WISSEN</span>
                    <strong>Projekt-Dokumente</strong>
                  </div>
                  <span>{projectDocuments.length}</span>
                </summary>
                <div className="project-context-body">
                  <div className="project-linked-ideas">
                    {projectDocuments.map((document) => (
                      <div key={document.id} className="project-linked-idea">
                        <Link to={`/documents/${document.id}`}>
                          <strong>📄 {document.title}</strong>
                          <span>{document.chunk_count} Abschnitte</span>
                        </Link>
                      </div>
                    ))}
                    {projectDocuments.length === 0 && (
                      <div className="work-empty">Noch keine Dokumente mit diesem Projekt verknuepft.</div>
                    )}
                  </div>
                  <Link className="secondary button-link" to="/documents">Dokument hochladen / zuordnen</Link>
                </div>
              </details>

              <details className="project-ideas-section project-collapsible">
                <summary>
                  <div>
                    <span className="eyebrow">KONTEXT</span>
                    <strong>Verknüpfte Ideen</strong>
                  </div>
                  <span>{selected.idea_ids.length}</span>
                </summary>

                <div className="project-context-body">
                  <div className="project-linked-ideas">
                    {selected.idea_ids.map((ideaId) => {
                      const idea = ideaById.get(ideaId)
                      return (
                        <div key={ideaId} className="project-linked-idea">
                          <Link to={`/ideas/${ideaId}`}>
                            <strong>
                              {idea?.title ?? `Idee #${ideaId}`}
                            </strong>
                            <span>#{ideaId}</span>
                          </Link>
                          <button
                            type="button"
                            className="secondary compact-button"
                            onClick={() => void handleRemoveIdea(ideaId)}
                          >
                            Entfernen
                          </button>
                        </div>
                      )
                    })}

                    {selected.idea_ids.length === 0 && (
                      <p className="muted">Noch keine Idee verknüpft.</p>
                    )}
                  </div>

                  {availableIdeas.length > 0 && (
                    <div className="project-add-idea">
                      <select
                        value={addIdeaId}
                        onChange={(event) =>
                          setAddIdeaId(event.target.value)
                        }
                      >
                        <option value="">Idee auswählen ...</option>
                        {availableIdeas.map((idea) => (
                          <option key={idea.id} value={idea.id}>
                            #{idea.id} {idea.title}
                          </option>
                        ))}
                      </select>
                      <button
                        type="button"
                        className="secondary"
                        disabled={!addIdeaId}
                        onClick={() => void handleAddIdea()}
                      >
                        Idee verknüpfen
                      </button>
                    </div>
                  )}
                </div>
              </details>

              <ResearchPanel
                runs={researchRuns}
                query={researchQuery}
                runningMode={runningResearch}
                onQueryChange={setResearchQuery}
                onRun={(mode) => void handleResearch(mode)}
              />

              <section className="project-chat-section">
                <div className="section-title-row">
                  <div>
                    <span className="eyebrow">PROJEKT-ASSISTENT</span>
                    <h2>Chat zum Projekt</h2>
                  </div>
                </div>

                <div className="project-chat-quick-actions">
                  <button
                    type="button"
                    className="secondary"
                    disabled={chatting}
                    onClick={() =>
                      void sendChat(
                        'Was sind anhand des aktuellen Projektstands die drei sinnvollsten nächsten Schritte?',
                      )
                    }
                  >
                    → Nächste 3 Schritte
                  </button>
                  <button
                    type="button"
                    className="secondary"
                    disabled={chatting}
                    onClick={() =>
                      void sendChat(
                        'Prüfe den aktuellen Projektstand auf Blocker, Risiken und Abhängigkeiten. Priorisiere nur die wichtigsten.',
                      )
                    }
                  >
                    ⚠ Blocker prüfen
                  </button>
                  <button
                    type="button"
                    className="secondary"
                    disabled={chatting}
                    onClick={() =>
                      void sendChat(
                        'Fasse den aktuellen Stand dieses Projekts knapp zusammen: Ziel, erledigt, offen und was als Nächstes wichtig ist.',
                      )
                    }
                  >
                    ✦ Stand zusammenfassen
                  </button>
                  <button
                    type="button"
                    className="secondary"
                    disabled={chatting}
                    onClick={() =>
                      void sendChat(
                        'Schlage anhand des Projektstands maximal sechs konkrete Aufgaben vor, die wirklich fehlen. Sortiere nach Priorität und vermeide bereits vorhandene Aufgaben.',
                      )
                    }
                  >
                    ✅ Aufgaben vorschlagen
                  </button>
                  <button
                    type="button"
                    className="secondary"
                    disabled={chatting}
                    onClick={() =>
                      void sendChat(
                        'Prüfe, ob die aktuellen Meilensteine sinnvoll sind. Schlage nur wenn nötig eine bessere Gliederung in wenige klare Meilensteine mit sichtbaren Ergebnissen vor.',
                      )
                    }
                  >
                    ◇ Meilensteine planen
                  </button>
                  <button
                    type="button"
                    className="secondary"
                    disabled={chatting}
                    onClick={() =>
                      void sendChat(
                        'Ich habe heute ungefähr zwei Stunden Zeit. Welche 1 bis 3 konkreten Aufgaben aus diesem Projekt sollte ich jetzt bearbeiten und warum?',
                      )
                    }
                  >
                    ⏱ 2 Stunden Zeit
                  </button>
                </div>

                <div className="project-chat-action-hint">
                  ⚡ Du kannst der KI jetzt auch direkte Aufträge geben, z. B.
                  „Trag das als Aufgabe ein“, „Erinnere mich Freitag daran“,
                  „Leg dafür einen Kalendereintrag an“, „Speichere das als Idee“
                  oder „Erstelle daraus ein neues Projekt“.
                </div>

                <div className="project-chat-messages">
                  {messages.length === 0 && (
                    <div className="chat-empty">
                      Der Projekt-Assistent kennt Ziel, Aufgaben,
                      Meilensteine, verknüpfte Ideen, Recherche und
                      relevante Inhalte aus zugeordneten Projekt-Dokumenten.
                    </div>
                  )}

                  {messages.map((message) => (
                    <div
                      key={message.id}
                      className={`message ${message.role}`}
                    >
                      <span className="message-role">
                        {message.role === 'user' ? 'Du' : 'KI'}
                      </span>
                      <p>{message.content}</p>
                    </div>
                  ))}
                  <div ref={chatEndRef} />
                </div>

                <form
                  className="project-chat-form"
                  onSubmit={handleChat}
                >
                  <textarea
                    rows={3}
                    value={chatInput}
                    onChange={(event) =>
                      setChatInput(event.target.value)
                    }
                    placeholder="Was soll ich zu diesem Projekt mitdenken?"
                  />
                  <button
                    className="primary"
                    disabled={chatting || !chatInput.trim()}
                  >
                    {chatting ? 'KI denkt ...' : 'Senden'}
                  </button>
                </form>
              </section>
            </>
          )}
        </main>
      </div>
    </div>
  )
}
