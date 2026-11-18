from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.auth import require_auth
from app.database import get_db
from app.models import Category, Idea, IdeaTag, Tag
from app.schemas import (
    CategoryRead,
    IdeaRead,
    IdeaTagsUpdate,
    IdeaUpdate,
    TagRead,
)


router = APIRouter(
    dependencies=[
        Depends(require_auth)
    ]
)


@router.get(
    "/categories",
    response_model=list[CategoryRead],
)
def list_categories(
    db: Session = Depends(get_db),
):
    return db.execute(
        select(Category)
        .order_by(Category.name)
    ).scalars().all()


@router.get(
    "/tags",
    response_model=list[TagRead],
)
def list_tags(
    db: Session = Depends(get_db),
):
    return db.execute(
        select(Tag)
        .order_by(Tag.name)
    ).scalars().all()


@router.patch(
    "/ideas/{idea_id}",
    response_model=IdeaRead,
)
def update_idea(
    idea_id: int,
    payload: IdeaUpdate,
    db: Session = Depends(get_db),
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

    data = payload.model_dump(
        exclude_unset=True
    )

    if (
        "category_id" in data
        and data["category_id"] is not None
    ):
        category = db.get(
            Category,
            data["category_id"],
        )

        if category is None:
            raise HTTPException(
                status_code=400,
                detail="Category not found",
            )

    for field, value in data.items():
        setattr(
            idea,
            field,
            value,
        )

    db.commit()
    db.refresh(idea)

    return idea


@router.get(
    "/ideas/{idea_id}/tags",
    response_model=list[TagRead],
)
def get_idea_tags(
    idea_id: int,
    db: Session = Depends(get_db),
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

    return db.execute(
        select(Tag)
        .join(
            IdeaTag,
            IdeaTag.tag_id == Tag.id,
        )
        .where(
            IdeaTag.idea_id == idea_id
        )
        .order_by(Tag.name)
    ).scalars().all()


@router.put(
    "/ideas/{idea_id}/tags",
    response_model=list[TagRead],
)
def replace_idea_tags(
    idea_id: int,
    payload: IdeaTagsUpdate,
    db: Session = Depends(get_db),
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

    normalized_tags: list[str] = []

    for raw_tag in payload.tags:
        name = (
            raw_tag
            .strip()
            .lower()
        )

        if not name:
            continue

        if len(name) > 30:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Tags dürfen maximal "
                    "30 Zeichen lang sein."
                ),
            )

        if name not in normalized_tags:
            normalized_tags.append(name)

    if len(normalized_tags) > 10:
        raise HTTPException(
            status_code=400,
            detail=(
                "Maximal 10 Tags "
                "pro Idee."
            ),
        )

    db.execute(
        delete(IdeaTag)
        .where(
            IdeaTag.idea_id == idea_id,
            IdeaTag.source == "manual",
        )
    )

    for name in normalized_tags:
        tag = db.scalar(
            select(Tag)
            .where(
                Tag.name == name
            )
        )

        if tag is None:
            tag = Tag(
                name=name
            )

            db.add(tag)
            db.flush()

        existing_link = db.scalar(
            select(IdeaTag)
            .where(
                IdeaTag.idea_id == idea_id,
                IdeaTag.tag_id == tag.id,
            )
        )

        if existing_link is None:
            db.add(
                IdeaTag(
                    idea_id=idea_id,
                    tag_id=tag.id,
                    source="manual",
                )
            )
        else:
            existing_link.source = "manual"

    db.commit()

    return db.execute(
        select(Tag)
        .join(
            IdeaTag,
            IdeaTag.tag_id == Tag.id,
        )
        .where(
            IdeaTag.idea_id == idea_id
        )
        .order_by(Tag.name)
    ).scalars().all()
