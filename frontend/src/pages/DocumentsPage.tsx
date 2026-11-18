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
  useNavigate,
  useParams,
} from 'react-router'

import {
  askDocument,
  deleteDocument,
  getDocument,
  getDocuments,
  summarizeDocument,
  uploadDocument,
  updateDocument,
} from '../documentApi'

import {
  getProjects,
} from '../projectApi'

import type {
  DocumentAskResponse,
  KnowledgeDocument,
  KnowledgeDocumentDetail,
  Project,
} from '../types'


function formatBytes(value: number): string {
  if (value < 1024) return `${value} B`
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`
  return `${(value / (1024 * 1024)).toFixed(1)} MB`
}


function formatDate(value: string): string {
  return new Intl.DateTimeFormat('de-DE', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(new Date(value))
}


export default function DocumentsPage() {
  const navigate = useNavigate()
  const { documentId } = useParams()

  const [documents, setDocuments] = useState<KnowledgeDocument[]>([])
  const [projects, setProjects] = useState<Project[]>([])
  const [selected, setSelected] = useState<KnowledgeDocumentDetail | null>(null)
  const [search, setSearch] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const [uploadTitle, setUploadTitle] = useState('')
  const [uploadProjectId, setUploadProjectId] = useState('')
  const [uploadOpen, setUploadOpen] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [summarizing, setSummarizing] = useState(false)
  const [question, setQuestion] = useState('')
  const [asking, setAsking] = useState(false)
  const [answer, setAnswer] = useState<DocumentAskResponse | null>(null)
  const [editTitle, setEditTitle] = useState('')
  const [editProjectId, setEditProjectId] = useState('')
  const [savingMeta, setSavingMeta] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function refreshDocuments(query?: string) {
    const data = await getDocuments(query)
    setDocuments(data)
    return data
  }

  useEffect(() => {
    void Promise.all([
      refreshDocuments(),
      getProjects().then(setProjects),
    ]).catch((err) => {
      setError(err instanceof Error ? err.message : 'Wissensbasis konnte nicht geladen werden.')
    })
  }, [])

  useEffect(() => {
    if (!documentId) {
      setSelected(null)
      setAnswer(null)
      return
    }
    const id = Number(documentId)
    if (!Number.isInteger(id) || id < 1) return
    void getDocument(id)
      .then((document) => {
        setSelected(document)
        setEditTitle(document.title)
        setEditProjectId(document.project_id ? String(document.project_id) : '')
        setAnswer(null)
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Dokument konnte nicht geladen werden.'))
  }, [documentId])

  const activeProjects = useMemo(
    () => projects.filter((project) => project.status !== 'archived' && project.status !== 'done'),
    [projects],
  )

  async function handleSearch(event: FormEvent) {
    event.preventDefault()
    setError(null)
    try {
      await refreshDocuments(search)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Dokumentsuche fehlgeschlagen.')
    }
  }

  async function handleUpload(event: FormEvent) {
    event.preventDefault()
    if (!file || uploading) return
    setUploading(true)
    setError(null)
    try {
      const created = await uploadDocument(
        file,
        uploadTitle,
        uploadProjectId ? Number(uploadProjectId) : null,
      )
      await refreshDocuments(search)
      setFile(null)
      setUploadTitle('')
      setUploadProjectId('')
      setUploadOpen(false)
      navigate(`/documents/${created.id}`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Upload fehlgeschlagen.')
    } finally {
      setUploading(false)
    }
  }

  async function handleSummarize() {
    if (!selected || summarizing) return
    setSummarizing(true)
    setError(null)
    try {
      const result = await summarizeDocument(selected.id)
      const updated = {
        ...selected,
        summary: result.summary,
      }
      setSelected(updated)
      setDocuments((current) => current.map((item) => (
        item.id === selected.id
          ? { ...item, summary: result.summary }
          : item
      )))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Zusammenfassung fehlgeschlagen.')
    } finally {
      setSummarizing(false)
    }
  }

  async function handleAsk(event: FormEvent) {
    event.preventDefault()
    if (!selected || question.trim().length < 2 || asking) return
    setAsking(true)
    setError(null)
    try {
      setAnswer(await askDocument(selected.id, question.trim()))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Dokumentfrage fehlgeschlagen.')
    } finally {
      setAsking(false)
    }
  }

  async function handleSaveMetadata() {
    if (!selected || savingMeta || !editTitle.trim()) return
    setSavingMeta(true)
    setError(null)
    try {
      const updated = await updateDocument(selected.id, {
        title: editTitle.trim(),
        project_id: editProjectId ? Number(editProjectId) : null,
      })
      setSelected(updated)
      setDocuments((current) => current.map((item) => (
        item.id === updated.id ? updated : item
      )))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Metadaten konnten nicht gespeichert werden.')
    } finally {
      setSavingMeta(false)
    }
  }

  async function handleDelete() {
    if (!selected) return
    if (!window.confirm(`Dokument "${selected.title}" wirklich loeschen?`)) return
    setError(null)
    try {
      await deleteDocument(selected.id)
      await refreshDocuments(search)
      navigate('/documents')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Dokument konnte nicht geloescht werden.')
    }
  }

  return (
    <div className="knowledge-page">
      <div className="page-heading knowledge-heading">
        <div>
          <span className="eyebrow">WISSENSBASIS</span>
          <h1>Dokumente</h1>
          <p>PDFs, DOCX, Text und Markdown speichern, durchsuchen und mit deinem Memory verbinden.</p>
        </div>
        <button className="primary" onClick={() => setUploadOpen((value) => !value)}>
          {uploadOpen ? 'Upload schliessen' : '+ Dokument'}
        </button>
      </div>

      {error && <div className="banner error">{error}</div>}

      {uploadOpen && (
        <form className="knowledge-upload" onSubmit={handleUpload}>
          <div className="knowledge-upload-grid">
            <label>
              <span>Datei</span>
              <input
                type="file"
                accept=".pdf,.docx,.txt,.md,.markdown,.csv,.json,.log"
                onChange={(event) => setFile(event.target.files?.[0] ?? null)}
              />
            </label>
            <label>
              <span>Titel optional</span>
              <input
                value={uploadTitle}
                onChange={(event) => setUploadTitle(event.target.value)}
                placeholder="Wird sonst aus dem Dateinamen erzeugt"
              />
            </label>
            <label>
              <span>Projekt optional</span>
              <select value={uploadProjectId} onChange={(event) => setUploadProjectId(event.target.value)}>
                <option value="">Kein Projekt</option>
                {activeProjects.map((project) => (
                  <option key={project.id} value={project.id}>{project.title}</option>
                ))}
              </select>
            </label>
          </div>
          <div className="knowledge-upload-footer">
            <span className="muted">Maximal 25 MB. Gescannte PDFs ohne Text brauchen spaeter OCR.</span>
            <button className="primary" disabled={!file || uploading}>
              {uploading ? 'Verarbeite ...' : 'Hochladen & indexieren'}
            </button>
          </div>
        </form>
      )}

      <div className="knowledge-layout">
        <aside className="knowledge-list-panel">
          <form className="knowledge-search" onSubmit={handleSearch}>
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Dokumente durchsuchen..."
            />
            <button className="secondary">Suchen</button>
          </form>

          <div className="knowledge-list-head">
            <strong>Wissen</strong>
            <span>{documents.length}</span>
          </div>

          <div className="knowledge-list">
            {documents.map((document) => (
              <button
                key={document.id}
                className={selected?.id === document.id ? 'knowledge-list-item active' : 'knowledge-list-item'}
                onClick={() => navigate(`/documents/${document.id}`)}
              >
                <div className="knowledge-list-title">
                  <span>📄</span>
                  <strong>{document.title}</strong>
                </div>
                <small>{document.project_title ?? document.original_filename}</small>
                <small>{formatBytes(document.size_bytes)} · {document.chunk_count} Abschnitte</small>
              </button>
            ))}
            {documents.length === 0 && (
              <div className="work-empty">Noch keine passenden Dokumente.</div>
            )}
          </div>
        </aside>

        <section className="knowledge-detail-panel">
          {!selected && (
            <div className="knowledge-empty">
              <span>📚</span>
              <h2>Deine persoenliche Wissensbasis</h2>
              <p>Lade ein Dokument hoch oder waehle links ein vorhandenes Dokument aus.</p>
            </div>
          )}

          {selected && (
            <>
              <div className="knowledge-detail-head">
                <div>
                  <span className="eyebrow">DOKUMENT #{selected.id}</span>
                  <h2>{selected.title}</h2>
                  <p className="muted">
                    {selected.original_filename} · {formatBytes(selected.size_bytes)} · {selected.chunk_count} Abschnitte · {formatDate(selected.created_at)}
                  </p>
                  {selected.project_id && (
                    <Link to={`/projects/${selected.project_id}`}>🔨 {selected.project_title ?? 'Projekt oeffnen'}</Link>
                  )}
                </div>
                <div className="knowledge-detail-actions">
                  <a className="secondary button-link" href={`/api/documents/${selected.id}/download`}>
                    Original herunterladen
                  </a>
                  <button className="danger" onClick={() => void handleDelete()}>Loeschen</button>
                </div>
              </div>

              <details className="knowledge-card knowledge-metadata">
                <summary>Metadaten & Projektzuordnung</summary>
                <div className="knowledge-metadata-grid">
                  <label>
                    <span>Titel</span>
                    <input value={editTitle} onChange={(event) => setEditTitle(event.target.value)} />
                  </label>
                  <label>
                    <span>Projekt</span>
                    <select value={editProjectId} onChange={(event) => setEditProjectId(event.target.value)}>
                      <option value="">Kein Projekt</option>
                      {projects.map((project) => (
                        <option key={project.id} value={project.id}>{project.title}</option>
                      ))}
                    </select>
                  </label>
                  <button className="secondary" disabled={savingMeta || !editTitle.trim()} onClick={() => void handleSaveMetadata()}>
                    {savingMeta ? 'Speichere ...' : 'Speichern'}
                  </button>
                </div>
              </details>

              <section className="knowledge-card">
                <div className="knowledge-card-head">
                  <div><span className="eyebrow">KI</span><h3>Zusammenfassung</h3></div>
                  <button className="secondary" disabled={summarizing} onClick={() => void handleSummarize()}>
                    {summarizing ? 'KI arbeitet ...' : selected.summary ? 'Neu zusammenfassen' : '✨ Zusammenfassen'}
                  </button>
                </div>
                {selected.summary
                  ? <p className="knowledge-summary">{selected.summary}</p>
                  : <p className="muted">Noch keine KI-Zusammenfassung. Das Dokument ist trotzdem bereits durchsuchbar.</p>}
              </section>

              <section className="knowledge-card">
                <span className="eyebrow">DOKUMENT FRAGEN</span>
                <h3>Mit dem Inhalt sprechen</h3>
                <form className="knowledge-question" onSubmit={handleAsk}>
                  <textarea
                    rows={3}
                    value={question}
                    onChange={(event) => setQuestion(event.target.value)}
                    placeholder="z. B. Welche Fristen stehen in diesem Dokument?"
                  />
                  <button className="primary" disabled={asking || question.trim().length < 2}>
                    {asking ? 'KI sucht ...' : 'Fragen'}
                  </button>
                </form>

                {answer && (
                  <div className="knowledge-answer">
                    <strong>Antwort</strong>
                    <p>{answer.answer}</p>
                    {answer.sources.length > 0 && (
                      <details>
                        <summary>Verwendete Dokumentabschnitte ({answer.sources.length})</summary>
                        <div className="knowledge-answer-sources">
                          {answer.sources.map((source) => (
                            <div key={source.chunk_index}>
                              <strong>Abschnitt {source.chunk_index + 1}</strong>
                              <p>{source.excerpt}</p>
                            </div>
                          ))}
                        </div>
                      </details>
                    )}
                  </div>
                )}
              </section>

              <details className="knowledge-card knowledge-preview">
                <summary>Extrahierten Text anzeigen</summary>
                <pre>{selected.preview}</pre>
                {selected.preview.length >= 16000 && (
                  <p className="muted">Vorschau gekuerzt. Die komplette Datei bleibt indexiert.</p>
                )}
              </details>
            </>
          )}
        </section>
      </div>
    </div>
  )
}
