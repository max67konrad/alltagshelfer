import type {
  DocumentAskResponse,
  KnowledgeDocument,
  KnowledgeDocumentDetail,
} from './types'

const API_BASE = '/api'


function wait(ms: number): Promise<void> {
  return new Promise((resolve) => window.setTimeout(resolve, ms))
}

async function getWithRetry(path: string): Promise<Response> {
  let lastError: unknown = null
  for (let attempt = 1; attempt <= 3; attempt += 1) {
    try {
      const response = await fetch(`${API_BASE}${path}`, {
        credentials: 'same-origin',
      })
      if (attempt < 3 && [502, 503, 504].includes(response.status)) {
        await wait(250 * attempt)
        continue
      }
      return response
    } catch (err) {
      lastError = err
      if (attempt >= 3) throw err
      await wait(250 * attempt)
    }
  }
  throw lastError instanceof Error
    ? lastError
    : new Error('Backend nicht erreichbar.')
}

async function errorMessage(response: Response): Promise<string> {
  try {
    const body = await response.json()
    if (body.detail) return String(body.detail)
  } catch {
    // Ignore non-JSON error bodies.
  }
  return `HTTP ${response.status}`
}

export async function getDocuments(
  query?: string,
): Promise<KnowledgeDocument[]> {
  const suffix = query?.trim()
    ? `?query=${encodeURIComponent(query.trim())}`
    : ''
  const response = await getWithRetry(`/documents${suffix}`)
  if (!response.ok) throw new Error(await errorMessage(response))
  return response.json()
}

export async function getProjectDocuments(
  projectId: number,
): Promise<KnowledgeDocument[]> {
  const response = await getWithRetry(`/documents?project_id=${projectId}`)
  if (!response.ok) throw new Error(await errorMessage(response))
  return response.json()
}

export async function getDocument(
  documentId: number,
): Promise<KnowledgeDocumentDetail> {
  const response = await getWithRetry(`/documents/${documentId}`)
  if (!response.ok) throw new Error(await errorMessage(response))
  return response.json()
}

export async function uploadDocument(
  file: File,
  title?: string,
  projectId?: number | null,
): Promise<KnowledgeDocumentDetail> {
  const data = new FormData()
  data.append('file', file)
  if (title?.trim()) data.append('title', title.trim())
  if (projectId) data.append('project_id', String(projectId))

  const response = await fetch(`${API_BASE}/documents/upload`, {
    method: 'POST',
    credentials: 'same-origin',
    body: data,
  })
  if (!response.ok) throw new Error(await errorMessage(response))
  return response.json()
}

export async function updateDocument(
  documentId: number,
  update: { title?: string; project_id?: number | null },
): Promise<KnowledgeDocumentDetail> {
  const response = await fetch(`${API_BASE}/documents/${documentId}`, {
    method: 'PATCH',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(update),
  })
  if (!response.ok) throw new Error(await errorMessage(response))
  return response.json()
}

export async function deleteDocument(documentId: number): Promise<void> {
  const response = await fetch(`${API_BASE}/documents/${documentId}`, {
    method: 'DELETE',
    credentials: 'same-origin',
  })
  if (!response.ok) throw new Error(await errorMessage(response))
}

export async function summarizeDocument(
  documentId: number,
): Promise<{ id: number; summary: string }> {
  const response = await fetch(`${API_BASE}/documents/${documentId}/summarize`, {
    method: 'POST',
    credentials: 'same-origin',
  })
  if (!response.ok) throw new Error(await errorMessage(response))
  return response.json()
}

export async function askDocument(
  documentId: number,
  query: string,
): Promise<DocumentAskResponse> {
  const response = await fetch(`${API_BASE}/documents/${documentId}/ask`, {
    method: 'POST',
    credentials: 'same-origin',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ query }),
  })
  if (!response.ok) throw new Error(await errorMessage(response))
  return response.json()
}
