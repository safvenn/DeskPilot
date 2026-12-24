from fastapi.testclient import TestClient

from app.main import app


def test_search_openapi_parameters():
    response = TestClient(app).get("/openapi.json")
    assert response.status_code == 200
    search = response.json()["paths"]["/file/search"]["get"]
    assert {param["name"] for param in search["parameters"]} == {
        "query", "initial_top_k", "final_top_k", "threshold"
    }
