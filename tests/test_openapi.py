from fastapi.testclient import TestClient

from app.main import app


def test_employee_registration_requires_bearer_in_main_app():
    client = TestClient(app)
    operation = client.get("/openapi.json").json()["paths"]["/auth/register"]["post"]
    assert operation["security"] == [{"HTTPBearer": []}]
    assert "201" in operation["responses"]
    response = client.post("/auth/register", json={})
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_search_openapi_parameters():
    response = TestClient(app).get("/openapi.json")
    assert response.status_code == 200
    search = response.json()["paths"]["/file/search"]["get"]
    assert {param["name"] for param in search["parameters"]} == {
        "query", "initial_top_k", "final_top_k", "threshold"
    }
