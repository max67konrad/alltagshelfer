import type {
  Category,
  Idea,
  IdeaStatus,
  Tag,
} from './types'


interface IdeaUpdate {
  status?: IdeaStatus
  is_favorite?: boolean
  category_id?: number | null
}


async function readError(
  response: Response,
): Promise<string> {
  try {
    const body =
      await response.json()

    if (
      body
      && typeof body.detail === 'string'
    ) {
      return body.detail
    }
  } catch {
    // Ignore invalid JSON error bodies.
  }

  return `HTTP ${response.status}`
}


export async function getCategories():
Promise<Category[]> {
  const response =
    await fetch(
      '/api/categories',
      {
        credentials: 'same-origin',
      },
    )

  if (!response.ok) {
    throw new Error(
      await readError(response)
    )
  }

  return response.json()
}


export async function updateIdeaOrganization(
  ideaId: number,
  update: IdeaUpdate,
): Promise<Idea> {
  const response =
    await fetch(
      `/api/ideas/${ideaId}`,
      {
        method: 'PATCH',
        credentials: 'same-origin',
        headers: {
          'Content-Type':
            'application/json',
        },
        body: JSON.stringify(update),
      },
    )

  if (!response.ok) {
    throw new Error(
      await readError(response)
    )
  }

  return response.json()
}


export async function getIdeaTags(
  ideaId: number,
): Promise<Tag[]> {
  const response =
    await fetch(
      `/api/ideas/${ideaId}/tags`,
      {
        credentials: 'same-origin',
      },
    )

  if (!response.ok) {
    throw new Error(
      await readError(response)
    )
  }

  return response.json()
}


export async function replaceIdeaTags(
  ideaId: number,
  tags: string[],
): Promise<Tag[]> {
  const response =
    await fetch(
      `/api/ideas/${ideaId}/tags`,
      {
        method: 'PUT',
        credentials: 'same-origin',
        headers: {
          'Content-Type':
            'application/json',
        },
        body: JSON.stringify({
          tags,
        }),
      },
    )

  if (!response.ok) {
    throw new Error(
      await readError(response)
    )
  }

  return response.json()
}
