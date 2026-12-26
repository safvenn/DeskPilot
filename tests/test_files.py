from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import pymupdf
import pytest
from fastapi.testclient import TestClient
from qdrant_client import models

from app.main import app


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("QDRANT_URL", "https://example.invalid")
    monkeypatch.setenv("QDRANT_API_KEY", "test")
    with (
        patch("app.rag.dependencies.injection.QdrantClient") as factory,
        patch("app.main.Reranker", return_value=None),
    ):
        db = factory.return_value
        with TestClient(app) as client:
            yield client, db
        db.close.assert_called_once()


def pdf(text="DeskPilot handbook"):
    with pymupdf.open() as doc:
        doc.new_page().insert_text((50, 50), text)
        return doc.tobytes()


def test_document_flow(api):
    client, db = api
    files = {"file": ("guide.pdf", pdf())}
    assert client.post("/RAG/file/upload", files=files).json()["status"] == "processed"
    point, = db.upsert.call_args.kwargs["points"]
    assert point.payload["source"] == "guide.pdf"
    assert point.payload["page_content"] == "DeskPilot handbook"
    assert set(point.vector) == {"dense", "sparse"}
    assert client.post("/RAG/upload", files=files).status_code == 409
    db.upsert.assert_called_once()
    assert client.get("/RAG/file/show").json() == {"files": ["guide.pdf"], "total_files": 1}

    db.query_points.return_value.points = [
        models.ScoredPoint(id=point.id, score=0.8, version=1, payload=point.payload)
    ]
    hits = client.get("/RAG/retrieve_search", params={"query": "handbook", "initial_top_k": 2}).json()
    assert hits[0]["payload"]["source"] == "guide.pdf"
    assert db.query_points.call_args.kwargs["limit"] == 2
    assert client.delete("/RAG/file/delete", params={"filename": "guide.pdf"}).status_code == 200
    selector = db.delete.call_args.kwargs["points_selector"]
    assert selector.filter.must[0].match.value == "guide.pdf"
    assert client.get("/RAG/file/show").json()["files"] == []


def test_invalid_input(api):
    client, db = api
    for name, data, status in [
        ("bad.txt", b"abc", 415),
        ("empty.csv", b"col1,col2\n", 400),
        ("bad.csv", b"col1\n\xff", 400),
        ("../bad.pdf", b"abc", 400),
        ("broken.pdf", b"abc", 400),
        ("empty.pdf", pdf(""), 400),
    ]:
        assert client.post("/RAG/upload", files={"file": (name, data)}).status_code == status
    assert client.get("/RAG/file/show").json()["total_files"] == 0
    assert not list(Path("uploads").iterdir())
    assert client.get("/RAG/retrieve_search", params={"query": " "}).status_code == 400
    db.upsert.assert_not_called()
    db.query_points.assert_not_called()


def test_storage_failures(api):
    client, db = api
    files = {"file": ("guide.pdf", pdf())}
    db.upsert.side_effect = RuntimeError()
    assert client.post("/RAG/upload", files=files).status_code == 500
    assert not list(Path("uploads").iterdir())
    assert client.get("/RAG/file/show").json()["files"] == []
    db.upsert.side_effect = None
    assert client.post("/RAG/upload", files=files).status_code == 200
    db.delete.side_effect = RuntimeError()
    assert client.delete("/RAG/delete?filename=guide.pdf").status_code == 500
    assert client.get("/RAG/file/show").json()["files"] == ["guide.pdf"]


def test_reference_file_api(api):
    client, db = api
    files = {"file": ("staff.csv", b"name,role\nAda,Engineer\nMax,Designer\n")}
    assert client.post("/file/upload", files=files).json() == {
        "msg": "Successfully added documents to vector store"
    }
    folder, = Path("uploads").iterdir()
    datetime.strptime(folder.name, "%Y-%m-%d_%H-%M-%S_%f")
    assert (folder / "staff.csv").read_bytes() == files["file"][1]
    first, second = db.upsert.call_args.kwargs["points"]
    assert first.payload["source"] == first.payload["source_file"] == "staff.csv"
    assert first.payload["file_type"] == "csv"
    assert "Ada" in first.payload["page_content"]
    assert "Max" in second.payload["page_content"]
    assert client.post("/file/upload", files=files).status_code == 404
    db.upsert.assert_called_once()
    assert client.post("/file/upload", files={"file": ("guide.pdf", pdf())}).status_code == 200
    assert client.get("/file/show").json() == {"files": ["guide.pdf", "staff.csv"], "total_files": 2}
    assert client.delete("/file/delete?filename=staff.csv").status_code == 200
    assert not folder.exists()
    assert client.get("/file/show").json()["files"] == ["guide.pdf"]
    assert client.delete("/file/delete?filename=staff.csv").status_code == 404
    db.delete.assert_called_once()


def test_retrieval_limits_and_errors(api):
    client, db = api
    url = "/RAG/retrieve_search"
    db.query_points.return_value.points = [
        models.ScoredPoint(id=i, score=0.9, version=1, payload={"page_content": str(i)})
        for i in range(2)
    ]
    params = {"query": "test", "final_top_k": 1}
    response = client.get(url, params=params)
    assert response.json() == [{"id": 0, "score": 0.9, "payload": {"page_content": "0"}}]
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
        response = client.get("/RAG/retrieve_search?query=test&rerank=true&final_top_k=1")
    assert response.json() == [
        {"id": 1, "score": 0.9, "rerank_score": 0.7, "payload": {"page_content": "1"}}
    ]
