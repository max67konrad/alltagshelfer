from __future__ import annotations

import os
import unittest
from pathlib import Path

os.environ.setdefault("POSTGRES_USER", "test")
os.environ.setdefault("POSTGRES_PASSWORD", "test")
os.environ.setdefault("POSTGRES_DB", "test")
os.environ.setdefault("GROQ_API_KEY", "test")

import sqlalchemy
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

_real_create_engine = sqlalchemy.create_engine
sqlalchemy.create_engine = lambda *args, **kwargs: _real_create_engine("sqlite+pysqlite:///:memory:")
from app.database import Base
sqlalchemy.create_engine = _real_create_engine

from app.models import Document, DocumentChunk, Project
from app.services.documents import (
    format_project_document_context,
    project_document_hits,
)


class ProjectDocumentRetrievalTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite+pysqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.project = Project(
            title="Personal Assistant",
            description="Testprojekt",
            status="active",
        )
        self.db.add(self.project)
        self.db.flush()
        document = Document(
            title="Test Personal Assistant",
            original_filename="test.txt",
            stored_filename="test.txt",
            mime_type="text/plain",
            size_bytes=100,
            sha256="a" * 64,
            status="ready",
            extracted_text=(
                "Der interne Codename fuer den Server lautet Orion.\n\n"
                "Das Backup soll am Freitag geprueft werden."
            ),
            project_id=self.project.id,
        )
        self.db.add(document)
        self.db.flush()
        self.db.add_all([
            DocumentChunk(
                document_id=document.id,
                chunk_index=0,
                content="Der interne Codename fuer den Server lautet Orion.",
            ),
            DocumentChunk(
                document_id=document.id,
                chunk_index=1,
                content="Das Backup soll am Freitag geprueft werden.",
            ),
        ])
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_explicit_generic_document_request_loads_project_file(self):
        hits = project_document_hits(
            self.db,
            self.project.id,
            "überprüfe die datei die im projekt gespeichert ist",
        )
        self.assertGreaterEqual(len(hits), 1)
        context = format_project_document_context(hits)
        self.assertIn("Test Personal Assistant", context)
        self.assertIn("Orion", context)
        self.assertIn("[DOC", context)

    def test_content_question_retrieves_matching_chunk(self):
        hits = project_document_hits(
            self.db,
            self.project.id,
            "Wie lautet der interne Codename fuer den Server?",
        )
        self.assertGreaterEqual(len(hits), 1)
        self.assertIn("Orion", hits[0].content)

    def test_unrelated_question_does_not_dump_documents(self):
        hits = project_document_hits(
            self.db,
            self.project.id,
            "Welche Aufgabe soll ich als naechstes priorisieren?",
        )
        self.assertEqual(hits, [])


class ProjectIdeaRegressionTests(unittest.TestCase):
    def test_project_routes_use_idea_model_for_idea_lookup(self):
        route_path = Path(__file__).resolve().parents[1] / "app" / "routes" / "projects.py"
        source = route_path.read_text()
        self.assertNotIn("db.get(\n        Document,\n    Idea,", source)
        self.assertGreaterEqual(
            source.count("idea = db.get(\n        Idea,\n        idea_id,\n    )"),
            2,
        )


if __name__ == "__main__":
    unittest.main()
