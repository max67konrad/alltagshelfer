import type {
  Project,
  ProjectChatResponse,
  ProjectMessage,
  ProjectMilestone,
  ProjectMilestoneStatus,
  ProjectStatus,
  ProjectTask,
  ProjectTaskPriority,
  ProjectTaskStatus,
} from './types'

const API_BASE = '/api'

function wait(ms: number): Promise<void> {
  return new Promise((resolve) => window.setTimeout(resolve, ms))
}

async function request<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const method = (options.method ?? 'GET').toUpperCase()
  const maxAttempts = method === 'GET' ? 3 : 1
  let response: Response | null = null
  let lastNetworkError: unknown = null

  for (let attempt = 1; attempt <= maxAttempts; attempt += 1) {
    try {
      response = await fetch(
        `${API_BASE}${path}`,
        {
          ...options,
          credentials: 'same-origin',
          headers: {
            'Content-Type': 'application/json',
            ...options.headers,
          },
        },
      )

      if (
        attempt < maxAttempts
        && [502, 503, 504].includes(response.status)
      ) {
        await wait(250 * attempt)
        continue
      }
      break
    } catch (err) {
      lastNetworkError = err
      if (attempt >= maxAttempts) {
        throw err
      }
      await wait(250 * attempt)
    }
  }

  if (!response) {
    throw lastNetworkError instanceof Error
      ? lastNetworkError
      : new Error('Backend nicht erreichbar.')
  }

  if (!response.ok) {
    let message = `HTTP ${response.status}`

    try {
      const body = await response.json()
      if (body.detail) {
        message = body.detail
      }
    } catch {
      // Ignore non-JSON error bodies.
    }

    throw new Error(message)
  }

  if (response.status === 204) {
    return undefined as T
  }

  return response.json()
}

export function getProjects(): Promise<Project[]> {
  return request<Project[]>('/projects')
}

export function getProject(
  projectId: number,
): Promise<Project> {
  return request<Project>(
    `/projects/${projectId}`,
  )
}

export function createProject(
  title: string,
  description?: string,
): Promise<Project> {
  return request<Project>(
    '/projects',
    {
      method: 'POST',
      body: JSON.stringify({
        title,
        description:
          description?.trim() || null,
      }),
    },
  )
}

export function createProjectFromIdea(
  ideaId: number,
): Promise<Project> {
  return request<Project>(
    `/projects/from-idea/${ideaId}`,
    {
      method: 'POST',
    },
  )
}

export function updateProject(
  projectId: number,
  update: {
    title?: string
    description?: string | null
    goal?: string | null
    status?: ProjectStatus
  },
): Promise<Project> {
  return request<Project>(
    `/projects/${projectId}`,
    {
      method: 'PATCH',
      body: JSON.stringify(update),
    },
  )
}

export function deleteProject(
  projectId: number,
): Promise<void> {
  return request<void>(
    `/projects/${projectId}`,
    {
      method: 'DELETE',
    },
  )
}

export function addIdeaToProject(
  projectId: number,
  ideaId: number,
): Promise<Project> {
  return request<Project>(
    `/projects/${projectId}/ideas/${ideaId}`,
    {
      method: 'POST',
    },
  )
}

export function removeIdeaFromProject(
  projectId: number,
  ideaId: number,
): Promise<Project> {
  return request<Project>(
    `/projects/${projectId}/ideas/${ideaId}`,
    {
      method: 'DELETE',
    },
  )
}

export function getProjectTasks(
  projectId: number,
): Promise<ProjectTask[]> {
  return request<ProjectTask[]>(
    `/projects/${projectId}/tasks`,
  )
}

export function createProjectTask(
  projectId: number,
  payload: {
    title: string
    description?: string | null
    priority?: ProjectTaskPriority
    due_date?: string | null
    milestone_id?: number | null
  },
): Promise<ProjectTask> {
  return request<ProjectTask>(
    `/projects/${projectId}/tasks`,
    {
      method: 'POST',
      body: JSON.stringify(payload),
    },
  )
}

export function updateProjectTask(
  projectId: number,
  taskId: number,
  update: {
    title?: string
    description?: string | null
    status?: ProjectTaskStatus
    priority?: ProjectTaskPriority
    due_date?: string | null
    milestone_id?: number | null
  },
): Promise<ProjectTask> {
  return request<ProjectTask>(
    `/projects/${projectId}/tasks/${taskId}`,
    {
      method: 'PATCH',
      body: JSON.stringify(update),
    },
  )
}

export function deleteProjectTask(
  projectId: number,
  taskId: number,
): Promise<void> {
  return request<void>(
    `/projects/${projectId}/tasks/${taskId}`,
    {
      method: 'DELETE',
    },
  )
}

export function getProjectMilestones(
  projectId: number,
): Promise<ProjectMilestone[]> {
  return request<ProjectMilestone[]>(
    `/projects/${projectId}/milestones`,
  )
}

export function createProjectMilestone(
  projectId: number,
  payload: {
    title: string
    description?: string | null
    target_date?: string | null
  },
): Promise<ProjectMilestone> {
  return request<ProjectMilestone>(
    `/projects/${projectId}/milestones`,
    {
      method: 'POST',
      body: JSON.stringify(payload),
    },
  )
}

export function updateProjectMilestone(
  projectId: number,
  milestoneId: number,
  update: {
    title?: string
    description?: string | null
    status?: ProjectMilestoneStatus
    target_date?: string | null
  },
): Promise<ProjectMilestone> {
  return request<ProjectMilestone>(
    `/projects/${projectId}/milestones/${milestoneId}`,
    {
      method: 'PATCH',
      body: JSON.stringify(update),
    },
  )
}

export function deleteProjectMilestone(
  projectId: number,
  milestoneId: number,
): Promise<void> {
  return request<void>(
    `/projects/${projectId}/milestones/${milestoneId}`,
    {
      method: 'DELETE',
    },
  )
}

export function getProjectMessages(
  projectId: number,
): Promise<ProjectMessage[]> {
  return request<ProjectMessage[]>(
    `/projects/${projectId}/messages`,
  )
}

export function sendProjectMessage(
  projectId: number,
  content: string,
): Promise<ProjectChatResponse> {
  return request<ProjectChatResponse>(
    `/projects/${projectId}/chat`,
    {
      method: 'POST',
      body: JSON.stringify({ content }),
    },
  )
}
