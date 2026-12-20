import subprocess
import sys
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app import main


@pytest.mark.parametrize("mode", ["semantic", "keyword"])
def test_search_contract(store, article, vector, monkeypatch, mode):
    store.upsert([article])
    store.refresh_fts()
    embed = Mock(return_value=vector)
    monkeypatch.setattr(main, "embed_query", embed)
    with TestClient(main.app) as client:
        response = client.get("/search", params={"q": "replication", "mode": mode})
    assert response.status_code == 200
    payload = response.json()
    score = payload["items"][0]["score"]
    assert isinstance(score, (float, int)) and score > 0
    assert payload == {"items": [{
        "id": 7,
        "title": "PostgreSQL",
        "author": "Alice",
        "category": "Backend",
        "published_at": "2026-12-20T03:00:00+09:00",
        "snippet": "replication slots",
        "score": score,
    }]}
    if mode == "semantic":
        embed.assert_called_once_with("replication")
        assert score == pytest.approx(1)
    else:
        embed.assert_not_called()


def test_cors_preflight(store):
    with TestClient(main.app) as client:
        headers = {"Access-Control-Request-Method": "GET"}
        origin = "http://localhost:3000"
        allowed = client.options("/search", headers={**headers, "Origin": origin})
        assert allowed.status_code == 200
        assert allowed.headers["access-control-allow-origin"] == origin
        denied = client.options("/search", headers={**headers, "Origin": "https://example.org"})
        assert denied.status_code == 400
        assert "access-control-allow-origin" not in denied.headers


def test_api_import_does_not_load_postgres_or_worker():
    # A clean interpreter avoids imports from the worker tests.
    subprocess.run([sys.executable, "-c", """
import sys
import app.main
for name in ("app.db", "app.cdc_worker", "psycopg", "sqlalchemy"):
    assert name not in sys.modules, name
"""], check=True)
