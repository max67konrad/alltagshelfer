from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Response,
    status,
)
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.auth import require_auth
from app.database import get_db
from app.models import Idea, IdeaMessage
from app.schemas import (
    IdeaChatRequest,
    IdeaChatResponse,
    IdeaCreate,
    IdeaMessageRead,
    IdeaRead,
)
from app.services.ai import (
    AIServiceError,
    analyze_idea,
    continue_idea,
)


router = APIRouter(
    prefix="/ideas",
    tags=["ideas"],
    dependencies=[
        Depends(require_auth)
    ],
)


DbSession = Annotated[
    Session,
    Depends(get_db)
]


def generate_title(text: str) -> str:
    clean_text = " ".join(
        text.strip().split()
    )

    if len(clean_text) <= 80:
        return clean_text

    return clean_text[:77] + "..."


@router.post(
    "",
    response_model=IdeaRead,
    status_code=status.HTTP_201_CREATED
)
def create_idea(
    payload: IdeaCreate,
    db: DbSession
):
    title = (
        payload.title.strip()
        if payload.title
        else generate_title(
            payload.original_text
        )
    )

    idea = Idea(
        title=title,
        original_text=payload.original_text.strip(),
        source=payload.source
    )

    db.add(idea)
    db.commit()
    db.refresh(idea)

    return idea


@router.get(
    "",
    response_model=list[IdeaRead]
)
def list_ideas(
    db: DbSession
):
    statement = (
        select(Idea)
        .order_by(
            Idea.created_at.desc()
        )
    )

    return db.scalars(
        statement
    ).all()


@router.get(
    "/{idea_id}",
    response_model=IdeaRead
)
def get_idea(
    idea_id: int,
    db: DbSession
):
    idea = db.get(
        Idea,
        idea_id
    )

    if idea is None:
        raise HTTPException(
            status_code=404,
            detail="Idea not found"
        )

    return idea


@router.delete(
    "/{idea_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
def delete_idea(
    idea_id: int,
    db: DbSession
):
    idea = db.get(
        Idea,
        idea_id
    )

    if idea is None:
        raise HTTPException(
            status_code=404,
            detail="Idea not found"
        )

    db.delete(idea)
    db.commit()

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )


@router.post(
    "/{idea_id}/analyze",
    response_model=IdeaRead
)
def analyze_existing_idea(
    idea_id: int,
    db: DbSession
):
    idea = db.get(
        Idea,
        idea_id
    )

    if idea is None:
        raise HTTPException(
            status_code=404,
            detail="Idea not found"
        )

    try:
        analysis = analyze_idea(
            idea.original_text
        )

    except AIServiceError as exc:
        print(
            f"AI analysis failed: {exc}"
        )

        raise HTTPException(
            status_code=502,
            detail="AI service unavailable"
        )

    idea.title = analysis.title[:200]
    idea.summary = analysis.summary
    idea.problem = analysis.problem
    idea.solution = analysis.solution
    idea.mvp = analysis.mvp

    idea.difficulties = "\n".join(
        f"- {item}"
        for item in analysis.difficulties
    )

    idea.next_steps = "\n".join(
        f"{number}. {item}"
        for number, item in enumerate(
            analysis.next_steps,
            start=1
        )
    )

    db.commit()
    db.refresh(idea)

    return idea


@router.get(
    "/{idea_id}/messages",
    response_model=list[IdeaMessageRead]
)
def list_idea_messages(
    idea_id: int,
    db: DbSession
):
    idea = db.get(
        Idea,
        idea_id
    )

    if idea is None:
        raise HTTPException(
            status_code=404,
            detail="Idea not found"
        )

    statement = (
        select(IdeaMessage)
        .where(
            IdeaMessage.idea_id == idea_id
        )
        .order_by(
            IdeaMessage.id.asc()
        )
    )

    return db.scalars(
        statement
    ).all()


@router.post(
    "/{idea_id}/chat",
    response_model=IdeaChatResponse
)
def chat_with_idea(
    idea_id: int,
    payload: IdeaChatRequest,
    db: DbSession
):
    idea = db.get(
        Idea,
        idea_id
    )

    if idea is None:
        raise HTTPException(
            status_code=404,
            detail="Idea not found"
        )

    statement = (
        select(IdeaMessage)
        .where(
            IdeaMessage.idea_id == idea_id
        )
        .order_by(
            IdeaMessage.id.asc()
        )
    )

    history_rows = list(
        db.scalars(statement).all()
    )

    history = [
        {
            "role": message.role,
            "content": message.content,
        }
        for message in history_rows
    ]

    idea_context = {
        "title": idea.title,
        "original_text": idea.original_text,
        "summary": idea.summary,
        "problem": idea.problem,
        "solution": idea.solution,
        "mvp": idea.mvp,
        "difficulties": idea.difficulties,
        "next_steps": idea.next_steps,
    }

    try:
        assistant_text = continue_idea(
            idea_context=idea_context,
            history=history,
            user_message=payload.content.strip(),
        )

    except AIServiceError as exc:
        print(
            f"AI chat failed: {exc}"
        )

        raise HTTPException(
            status_code=502,
            detail="AI service unavailable"
        )

    user_message = IdeaMessage(
        idea_id=idea.id,
        role="user",
        content=payload.content.strip(),
    )

    assistant_message = IdeaMessage(
        idea_id=idea.id,
        role="assistant",
        content=assistant_text,
    )

    db.add_all(
        [
            user_message,
            assistant_message,
        ]
    )

    db.commit()

    db.refresh(user_message)
    db.refresh(assistant_message)

    return IdeaChatResponse(
        user_message=IdeaMessageRead.model_validate(
            user_message
        ),
        assistant_message=IdeaMessageRead.model_validate(
            assistant_message
        ),
    )
