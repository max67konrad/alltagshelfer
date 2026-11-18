import {
  useEffect,
  useState,
} from 'react'

import {
  useNavigate,
  useParams,
} from 'react-router'

import {
  getProjects,
} from '../projectApi'

import {
  createNote,
  deleteNote,
  getNote,
  getNotes,
  updateNote,
} from '../noteApi'

import type {
  Note,
  Project,
} from '../types'


export default function NotesPage() {
  const navigate = useNavigate()
  const { noteId } = useParams()

  const [notes, setNotes] = useState<Note[]>([])
  const [projects, setProjects] = useState<Project[]>([])
  const [selected, setSelected] = useState<Note | null>(null)
  const [title, setTitle] = useState('')
  const [content, setContent] = useState('')
  const [projectId, setProjectId] = useState('')
  const [pinned, setPinned] = useState(false)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  async function refresh() {
    const data = await getNotes()
    setNotes(data)
    return data
  }

  async function openNote(id: number) {
    try {
      const note = await getNote(id)
      setSelected(note)
      setTitle(note.title)
      setContent(note.content)
      setProjectId(note.project_id ? String(note.project_id) : '')
      setPinned(note.is_pinned)
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Notiz konnte nicht geladen werden.',
      )
    }
  }

  useEffect(() => {
    async function load() {
      try {
        const [noteData, projectData] = await Promise.all([
          getNotes(),
          getProjects(),
        ])
        setNotes(noteData)
        setProjects(projectData.filter((project) => project.status !== 'archived'))
      } catch (err) {
        setError(
          err instanceof Error ? err.message : 'Notizen konnten nicht geladen werden.',
        )
      } finally {
        setLoading(false)
      }
    }
    void load()
  }, [])

  useEffect(() => {
    if (!noteId) {
      setSelected(null)
      setTitle('')
      setContent('')
      setProjectId('')
      setPinned(false)
      return
    }
    const id = Number(noteId)
    if (Number.isInteger(id) && id > 0) void openNote(id)
  }, [noteId])

  async function handleNew() {
    setError(null)
    try {
      const note = await createNote({
        title: 'Neue Notiz',
        content: '',
      })
      await refresh()
      navigate(`/notes/${note.id}`)
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Notiz konnte nicht erstellt werden.',
      )
    }
  }

  async function handleSave() {
    if (!selected || !title.trim() || saving) return
    setSaving(true)
    setError(null)
    try {
      const note = await updateNote(selected.id, {
        title: title.trim(),
        content,
        project_id: projectId ? Number(projectId) : null,
        is_pinned: pinned,
      })
      setSelected(note)
      await refresh()
      setNotice('Notiz gespeichert.')
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Notiz konnte nicht gespeichert werden.',
      )
    } finally {
      setSaving(false)
    }
  }

  async function handleDelete() {
    if (!selected || !window.confirm('Notiz wirklich löschen?')) return
    try {
      await deleteNote(selected.id)
      await refresh()
      navigate('/notes')
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Notiz konnte nicht gelöscht werden.',
      )
    }
  }

  function projectName(id: number | null): string | null {
    if (!id) return null
    return projects.find((project) => project.id === id)?.title ?? `Projekt #${id}`
  }

  return (
    <div className="notes-page">
      <div className="page-heading">
        <div>
          <span className="eyebrow">WISSEN</span>
          <h1>Notizen</h1>
          <p>Gedanken und Wissen, die weder Idee noch Aufgabe sein müssen.</p>
        </div>
        <button className="dashboard-primary-link" onClick={() => void handleNew()}>
          + Neue Notiz
        </button>
      </div>

      {(error || notice) && (
        <div className={error ? 'banner error' : 'banner notice'}>
          {error ?? notice}
        </div>
      )}

      <div className="notes-layout">
        <aside className="notes-sidebar">
          <div className="notes-list-head">
            <strong>Alle Notizen</strong>
            <span>{notes.length}</span>
          </div>
          {loading && <p className="muted">Lade Notizen ...</p>}
          <div className="notes-list">
            {notes.map((note) => (
              <button
                key={note.id}
                className={selected?.id === note.id ? 'note-card active' : 'note-card'}
                onClick={() => navigate(`/notes/${note.id}`)}
              >
                <div>
                  <strong>{note.is_pinned ? '📌 ' : ''}{note.title}</strong>
                  {note.project_id && <span>{projectName(note.project_id)}</span>}
                </div>
                <p>{note.content || 'Leere Notiz'}</p>
              </button>
            ))}
          </div>
        </aside>

        <main className="note-editor-area">
          {!selected ? (
            <div className="project-empty">
              <div>📝</div>
              <h2>Notiz auswählen oder neu anlegen.</h2>
            </div>
          ) : (
            <section className="note-editor-card">
              <div className="note-editor-top">
                <span className="eyebrow">NOTIZ #{selected.id}</span>
                <label className="pin-toggle">
                  <input
                    type="checkbox"
                    checked={pinned}
                    onChange={(event) => setPinned(event.target.checked)}
                  />
                  📌 Anheften
                </label>
              </div>
              <input
                className="note-title-input"
                value={title}
                onChange={(event) => setTitle(event.target.value)}
                placeholder="Titel"
              />
              <div className="note-project-row">
                <label>
                  <span>Projektbezug</span>
                  <select
                    value={projectId}
                    onChange={(event) => setProjectId(event.target.value)}
                  >
                    <option value="">Allgemeine Notiz</option>
                    {projects.map((project) => (
                      <option key={project.id} value={project.id}>
                        {project.title}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              <textarea
                className="note-content-input"
                value={content}
                onChange={(event) => setContent(event.target.value)}
                placeholder="Schreib einfach los ..."
              />
              <div className="note-editor-actions">
                <button
                  className="primary"
                  disabled={saving || !title.trim()}
                  onClick={() => void handleSave()}
                >
                  {saving ? 'Speichere ...' : 'Notiz speichern'}
                </button>
                <button className="danger" onClick={() => void handleDelete()}>
                  Löschen
                </button>
              </div>
            </section>
          )}
        </main>
      </div>
    </div>
  )
}
