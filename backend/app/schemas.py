from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class IdeaCreate(BaseModel):
    original_text: str = Field(
        min_length=3,
        max_length=10000
    )

    title: str | None = Field(
        default=None,
        max_length=200
    )

    source: Literal["web", "telegram"] = "web"


class IdeaRead(BaseModel):
    id: int
    title: str
    original_text: str

    summary: str | None
    problem: str | None
    solution: str | None
    mvp: str | None
    difficulties: str | None
    next_steps: str | None

    status: str
    source: str
    category_id: int | None = None
    is_favorite: bool = False

    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )


class IdeaChatRequest(BaseModel):
    content: str = Field(
        min_length=1,
        max_length=5000
    )


class IdeaMessageRead(BaseModel):
    id: int
    idea_id: int
    role: Literal["user", "assistant"]
    content: str
    created_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )


class IdeaChatResponse(BaseModel):
    user_message: IdeaMessageRead
    assistant_message: IdeaMessageRead


class LoginRequest(BaseModel):
    username: str = Field(
        min_length=1,
        max_length=50
    )

    password: str = Field(
        min_length=8,
        max_length=200
    )


class UserRead(BaseModel):
    id: int
    username: str

    model_config = ConfigDict(
        from_attributes=True
    )


IdeaStatus = Literal[
    "inbox",
    "developing",
    "implementing",
    "done",
    "archived",
]


class CategoryRead(BaseModel):
    model_config = ConfigDict(
        from_attributes=True
    )

    id: int
    name: str
    slug: str


class TagRead(BaseModel):
    model_config = ConfigDict(
        from_attributes=True
    )

    id: int
    name: str


class IdeaUpdate(BaseModel):
    status: IdeaStatus | None = None
    is_favorite: bool | None = None
    category_id: int | None = None


class IdeaTagsUpdate(BaseModel):
    tags: list[str]


IdeaAIMode = Literal[
    "develop",
    "critique",
    "mvp",
    "technical",
    "effort",
    "business",
    "plan",
    "document",
]


class IdeaAIRunRequest(BaseModel):
    instruction: str | None = Field(
        default=None,
        max_length=2000,
    )


class IdeaAIOutputRead(BaseModel):
    id: int
    idea_id: int
    mode: IdeaAIMode
    content: str
    created_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )


class IdeaSearchRequest(BaseModel):
    query: str = Field(
        min_length=2,
        max_length=1000,
    )
    include_archived: bool = False


class IdeaSearchMatch(BaseModel):
    idea: IdeaRead
    score: int = Field(
        ge=0,
        le=100,
    )
    reason: str


ProjectStatus = Literal[
    "planning",
    "active",
    "paused",
    "done",
    "archived",
]


class ProjectCreate(BaseModel):
    title: str = Field(
        min_length=2,
        max_length=200,
    )
    description: str | None = Field(
        default=None,
        max_length=10000,
    )
    goal: str | None = Field(
        default=None,
        max_length=10000,
    )


class ProjectUpdate(BaseModel):
    title: str | None = Field(
        default=None,
        min_length=2,
        max_length=200,
    )
    description: str | None = Field(
        default=None,
        max_length=10000,
    )
    goal: str | None = Field(
        default=None,
        max_length=10000,
    )
    status: ProjectStatus | None = None


class ProjectRead(BaseModel):
    id: int
    title: str
    description: str | None
    goal: str | None
    status: ProjectStatus
    source_idea_id: int | None
    idea_ids: list[int]
    task_total: int = 0
    task_done: int = 0
    progress_percent: int = 0
    milestone_total: int = 0
    milestone_done: int = 0
    created_at: datetime
    updated_at: datetime


TaskStatus = Literal[
    "todo",
    "doing",
    "done",
    "archived",
]

TaskPriority = Literal[
    "low",
    "normal",
    "high",
]


class ProjectTaskCreate(BaseModel):
    title: str = Field(
        min_length=1,
        max_length=300,
    )
    description: str | None = Field(
        default=None,
        max_length=5000,
    )
    priority: TaskPriority = "normal"
    due_date: datetime | None = None
    milestone_id: int | None = None


class ProjectTaskUpdate(BaseModel):
    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=300,
    )
    description: str | None = Field(
        default=None,
        max_length=5000,
    )
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    due_date: datetime | None = None
    milestone_id: int | None = None


class ProjectTaskRead(BaseModel):
    id: int
    project_id: int
    milestone_id: int | None
    title: str
    description: str | None
    status: TaskStatus
    priority: TaskPriority
    due_date: datetime | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )


MilestoneStatus = Literal[
    "open",
    "done",
]


class ProjectMilestoneCreate(BaseModel):
    title: str = Field(
        min_length=1,
        max_length=200,
    )
    description: str | None = Field(
        default=None,
        max_length=5000,
    )
    target_date: datetime | None = None


class ProjectMilestoneUpdate(BaseModel):
    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=200,
    )
    description: str | None = Field(
        default=None,
        max_length=5000,
    )
    status: MilestoneStatus | None = None
    target_date: datetime | None = None


class ProjectMilestoneRead(BaseModel):
    id: int
    project_id: int
    title: str
    description: str | None
    status: MilestoneStatus
    target_date: datetime | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )


class ProjectChatRequest(BaseModel):
    content: str = Field(
        min_length=1,
        max_length=5000,
    )


class ProjectMessageRead(BaseModel):
    id: int
    project_id: int
    role: Literal["user", "assistant"]
    content: str
    created_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )


ProjectActionType = Literal[
    "create_task",
    "create_milestone",
    "create_note",
    "create_decision",
    "create_calendar_event",
    "create_reminder",
    "create_idea",
    "create_project",
]


class ProjectActionSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: ProjectActionType
    title: str | None = None
    description: str | None = None
    content: str | None = None
    priority: TaskPriority | None = None
    due_at: str | None = None
    target_at: str | None = None
    start_at: str | None = None
    end_at: str | None = None
    all_day: bool | None = None
    location: str | None = None
    message: str | None = None
    repeat_rule: Literal["daily", "weekly", "monthly"] | None = None
    decision: str | None = None
    reason: str | None = None
    original_text: str | None = None
    goal: str | None = None


class ProjectActionPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actions: list[ProjectActionSpec] = Field(default_factory=list, max_length=5)


class ProjectActionResultRead(BaseModel):
    action: ProjectActionType
    status: Literal["created", "already_done", "failed"]
    entity_type: str | None = None
    entity_id: int | None = None
    title: str
    message: str
    url: str | None = None


class ProjectChatResponse(BaseModel):
    user_message: ProjectMessageRead
    assistant_message: ProjectMessageRead
    executed_actions: list[ProjectActionResultRead] = Field(default_factory=list)


class AssistantActionRequest(BaseModel):
    content: str = Field(min_length=1, max_length=5000)
    project_id: int | None = None


class AssistantActionResponse(BaseModel):
    message: str
    executed_actions: list[ProjectActionResultRead] = Field(default_factory=list)


ResearchMode = Literal[
    "quick",
    "deep",
]


class ResearchRequest(BaseModel):
    mode: ResearchMode = "quick"
    query: str | None = Field(
        default=None,
        max_length=1000,
    )


class ResearchSourceRead(BaseModel):
    id: int
    title: str
    url: str
    snippet: str | None

    model_config = ConfigDict(
        from_attributes=True
    )


class ResearchRunRead(BaseModel):
    id: int
    idea_id: int | None
    project_id: int | None
    mode: ResearchMode
    query: str
    summary: str
    created_at: datetime
    sources: list[ResearchSourceRead]

    model_config = ConfigDict(
        from_attributes=True
    )


class TranscriptionRead(BaseModel):
    text: str


class DailyRecapRead(BaseModel):
    content: str
    new_ideas: int
    changed_ideas: int
    active_projects: int
    due_tasks: int = 0
    overdue_tasks: int = 0
    active_reminders: int = 0
    created_at: datetime


class GlobalTaskCreate(ProjectTaskCreate):
    project_id: int | None = None


class GlobalTaskRead(ProjectTaskRead):
    project_title: str
    milestone_title: str | None = None


class NoteCreate(BaseModel):
    title: str = Field(
        min_length=1,
        max_length=200,
    )
    content: str = Field(
        default="",
        max_length=20000,
    )
    project_id: int | None = None
    is_pinned: bool = False


class NoteUpdate(BaseModel):
    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=200,
    )
    content: str | None = Field(
        default=None,
        max_length=20000,
    )
    project_id: int | None = None
    is_pinned: bool | None = None


class NoteRead(BaseModel):
    id: int
    project_id: int | None
    title: str
    content: str
    is_pinned: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )


class ProjectDecisionCreate(BaseModel):
    title: str = Field(
        min_length=1,
        max_length=200,
    )
    decision: str = Field(
        min_length=1,
        max_length=10000,
    )
    reason: str | None = Field(
        default=None,
        max_length=10000,
    )


class ProjectDecisionRead(BaseModel):
    id: int
    project_id: int
    title: str
    decision: str
    reason: str | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )


ReminderStatus = Literal[
    "pending",
    "done",
    "cancelled",
    "archived",
]

ReminderRepeat = Literal[
    "daily",
    "weekly",
    "monthly",
]


class ReminderCreate(BaseModel):
    title: str = Field(
        min_length=1,
        max_length=200,
    )
    message: str | None = Field(
        default=None,
        max_length=5000,
    )
    due_at: datetime
    repeat_rule: ReminderRepeat | None = None
    task_id: int | None = None
    project_id: int | None = None
    idea_id: int | None = None


class ReminderUpdate(BaseModel):
    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=200,
    )
    message: str | None = Field(
        default=None,
        max_length=5000,
    )
    due_at: datetime | None = None
    repeat_rule: ReminderRepeat | None = None
    status: ReminderStatus | None = None


class ReminderRead(BaseModel):
    id: int
    title: str
    message: str | None
    due_at: datetime
    repeat_rule: ReminderRepeat | None
    status: ReminderStatus
    task_id: int | None
    project_id: int | None
    idea_id: int | None
    last_delivered_at: datetime | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )


MemoryKind = Literal[
    "idea",
    "project",
    "task",
    "note",
    "decision",
    "business",
    "event",
    "reminder",
    "plan",
    "document",
    "news",
]


class MemorySearchResult(BaseModel):
    kind: MemoryKind
    id: int
    title: str
    snippet: str
    path: str
    score: int = Field(
        ge=0,
        le=100,
    )


class MemoryAskRequest(BaseModel):
    query: str = Field(
        min_length=2,
        max_length=2000,
    )


class MemoryAskResponse(BaseModel):
    answer: str
    sources: list[MemorySearchResult]


BusinessTechnicalLevel = Literal[
    "low",
    "medium",
    "high",
]

BusinessMarketScope = Literal[
    "germany",
    "europe",
    "global",
]

BusinessOpportunityStatus = Literal[
    "new",
    "saved",
    "rejected",
    "converted",
]

BusinessRecommendation = Literal[
    "pursue",
    "watch",
    "skip",
]

BusinessAIMode = Literal[
    "scalability",
    "implementation",
    "validation",
    "competition",
]


class BusinessProfileRead(BaseModel):
    id: int
    preferred_types: list[str]
    goals: list[str]
    budget_max: int | None
    hours_per_week: int | None
    technical_level: BusinessTechnicalLevel
    market_scope: BusinessMarketScope
    interests: str | None
    avoid_topics: str | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )


class BusinessProfileUpdate(BaseModel):
    preferred_types: list[str] | None = None
    goals: list[str] | None = None
    budget_max: int | None = Field(
        default=None,
        ge=0,
        le=1_000_000,
    )
    hours_per_week: int | None = Field(
        default=None,
        ge=1,
        le=168,
    )
    technical_level: BusinessTechnicalLevel | None = None
    market_scope: BusinessMarketScope | None = None
    interests: str | None = Field(
        default=None,
        max_length=5000,
    )
    avoid_topics: str | None = Field(
        default=None,
        max_length=5000,
    )


class BusinessGenerateRequest(BaseModel):
    focus: str | None = Field(
        default=None,
        max_length=2000,
    )
    count: int = Field(
        default=4,
        ge=1,
        le=6,
    )


class BusinessRadarRequest(BaseModel):
    focus: str = Field(
        min_length=2,
        max_length=2000,
    )
    count: int = Field(
        default=4,
        ge=1,
        le=5,
    )


class BusinessSourceRead(BaseModel):
    id: int
    title: str
    url: str
    snippet: str | None

    model_config = ConfigDict(
        from_attributes=True
    )


class BusinessOpportunityRead(BaseModel):
    id: int
    title: str
    tagline: str
    problem: str
    solution: str
    target_customer: str
    monetization: str
    differentiation: str
    technical_approach: str
    mvp: str
    validation_steps: str
    strengths: str
    risks: str
    recommendation: BusinessRecommendation
    recommendation_reason: str
    difficulty_score: int
    effort_score: int
    start_capital_score: int
    scalability_score: int
    market_potential_score: int
    monetization_score: int
    competition_score: int
    automation_score: int
    time_to_revenue_score: int
    personal_fit_score: int
    total_score: float
    source: str
    evidence_level: str
    evidence_summary: str | None
    status: BusinessOpportunityStatus
    radar_run_id: int | None
    linked_idea_id: int | None
    created_at: datetime
    updated_at: datetime
    radar_sources: list[BusinessSourceRead] = Field(default_factory=list)

    model_config = ConfigDict(
        from_attributes=True
    )


class BusinessOpportunityUpdate(BaseModel):
    status: BusinessOpportunityStatus


class BusinessRadarRunRead(BaseModel):
    id: int
    focus: str | None
    query: str
    summary: str
    created_at: datetime
    sources: list[BusinessSourceRead]

    model_config = ConfigDict(
        from_attributes=True
    )


class BusinessRadarResponse(BaseModel):
    run: BusinessRadarRunRead
    opportunities: list[BusinessOpportunityRead]


class BusinessAIOutputRead(BaseModel):
    id: int
    opportunity_id: int
    mode: BusinessAIMode
    content: str
    created_at: datetime
    sources: list[BusinessSourceRead] = Field(default_factory=list)

    model_config = ConfigDict(
        from_attributes=True
    )


NewsTopic = Literal["germany", "world", "tech", "ai", "business"]
NewsBriefLength = Literal["compact", "normal", "detailed"]


class NewsPreferenceRead(BaseModel):
    id: int
    topics: list[NewsTopic]
    custom_interests: str | None
    brief_time: str
    brief_length: NewsBriefLength
    telegram_enabled: bool
    timezone: str
    last_telegram_brief_at: datetime | None
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class NewsPreferenceUpdate(BaseModel):
    topics: list[NewsTopic] | None = None
    custom_interests: str | None = Field(default=None, max_length=5000)
    brief_time: str | None = Field(default=None, pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    brief_length: NewsBriefLength | None = None
    telegram_enabled: bool | None = None
    timezone: str | None = Field(default=None, max_length=64)


class NewsRefreshRequest(BaseModel):
    topics: list[NewsTopic] | None = None


class NewsItemRead(BaseModel):
    id: int
    news_run_id: int
    category: NewsTopic
    headline: str
    summary: str
    bullet_points: list[str]
    detail_summary: str | None
    why_relevant: str | None
    importance_score: int = Field(ge=1, le=10)
    personal_relevance_score: int = Field(ge=1, le=10)
    tags: list[str]
    source_title: str
    source_url: str
    source_snippet: str | None
    source_published_at: str | None
    fetched_at: datetime
    model_config = ConfigDict(from_attributes=True)


class NewsRunRead(BaseModel):
    id: int
    overview: str
    categories: list[NewsTopic]
    created_at: datetime
    items: list[NewsItemRead]
    model_config = ConfigDict(from_attributes=True)


class DailyBriefCreate(BaseModel):
    refresh_news: bool = False


class DailyBriefRead(BaseModel):
    id: int
    date_key: str
    content: str
    news_run_id: int | None
    task_count: int
    overdue_count: int
    reminder_count: int
    inbox_count: int
    active_project_count: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


CalendarEventSource = Literal[
    "manual",
    "planner",
    "import",
    "apple",
    "google",
]


class CalendarPreferenceRead(BaseModel):
    id: int
    timezone: str
    day_start: str
    day_end: str
    default_focus_minutes: int
    default_external_calendar_id: int | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CalendarPreferenceUpdate(BaseModel):
    timezone: str | None = Field(default=None, max_length=64)
    day_start: str | None = Field(
        default=None,
        pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$",
    )
    day_end: str | None = Field(
        default=None,
        pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$",
    )
    default_focus_minutes: int | None = Field(
        default=None,
        ge=15,
        le=240,
    )
    default_external_calendar_id: int | None = None


class CalendarIntegrationCreate(BaseModel):
    username: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=4, max_length=300)
    label: str = Field(default="iCloud", min_length=1, max_length=100)


class CalendarIntegrationUpdate(BaseModel):
    label: str | None = Field(default=None, min_length=1, max_length=100)
    enabled: bool | None = None
    sync_interval_minutes: int | None = Field(default=None, ge=1, le=1440)


class CalendarIntegrationRead(BaseModel):
    id: int
    provider: str
    label: str
    server_url: str
    username: str
    enabled: bool
    sync_interval_minutes: int
    lookback_days: int
    lookahead_days: int
    last_sync_at: datetime | None
    last_success_at: datetime | None
    last_error: str | None
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class ExternalCalendarRead(BaseModel):
    id: int
    integration_id: int
    name: str
    enabled: bool
    writable: bool
    is_default_target: bool
    last_seen_at: datetime | None
    model_config = ConfigDict(from_attributes=True)


class ExternalCalendarUpdate(BaseModel):
    enabled: bool | None = None
    is_default_target: bool | None = None


class CalendarSyncRead(BaseModel):
    calendars: int
    events_seen: int
    events_created: int
    events_updated: int
    events_removed: int


class CalendarEventCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    description: str | None = Field(default=None, max_length=10000)
    start_at: datetime
    end_at: datetime
    all_day: bool = False
    location: str | None = Field(default=None, max_length=300)
    project_id: int | None = None
    task_id: int | None = None
    external_calendar_id: int | None = None


class CalendarEventUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    description: str | None = Field(default=None, max_length=10000)
    start_at: datetime | None = None
    end_at: datetime | None = None
    all_day: bool | None = None
    location: str | None = Field(default=None, max_length=300)
    project_id: int | None = None
    task_id: int | None = None


class CalendarEventRead(BaseModel):
    id: int
    title: str
    description: str | None
    start_at: datetime
    end_at: datetime
    all_day: bool
    location: str | None
    source: str
    external_id: str | None
    integration_id: int | None = None
    external_calendar_id: int | None = None
    external_calendar_name: str | None = None
    read_only: bool = False
    project_id: int | None
    project_title: str | None = None
    task_id: int | None
    task_title: str | None = None
    created_at: datetime
    updated_at: datetime


DayPlanKind = Literal[
    "task",
    "focus",
    "break",
    "note",
]


class DayPlanItemRead(BaseModel):
    start: str
    end: str
    title: str
    kind: DayPlanKind
    reason: str
    task_id: int | None = None
    project_id: int | None = None


class DayPlanRequest(BaseModel):
    date_key: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    instruction: str | None = Field(default=None, max_length=3000)


class DayPlanRead(BaseModel):
    id: int
    date_key: str
    summary: str
    items: list[DayPlanItemRead]
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CalendarDayRead(BaseModel):
    date_key: str
    events: list[CalendarEventRead]
    tasks: list[GlobalTaskRead]
    reminders: list[ReminderRead]
    plan: DayPlanRead | None


class DocumentRead(BaseModel):
    id: int
    title: str
    original_filename: str
    mime_type: str | None
    size_bytes: int
    sha256: str
    status: str
    summary: str | None
    project_id: int | None
    project_title: str | None = None
    chunk_count: int = 0
    created_at: datetime
    updated_at: datetime


class DocumentDetailRead(DocumentRead):
    preview: str


class DocumentUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    project_id: int | None = None


class DocumentSummaryRead(BaseModel):
    id: int
    summary: str


class DocumentAskRequest(BaseModel):
    query: str = Field(min_length=2, max_length=2000)


class DocumentAskSource(BaseModel):
    chunk_index: int
    excerpt: str


class DocumentAskResponse(BaseModel):
    answer: str
    sources: list[DocumentAskSource]

class CentralAssistantChatRequest(BaseModel):
    content: str = Field(min_length=1, max_length=5000)
    project_id: int | None = None
    conversation_id: int | None = None
    # New chats are materialized only on first successful message.
    new_conversation: bool = False


class AssistantConversationRead(BaseModel):
    id: int
    title: str
    created_at: datetime
    updated_at: datetime
    message_count: int


class AssistantConversationRename(BaseModel):
    title: str = Field(min_length=1, max_length=160)


class AssistantExecutedActionRead(BaseModel):
    action: str
    status: str
    entity_type: str | None = None
    entity_id: int | None = None
    title: str
    message: str
    url: str | None = None


class AssistantConfirmationRead(BaseModel):
    id: int
    status: str = "pending"
    action_type: str
    entity_type: str
    entity_id: int
    title: str
    prompt: str
    expires_at: datetime


class CentralAssistantMessageRead(BaseModel):
    id: int
    role: Literal["user", "assistant"]
    content: str
    sources: list[MemorySearchResult] = Field(default_factory=list)
    actions: list[AssistantExecutedActionRead] = Field(default_factory=list)
    confirmation: AssistantConfirmationRead | None = None
    created_at: datetime


class CentralAssistantChatResponse(BaseModel):
    conversation_id: int
    user_message: CentralAssistantMessageRead
    assistant_message: CentralAssistantMessageRead
