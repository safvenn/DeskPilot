import os
from datetime import datetime
from types import SimpleNamespace
from uuid import uuid4

import psycopg
from pathlib import Path
from unittest.mock import patch

import pymupdf
import pytest
from fastapi.testclient import TestClient
from qdrant_client import models

from app.main import app
from app.auth.dependencies import get_current_user


UPLOADER = uuid4()
MIGRATION = Path(__file__).resolve().parents[1] / "supabase/migrations/20261225120000_rag_documents.sql"


@pytest.fixture
def catalog(monkeypatch):
    url = os.getenv("DESKPILOT_TEST_POSTGRES")
    if not url:
        pytest.skip("Requires isolated local PostgreSQL")
    with psycopg.connect(url) as conn, conn.transaction(force_rollback=True):
        # These Supabase objects are absent in an empty local PostgreSQL cluster.
        conn.execute("CREATE SCHEMA auth")
        conn.execute("CREATE TABLE auth.users (id uuid PRIMARY KEY)")
        conn.execute("INSERT INTO auth.users VALUES (%s)", (UPLOADER,))
        conn.execute("CREATE ROLE anon; CREATE ROLE authenticated")
        conn.execute(MIGRATION.read_text())
        from contextlib import contextmanager

        @contextmanager
        def connection():
            with conn.transaction():
                yield conn

        monkeypatch.setattr("app.rag.services.file_upload_serv.get_connection", connection)
        yield conn


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: {"role": "hr_admin", "user": SimpleNamespace(id=UPLOADER)})
    monkeypatch.setenv("QDRANT_URL", "https://example.invalid")
    monkeypatch.setenv("QDRANT_API_KEY", "test")
    with (
        patch("app.rag.dependencies.injection.QdrantClient") as factory,
        patch("app.main.Reranker", return_value=None),
        patch("app.main.create_llm", return_value=None),
    ):
        db = factory.return_value
        with TestClient(app) as client:
            yield client, db
        db.close.assert_called_once()


def pdf(text="DeskPilot handbook"):
    with pymupdf.open() as doc:
        doc.new_page().insert_text((50, 50), text)
        return doc.tobytes()


def test_document_flow(api, catalog):
    client, db = api
    files = {"file": ("guide.pdf", pdf())}
    assert client.post("/file/upload", files=files).json()["status"] == "Successfully added documents to vector store"
    point, = db.upsert.call_args.kwargs["points"]
    assert point.payload["source"] == "guide.pdf"
    assert point.payload["page_content"] == "DeskPilot handbook"
    assert set(point.vector) == {"dense", "sparse"}
    assert client.post("/file/upload", files=files).status_code == 409
    db.upsert.assert_called_once()
    listing = client.get("/file/show").json()
    assert listing["files"] == ["guide.pdf"] and listing["total_files"] == 1
    record, = listing["documents"]
    assert set(record) == {"id", "title", "uploaded_user", "created_at", "filename"}
    assert record["uploaded_user"] == str(UPLOADER)
    assert record["title"] == "guide" and record["filename"] == "guide.pdf"
    assert record["id"] == point.payload["document_id"]
    assert datetime.fromisoformat(record["created_at"]).tzinfo
    assert not Path("data").exists()

    db.query_points.return_value.points = [
        models.ScoredPoint(id=point.id, score=0.8, version=1, payload=point.payload)
    ]
    hits = client.get("/file/search", params={"query": "handbook", "initial_top_k": 2}).json()
    assert hits[0]["payload"]["source"] == "guide.pdf"
    assert db.query_points.call_args.kwargs["limit"] == 2
    assert client.delete("/file/delete", params={"filename": "guide.pdf"}).status_code == 200
    selector = db.delete.call_args.kwargs["points_selector"]
    assert selector.filter.must[0].match.value == "guide.pdf"
    assert client.get("/file/show").json()["files"] == []


def test_invalid_input(api, catalog):
    client, db = api
    for name, data, status in [
        ("bad.txt", b"abc", 415),
        ("empty.csv", b"col1,col2\n", 400),
        ("bad.csv", b"col1\n\xff", 400),
        ("../bad.pdf", b"abc", 400),
        ("broken.pdf", b"abc", 400),
        ("empty.pdf", pdf(""), 400),
    ]:
        assert client.post("/file/upload", files={"file": (name, data)}).status_code == status
    assert client.get("/file/show").json()["total_files"] == 0
    assert not Path("data").exists()
    assert client.get("/file/search", params={"query": " "}).status_code == 400
    db.upsert.assert_not_called()
    db.query_points.assert_not_called()


def test_storage_failures(api, catalog):
    client, db = api
    files = {"file": ("guide.pdf", pdf())}
    db.upsert.side_effect = RuntimeError()
    assert client.post("/file/upload", files=files).status_code == 500
    assert not Path("data").exists()
    assert client.get("/file/show").json()["files"] == []
    db.delete.assert_called_once()
    db.upsert.side_effect = None
    assert client.post("/file/upload", files=files).status_code == 200
    db.delete.side_effect = RuntimeError()
    assert client.delete("/file/delete?filename=guide.pdf").status_code == 500
    assert client.get("/file/show").json()["files"] == ["guide.pdf"]


def test_reference_file_api(api, catalog):
    client, db = api
    files = {"file": ("staff.csv", b"name,role\nAda,Engineer\nMax,Designer\n")}
    result = client.post("/file/upload", files=files, data={
        "title": "Staff Directory", "uploaded_user": str(uuid4())
    }).json()
    assert result["title"] == "Staff Directory"
    assert result["uploaded_user"] == str(UPLOADER)
    assert not Path("data").exists()
    first, second = db.upsert.call_args.kwargs["points"]
    assert first.payload["source"] == first.payload["source_file"] == "staff.csv"
    assert first.payload["file_type"] == "csv"
    assert "Ada" in first.payload["page_content"]
    assert "Max" in second.payload["page_content"]
    assert client.post("/file/upload", files=files).status_code == 409
    db.upsert.assert_called_once()
    assert client.post("/file/upload", files={"file": ("guide.pdf", pdf())}).status_code == 200
    listing = client.get("/file/show").json()
    assert listing["files"] == ["guide.pdf", "staff.csv"] and listing["total_files"] == 2
    assert client.delete("/file/delete?filename=staff.csv").status_code == 200
    assert not Path("data").exists()
    assert client.get("/file/show").json()["files"] == ["guide.pdf"]
    assert client.delete("/file/delete?filename=staff.csv").status_code == 404
    db.delete.assert_called_once()


def test_retrieval_limits_and_errors(api):
    client, db = api
    url = "/file/search"
    db.query_points.return_value.points = [
        models.ScoredPoint(id=i, score=0.9, version=1, payload={"page_content": str(i)})
        for i in range(2)
    ]
    params = {"query": "test", "final_top_k": 1}
    response = client.get(url, params=params)
    assert response.json() == [{"id": 0, "score": 0.9, "payload": {"page_content": "0"}, "rerank_score": None}]
    assert db.query_points.call_args.kwargs["limit"] == 30
    assert client.get(url, params={**params, "initial_top_k": 0}).status_code == 422
    db.query_points.side_effect = RuntimeError("private details")
    response = client.get(url, params=params)
    assert response.status_code == 500
    assert response.json() == {"detail": "Hybrid search failed"}


def test_optional_reranking(api):
    from unittest.mock import Mock
    from app.rag.dependencies.reranker import Reranker

    client, db = api
    db.query_points.return_value.points = [
        models.ScoredPoint(id=i, score=0.9, version=1, payload={"page_content": str(i)})
        for i in range(2)
    ]
    with patch.object(Reranker, "__init__", return_value=None):
        reranker = Reranker()
    reranker.model = Mock()
    reranker.model.predict.return_value = [0.1, 0.7]
    with patch.object(app.state.retriever, "reranker", reranker):
        response = client.get("/file/search?query=test&final_top_k=1")
    assert response.json() == [
        {"id": 1, "score": 1.7, "rerank_score": 1.7, "payload": {"page_content": "1"}}
    ]
