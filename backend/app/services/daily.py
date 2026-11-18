"""Small compatibility helpers. Does not migrate/delete any user content."""
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models import Project

INBOX_PROJECT_TITLE = "Alltagshelfer · Persönliche Aufgaben"

def get_or_create_inbox_project(db: Session) -> Project:
    # A hidden project because v0.12 tasks have a required project_id FK.
    project = db.scalar(select(Project).where(Project.title == INBOX_PROJECT_TITLE).limit(1))
    if project is None:
        project = Project(title=INBOX_PROJECT_TITLE, description="Technische Sammlung fuer projektfreie Aufgaben.", status="active")
        db.add(project)
        db.flush()
    return project
