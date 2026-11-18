export interface Idea {
  id: number
  title: string
  original_text: string
  summary: string | null
  problem: string | null
  solution: string | null
  mvp: string | null
  difficulties: string | null
  next_steps: string | null
  status: string
  source: string
  created_at: string
  updated_at: string
  category_id: number | null
  is_favorite: boolean
}

export interface IdeaMessage {
  id: number
  idea_id: number
  role: 'user' | 'assistant'
  content: string
  created_at: string
}

export interface IdeaChatResponse {
  user_message: IdeaMessage
  assistant_message: IdeaMessage
}

export interface User {
  id: number
  username: string
}

export type IdeaStatus =
  | 'inbox'
  | 'developing'
  | 'implementing'
  | 'done'
  | 'archived'

export interface Category {
  id: number
  name: string
  slug: string
}

export interface Tag {
  id: number
  name: string
}

export type IdeaAIMode =
  | 'develop'
  | 'critique'
  | 'mvp'
  | 'technical'
  | 'effort'
  | 'business'
  | 'plan'
  | 'document'
  | 'news'

export interface IdeaAIOutput {
  id: number
  idea_id: number
  mode: IdeaAIMode
  content: string
  created_at: string
}

export interface IdeaSearchMatch {
  idea: Idea
  score: number
  reason: string
}

export type ProjectStatus =
  | 'planning'
  | 'active'
  | 'paused'
  | 'done'
  | 'archived'

export interface Project {
  id: number
  title: string
  description: string | null
  goal: string | null
  status: ProjectStatus
  source_idea_id: number | null
  idea_ids: number[]
  task_total: number
  task_done: number
  progress_percent: number
  milestone_total: number
  milestone_done: number
  created_at: string
  updated_at: string
}

export type ResearchMode =
  | 'quick'
  | 'deep'

export interface ResearchSource {
  id: number
  title: string
  url: string
  snippet: string | null
}

export interface ResearchRun {
  id: number
  idea_id: number | null
  project_id: number | null
  mode: ResearchMode
  query: string
  summary: string
  created_at: string
  sources: ResearchSource[]
}

export interface DailyRecap {
  content: string
  new_ideas: number
  changed_ideas: number
  active_projects: number
  due_tasks: number
  overdue_tasks: number
  active_reminders: number
  created_at: string
}

export type ProjectTaskStatus =
  | 'todo'
  | 'doing'
  | 'done'
  | 'archived'

export type ProjectTaskPriority =
  | 'low'
  | 'normal'
  | 'high'

export interface ProjectTask {
  id: number
  project_id: number
  milestone_id: number | null
  title: string
  description: string | null
  status: ProjectTaskStatus
  priority: ProjectTaskPriority
  due_date: string | null
  completed_at: string | null
  created_at: string
  updated_at: string
}

export type ProjectMilestoneStatus =
  | 'open'
  | 'done'

export interface ProjectMilestone {
  id: number
  project_id: number
  title: string
  description: string | null
  status: ProjectMilestoneStatus
  target_date: string | null
  created_at: string
  updated_at: string
}

export interface ProjectMessage {
  id: number
  project_id: number
  role: 'user' | 'assistant'
  content: string
  created_at: string
}

export interface ProjectActionResult {
  action:
    | 'create_task'
    | 'create_milestone'
    | 'create_note'
    | 'create_decision'
    | 'create_calendar_event'
    | 'create_reminder'
    | 'create_idea'
    | 'create_project'
  status: 'created' | 'already_done' | 'failed'
  entity_type: string | null
  entity_id: number | null
  title: string
  message: string
  url: string | null
}

export interface ProjectChatResponse {
  user_message: ProjectMessage
  assistant_message: ProjectMessage
  executed_actions: ProjectActionResult[]
}

export interface GlobalTask extends ProjectTask {
  project_title: string
  milestone_title: string | null
}

export interface Note {
  id: number
  project_id: number | null
  title: string
  content: string
  is_pinned: boolean
  created_at: string
  updated_at: string
}

export interface ProjectDecision {
  id: number
  project_id: number
  title: string
  decision: string
  reason: string | null
  created_at: string
  updated_at: string
}

export type ReminderStatus =
  | 'pending'
  | 'done'
  | 'cancelled'
  | 'archived'

export type ReminderRepeat =
  | 'daily'
  | 'weekly'
  | 'monthly'

export interface Reminder {
  id: number
  title: string
  message: string | null
  due_at: string
  repeat_rule: ReminderRepeat | null
  status: ReminderStatus
  task_id: number | null
  project_id: number | null
  idea_id: number | null
  last_delivered_at: string | null
  created_at: string
  updated_at: string
}

export type MemoryKind =
  | 'idea'
  | 'project'
  | 'task'
  | 'note'
  | 'decision'
  | 'business'
  | 'event'
  | 'reminder'
  | 'plan'
  | 'document'
  | 'news'

export interface MemorySearchResult {
  kind: MemoryKind
  id: number
  title: string
  snippet: string
  path: string
  score: number
}

export interface MemoryAskResponse {
  answer: string
  sources: MemorySearchResult[]
}

export type BusinessTechnicalLevel =
  | 'low'
  | 'medium'
  | 'high'

export type BusinessMarketScope =
  | 'germany'
  | 'europe'
  | 'global'

export type BusinessOpportunityStatus =
  | 'new'
  | 'saved'
  | 'rejected'
  | 'converted'

export type BusinessRecommendation =
  | 'pursue'
  | 'watch'
  | 'skip'

export type BusinessAIMode =
  | 'scalability'
  | 'implementation'
  | 'validation'
  | 'competition'

export interface BusinessProfile {
  id: number
  preferred_types: string[]
  goals: string[]
  budget_max: number | null
  hours_per_week: number | null
  technical_level: BusinessTechnicalLevel
  market_scope: BusinessMarketScope
  interests: string | null
  avoid_topics: string | null
  created_at: string
  updated_at: string
}

export interface BusinessSource {
  id: number
  title: string
  url: string
  snippet: string | null
}

export interface BusinessOpportunity {
  id: number
  title: string
  tagline: string
  problem: string
  solution: string
  target_customer: string
  monetization: string
  differentiation: string
  technical_approach: string
  mvp: string
  validation_steps: string
  strengths: string
  risks: string
  recommendation: BusinessRecommendation
  recommendation_reason: string
  difficulty_score: number
  effort_score: number
  start_capital_score: number
  scalability_score: number
  market_potential_score: number
  monetization_score: number
  competition_score: number
  automation_score: number
  time_to_revenue_score: number
  personal_fit_score: number
  total_score: number
  source: string
  evidence_level: string
  evidence_summary: string | null
  status: BusinessOpportunityStatus
  radar_run_id: number | null
  linked_idea_id: number | null
  created_at: string
  updated_at: string
  radar_sources: BusinessSource[]
}

export interface BusinessRadarRun {
  id: number
  focus: string | null
  query: string
  summary: string
  created_at: string
  sources: BusinessSource[]
}

export interface BusinessRadarResponse {
  run: BusinessRadarRun
  opportunities: BusinessOpportunity[]
}

export interface BusinessAIOutput {
  id: number
  opportunity_id: number
  mode: BusinessAIMode
  content: string
  created_at: string
  sources: BusinessSource[]
}

export type NewsTopic =
  | 'germany'
  | 'world'
  | 'tech'
  | 'ai'
  | 'business'

export type NewsBriefLength =
  | 'compact'
  | 'normal'
  | 'detailed'

export interface NewsPreference {
  id: number
  topics: NewsTopic[]
  custom_interests: string | null
  brief_time: string
  brief_length: NewsBriefLength
  telegram_enabled: boolean
  timezone: string
  last_telegram_brief_at: string | null
  created_at: string
  updated_at: string
}

export interface NewsItem {
  id: number
  news_run_id: number
  category: NewsTopic
  headline: string
  summary: string
  bullet_points: string[]
  detail_summary: string | null
  why_relevant: string | null
  importance_score: number
  personal_relevance_score: number
  tags: string[]
  source_title: string
  source_url: string
  source_snippet: string | null
  source_published_at: string | null
  fetched_at: string
}

export interface NewsRun {
  id: number
  overview: string
  categories: NewsTopic[]
  created_at: string
  items: NewsItem[]
}

export interface DailyBriefV06 {
  id: number
  date_key: string
  content: string
  news_run_id: number | null
  task_count: number
  overdue_count: number
  reminder_count: number
  inbox_count: number
  active_project_count: number
  created_at: string
}

export interface CalendarPreference {
  id: number
  timezone: string
  day_start: string
  day_end: string
  default_focus_minutes: number
  default_external_calendar_id: number | null
  created_at: string
  updated_at: string
}

export interface CalendarEvent {
  id: number
  title: string
  description: string | null
  start_at: string
  end_at: string
  all_day: boolean
  location: string | null
  source: string
  external_id: string | null
  integration_id: number | null
  external_calendar_id: number | null
  external_calendar_name: string | null
  read_only: boolean
  project_id: number | null
  project_title: string | null
  task_id: number | null
  task_title: string | null
  created_at: string
  updated_at: string
}

export interface CalendarIntegration {
  id: number
  provider: string
  label: string
  server_url: string
  username: string
  enabled: boolean
  sync_interval_minutes: number
  lookback_days: number
  lookahead_days: number
  last_sync_at: string | null
  last_success_at: string | null
  last_error: string | null
  created_at: string
  updated_at: string
}

export interface ExternalCalendar {
  id: number
  integration_id: number
  name: string
  enabled: boolean
  writable: boolean
  is_default_target: boolean
  last_seen_at: string | null
}

export interface CalendarSyncResult {
  calendars: number
  events_seen: number
  events_created: number
  events_updated: number
  events_removed: number
}

export type DayPlanKind =
  | 'task'
  | 'focus'
  | 'break'
  | 'note'

export interface DayPlanItem {
  start: string
  end: string
  title: string
  kind: DayPlanKind
  reason: string
  task_id: number | null
  project_id: number | null
}

export interface DayPlan {
  id: number
  date_key: string
  summary: string
  items: DayPlanItem[]
  created_at: string
  updated_at: string
}

export interface CalendarDay {
  date_key: string
  events: CalendarEvent[]
  tasks: GlobalTask[]
  reminders: Reminder[]
  plan: DayPlan | null
}


export interface KnowledgeDocument {
  id: number
  title: string
  original_filename: string
  mime_type: string | null
  size_bytes: number
  sha256: string
  status: string
  summary: string | null
  project_id: number | null
  project_title: string | null
  chunk_count: number
  created_at: string
  updated_at: string
}

export interface KnowledgeDocumentDetail extends KnowledgeDocument {
  preview: string
}

export interface DocumentAskSource {
  chunk_index: number
  excerpt: string
}

export interface DocumentAskResponse {
  answer: string
  sources: DocumentAskSource[]
}

export interface CentralAssistantAction {
  action: string
  status: string
  entity_type: string | null
  entity_id: number | null
  title: string
  message: string
  url: string | null
}

export interface AssistantConfirmation {
  id: number
  status: string
  action_type: string
  entity_type: string
  entity_id: number
  title: string
  prompt: string
  expires_at: string
}

export interface CentralAssistantMessage {
  id: number
  role: 'user' | 'assistant'
  content: string
  sources: MemorySearchResult[]
  actions: CentralAssistantAction[]
  confirmation: AssistantConfirmation | null
  created_at: string
}

export interface AssistantConversation {
  id: number
  title: string
  created_at: string
  updated_at: string
  message_count: number
}

export interface CentralAssistantChatResponse {
  conversation_id: number
  user_message: CentralAssistantMessage
  assistant_message: CentralAssistantMessage
}

export interface HomelabIntegration {
  id: number
  provider: string
  label: string
  base_url: string
  token_id: string
  verify_ssl: boolean
  enabled: boolean
  last_success_at: string | null
  last_error: string | null
  created_at: string
  updated_at: string
}

export interface HomelabServiceConfig {
  id: number
  name: string
  url: string
  kind: string
  enabled: boolean
  timeout_seconds: number
  allow_insecure_tls: boolean
  created_at: string
  updated_at: string
}

export interface HomelabConfig {
  proxmox: HomelabIntegration | null
  services: HomelabServiceConfig[]
}

export interface HomelabNode {
  node: string
  status: string
  cpu_ratio: number
  cpu_cores: number
  memory_used: number
  memory_total: number
  memory_ratio: number
  disk_used: number
  disk_total: number
  disk_ratio: number
  uptime: number
}

export interface HomelabGuest {
  vmid: number
  name: string
  type: 'qemu' | 'lxc'
  node: string
  status: string
  cpu_ratio: number
  cpu_cores: number
  memory_used: number
  memory_total: number
  memory_ratio: number
  disk_used: number
  disk_total: number
  uptime: number
  template: boolean
}

export interface HomelabStorage {
  storage: string
  node: string
  status: string
  used: number
  total: number
  usage_ratio: number
}

export interface HomelabServiceStatus {
  id: number
  name: string
  url: string
  kind: string
  status: 'online' | 'degraded' | 'offline'
  http_status: number | null
  latency_ms: number
  error: string | null
}

export interface HomelabOverview {
  proxmox: {
    connected: boolean
    version: string | null
    nodes: HomelabNode[]
    guests: HomelabGuest[]
    storages: HomelabStorage[]
    error: string | null
    last_success_at: string | null
  }
  services: HomelabServiceStatus[]
  generated_at: string
}
