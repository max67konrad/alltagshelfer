from datetime import datetime
import os
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import require_auth
from app.database import get_db
from app.models import Idea, IdeaAIOutput, Project
from app.schemas import (
    IdeaAIMode,
    IdeaAIOutputRead,
    IdeaAIRunRequest,
    IdeaRead,
    IdeaSearchMatch,
    IdeaSearchRequest,
    AssistantActionRequest,
    AssistantActionResponse,
)
from app.services.action_intent import plan_explicit_actions
from app.services.project_actions import execute_project_actions, format_action_results
from app.services.ai import (
    AIServiceError,
    rank_ideas,
    rank_similar_ideas,
    run_idea_mode,
)


router = APIRouter(
    dependencies=[
        Depends(require_auth)
    ],
)

DbSession = Annotated[
    Session,
    Depends(get_db),
]


def _idea_context(
    idea: Idea,
) -> dict[str, str | None]:
    return {
        "title": idea.title,
        "original_text": idea.original_text,
        "summary": idea.summary,
        "problem": idea.problem,
        "solution": idea.solution,
        "mvp": idea.mvp,
        "difficulties": idea.difficulties,
        "next_steps": idea.next_steps,
    }


def _idea_candidate(
    idea: Idea,
) -> dict[str, object]:
    tags = ", ".join(
        sorted(
            link.tag.name
            for link in idea.tag_links
            if link.tag is not None
        )
    )

    return {
        "id": idea.id,
        "title": idea.title[:200],
        "original_text": idea.original_text[:600],
        "summary": (idea.summary or "")[:350],
        "category": (
            idea.category.name
            if idea.category is not None
            else ""
        ),
        "tags": tags,
    }


def _search_score(
    idea: Idea,
    query: str,
) -> int:
    normalized = " ".join(
        query.lower().split()
    )
    tokens = [
        token
        for token in normalized.split(" ")
        if token
    ]

    if not tokens:
        return 0

    tag_text = " ".join(
        link.tag.name
        for link in idea.tag_links
        if link.tag is not None
    ).lower()

    category_text = (
        idea.category.name.lower()
        if idea.category is not None
        else ""
    )

    fields = [
        (idea.title.lower(), 7),
        (idea.original_text.lower(), 5),
        ((idea.summary or "").lower(), 4),
        ((idea.problem or "").lower(), 3),
        ((idea.solution or "").lower(), 3),
        ((idea.mvp or "").lower(), 3),
        ((idea.difficulties or "").lower(), 2),
        ((idea.next_steps or "").lower(), 2),
        (tag_text, 6),
        (category_text, 4),
    ]

    score = 0

    for text, weight in fields:
        if not text:
            continue

        if normalized in text:
            score += weight * 4

        for token in tokens:
            if token in text:
                score += weight

    return score


@router.get(
    "/search/ideas",
    response_model=list[IdeaRead],
    tags=["search"],
)
def search_ideas(
    db: DbSession,
    q: str = Query(
        min_length=2,
        max_length=500,
    ),
    include_archived: bool = Query(False),
):
    statement = select(Idea)

    if not include_archived:
        statement = statement.where(
            Idea.status != "archived"
        )

    ideas = list(
        db.scalars(
            statement
            .order_by(
                Idea.created_at.desc()
            )
            .limit(500)
        ).all()
    )

    ranked = [
        (
            _search_score(idea, q),
            idea,
        )
        for idea in ideas
    ]

    ranked = [
        item
        for item in ranked
        if item[0] > 0
    ]

    ranked.sort(
        key=lambda item: (
            item[0],
            item[1].created_at,
        ),
        reverse=True,
    )

    return [
        idea
        for _, idea in ranked[:50]
    ]


@router.post(
    "/search/ideas/ai",
    response_model=list[IdeaSearchMatch],
    tags=["search"],
)
def semantic_search_ideas(
    payload: IdeaSearchRequest,
    db: DbSession,
):
    statement = select(Idea)

    if not payload.include_archived:
        statement = statement.where(
            Idea.status != "archived"
        )

    ideas = list(
        db.scalars(
            statement
            .order_by(
                Idea.created_at.desc()
            )
            .limit(50)
        ).all()
    )

    if not ideas:
        return []

    candidates = [
        _idea_candidate(idea)
        for idea in ideas
    ]

    try:
        ranking = rank_ideas(
            payload.query,
            candidates,
        )
    except AIServiceError as exc:
        raise HTTPException(
            status_code=502,
            detail="AI search unavailable",
        ) from exc

    by_id = {
        idea.id: idea
        for idea in ideas
    }

    return [
        IdeaSearchMatch(
            idea=IdeaRead.model_validate(
                by_id[match.idea_id]
            ),
            score=match.score,
            reason=match.reason,
        )
        for match in ranking
        if match.idea_id in by_id
    ]


@router.get(
    "/ideas/{idea_id}/ai",
    response_model=list[IdeaAIOutputRead],
    tags=["assistant"],
)
def list_idea_ai_outputs(
    idea_id: int,
    db: DbSession,
):
    idea = db.get(
        Idea,
        idea_id,
    )

    if idea is None:
        raise HTTPException(
            status_code=404,
            detail="Idea not found",
        )

    return db.scalars(
        select(IdeaAIOutput)
        .where(
            IdeaAIOutput.idea_id == idea_id
        )
        .order_by(
            IdeaAIOutput.created_at.desc(),
            IdeaAIOutput.id.desc(),
        )
    ).all()


@router.post(
    "/ideas/{idea_id}/ai/{mode}",
    response_model=IdeaAIOutputRead,
    tags=["assistant"],
)
def run_idea_ai_mode(
    idea_id: int,
    mode: IdeaAIMode,
    payload: IdeaAIRunRequest,
    db: DbSession,
):
    idea = db.get(
        Idea,
        idea_id,
    )

    if idea is None:
        raise HTTPException(
            status_code=404,
            detail="Idea not found",
        )

    try:
        content = run_idea_mode(
            _idea_context(idea),
            mode,
            payload.instruction,
        )
    except AIServiceError as exc:
        raise HTTPException(
            status_code=502,
            detail="AI service unavailable",
        ) from exc

    output = IdeaAIOutput(
        idea_id=idea.id,
        mode=mode,
        content=content,
    )

    db.add(output)
    db.commit()
    db.refresh(output)

    return output


@router.get(
    "/ideas/{idea_id}/similar",
    response_model=list[IdeaSearchMatch],
    tags=["assistant"],
)
def find_similar_ideas(
    idea_id: int,
    db: DbSession,
):
    target = db.get(
        Idea,
        idea_id,
    )

    if target is None:
        raise HTTPException(
            status_code=404,
            detail="Idea not found",
        )

    ideas = list(
        db.scalars(
            select(Idea)
            .where(
                Idea.id != idea_id,
                Idea.status != "archived",
            )
            .order_by(
                Idea.created_at.desc()
            )
            .limit(50)
        ).all()
    )

    if not ideas:
        return []

    try:
        ranking = rank_similar_ideas(
            _idea_candidate(target),
            [
                _idea_candidate(idea)
                for idea in ideas
            ],
        )
    except AIServiceError as exc:
        raise HTTPException(
            status_code=502,
            detail="AI similarity search unavailable",
        ) from exc

    by_id = {
        idea.id: idea
        for idea in ideas
    }

    return [
        IdeaSearchMatch(
            idea=IdeaRead.model_validate(
                by_id[match.idea_id]
            ),
            score=match.score,
            reason=match.reason,
        )
        for match in ranking
        if match.idea_id in by_id
    ]


@router.post(
    "/assistant/actions",
    response_model=AssistantActionResponse,
    tags=["assistant"],
)
def execute_assistant_action(
    payload: AssistantActionRequest,
    db: DbSession,
):
    project = None
    if payload.project_id is not None:
        project = db.get(Project, payload.project_id)
        if project is None:
            raise HTTPException(status_code=404, detail="Project not found")

    timezone_name = os.getenv("ASSISTANT_TIMEZONE", "Europe/Berlin")
    try:
        local_tz = ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError:
        timezone_name = "Europe/Berlin"
        local_tz = ZoneInfo(timezone_name)

    plan = plan_explicit_actions(
        [],
        payload.content.strip(),
        now_local=datetime.now(local_tz).isoformat(timespec="minutes"),
        timezone_name=timezone_name,
    )

    if not plan.actions:
        raise HTTPException(
            status_code=422,
            detail=(
                "Aktion nicht sicher erkannt. Beispiele: "
                "'Erinnere mich morgen um 18 Uhr daran, das Backup zu prüfen' "
                "oder 'Leg nächsten Samstag von 14 bis 16 Uhr einen Testtermin an'."
            ),
        )

    results = execute_project_actions(
        db,
        project,
        payload.content.strip(),
        plan.actions,
    )

    return AssistantActionResponse(
        message=format_action_results(results),
        executed_actions=results,
    )
