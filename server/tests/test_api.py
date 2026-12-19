import pytest
from fastapi.testclient import TestClient

import backend


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr("database.DB_PATH", tmp_path / "test.db")
    with TestClient(backend.app) as test_client:
        yield test_client


@pytest.fixture
def fake_agent(monkeypatch):
    calls = []

    def run_agent(code, language, function_name, **kwargs):
        calls.append({"name": function_name, "code": code, **kwargs})
        if function_name == "explodes":
            raise ValueError("LLM Generation Failed: boom")
        return {
            "complexity_estimate": "O(1)",
            "plain_english_explanation": "ok",
            "issues": [],
            "quality_score": 9,
        }

    monkeypatch.setattr(backend, "run_agent", run_agent)
    return calls


def test_analyze_reviews_every_function(client, fake_agent):
    code = "def a():\n    return missing\n\n\ndef explodes():\n    return 1\n"
    response = client.post("/analyze", json={"code": code, "language": "python"})
    assert response.status_code == 200
    first, second = response.json()["results"]

    assert first["meta"]["function_name"] == "a"
    assert first["analysis"]["quality_score"] == 9
    # Failed reviews keep the same meta shape, so the client can show them.
    assert second["meta"]["function_name"] == "explodes"
    assert "boom" in second["error"]["message"]

    lint_for_a = next(c for c in fake_agent if c["name"] == "a")["linter_errors"]
    assert len(lint_for_a) == 1
    assert "F821" in lint_for_a[0]


def test_wrong_language_is_a_client_error(client, fake_agent):
    response = client.post("/analyze", json={"code": "def f(:\n ]]]\n", "language": "java"})
    assert response.status_code == 422


def test_feedback_rejects_invalid_rating(client):
    body = {"function_name": "f", "code": "x", "explanation": "y", "rating": 0}
    assert client.post("/feedback", json=body).status_code == 422


def test_feedback_is_stored(client):
    body = {"function_name": "f", "code": "x", "explanation": "y", "rating": 1}
    assert client.post("/feedback", json=body).status_code == 200
