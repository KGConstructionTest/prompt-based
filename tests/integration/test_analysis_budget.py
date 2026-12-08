from unittest.mock import Mock

import requests

from prompt_based.app import create_app
from prompt_based.domain import processing_budget as budget


def test_expired_total_budget_returns_504_without_another_generation(monkeypatch, tmp_path):
    clock = [100.0]
    monkeypatch.setattr(budget, "monotonic", lambda: clock[0])
    monkeypatch.setenv("OLLAMA_TIMEOUT_SECONDS", "20")
    monkeypatch.setenv("ANALYZE_LOG_PATH", str(tmp_path / "analysis.jsonl"))
    monkeypatch.setenv("OLLAMA_JSONL_PATH", str(tmp_path / "responses.jsonl"))
    calls = []

    def post(url, *, json, timeout):
        calls.append(timeout)
        clock[0] += 21
        response = Mock(status_code=200)
        response.json.return_value = {"response": "invalid RDF"}
        return response

    monkeypatch.setattr(requests, "post", post)
    response = create_app().test_client().post("/analyze", json={"text": "A generic source."})
    assert response.status_code == 504
    assert "shared processing budget" in response.get_json()["details"]
    assert calls == [20]
    assert budget.request_timeout(60) == 60
