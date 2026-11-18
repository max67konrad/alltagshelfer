from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import require_auth
from app.database import get_db
from app.models import (
    Idea,
    Project,
    ResearchRun,
    ResearchSource,
)
from app.schemas import (
    ResearchRequest,
    ResearchRunRead,
)
from app.services.ai import (
    AIServiceError,
    build_idea_context,
    summarize_research,
)
from app.services.research import (
    ResearchServiceError,
    collect_research_results,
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


def _idea_research_context(
    idea: Idea,
) -> str:
    return build_idea_context({
        "title": idea.title,
        "original_text": idea.original_text,
        "summary": idea.summary,
        "problem": idea.problem,
        "solution": idea.solution,
        "mvp": idea.mvp,
        "difficulties": idea.difficulties,
        "next_steps": idea.next_steps,
    })


def _project_research_context(
    project: Project,
) -> str:
    return "\n".join(
        [
            f"Projekt: {project.title}",
            f"Beschreibung: {project.description or '(leer)'}",
            f"Ziel: {project.goal or '(leer)'}",
            f"Status: {project.status}",
        ]
    )


def _run_research(
    *,
    db: Session,
    context: str,
    default_query: str,
    payload: ResearchRequest,
    idea_id: int | None = None,
    project_id: int | None = None,
) -> ResearchRun:
    query = (
        payload.query.strip()
        if payload.query
        and payload.query.strip()
        else default_query.strip()
    )

    if len(query) < 2:
        raise HTTPException(
            status_code=422,
            detail="Research query is too short",
        )

    deep = payload.mode == "deep"

    try:
        results = collect_research_results(
            query,
            deep=deep,
        )
    except ResearchServiceError as exc:
        raise HTTPException(
            status_code=502,
            detail="Web search unavailable",
        ) from exc

    if not results:
        raise HTTPException(
            status_code=502,
            detail="No web results found",
        )

    sources = [
        {
            "title": result.title,
            "url": result.url,
            "snippet": result.snippet,
        }
        for result in results
    ]

    try:
        summary = summarize_research(
            context,
            query,
            sources,
            deep=deep,
        )
    except AIServiceError as exc:
        raise HTTPException(
            status_code=502,
            detail="AI research summary unavailable",
        ) from exc

    run = ResearchRun(
        idea_id=idea_id,
        project_id=project_id,
        mode=payload.mode,
        query=query,
        summary=summary,
    )

    db.add(run)
    db.flush()

    for source in sources:
        db.add(
            ResearchSource(
                research_run_id=run.id,
                title=source["title"],
                url=source["url"],
                snippet=source["snippet"],
            )
        )

    db.commit()
    db.refresh(run)

    return run


@router.get(
    "/ideas/{idea_id}/research",
    response_model=list[ResearchRunRead],
    tags=["research"],
)
def list_idea_research(
    idea_id: int,
    db: DbSession,
):
    if db.get(Idea, idea_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Idea not found",
        )

    return db.scalars(
        select(ResearchRun)
        .where(
            ResearchRun.idea_id == idea_id
        )
        .order_by(
            ResearchRun.created_at.desc(),
            ResearchRun.id.desc(),
        )
    ).all()


@router.post(
    "/ideas/{idea_id}/research",
    response_model=ResearchRunRead,
    tags=["research"],
)
def research_idea(
    idea_id: int,
    payload: ResearchRequest,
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

    default_query = (
        f"{idea.title} {idea.original_text[:500]}"
    )

    return _run_research(
        db=db,
        context=_idea_research_context(idea),
        default_query=default_query,
        payload=payload,
        idea_id=idea.id,
    )


@router.get(
    "/projects/{project_id}/research",
    response_model=list[ResearchRunRead],
    tags=["research"],
)
def list_project_research(
    project_id: int,
    db: DbSession,
):
    if db.get(Project, project_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Project not found",
        )

    return db.scalars(
        select(ResearchRun)
        .where(
            ResearchRun.project_id == project_id
        )
        .order_by(
            ResearchRun.created_at.desc(),
            ResearchRun.id.desc(),
        )
    ).all()


@router.post(
    "/projects/{project_id}/research",
    response_model=ResearchRunRead,
    tags=["research"],
)
def research_project(
    project_id: int,
    payload: ResearchRequest,
    db: DbSession,
):
    project = db.get(
        Project,
        project_id,
    )

    if project is None:
        raise HTTPException(
            status_code=404,
            detail="Project not found",
        )

    default_query = " ".join(
        part
        for part in [
            project.title,
            project.description or "",
        ]
        if part
    )[:1000]

    return _run_research(
        db=db,
        context=_project_research_context(project),
        default_query=default_query,
        payload=payload,
        project_id=project.id,
    )
