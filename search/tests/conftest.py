from datetime import UTC, datetime

import numpy as np
import pytest

from app.config import settings
from app.lancedb_store import ArticleStore


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "lancedb_path", str(tmp_path / "lance"))
    return ArticleStore.create()


@pytest.fixture
def vector():
    values = np.zeros(settings.embedding_dim, dtype=np.float32)
    values[0] = 1
    return values


@pytest.fixture
def article(vector):
    return {
        "article_id": 7,
        "title": "PostgreSQL",
        "author": "Alice",
        "category": "Backend",
        "published_at": datetime(2026, 12, 19, 18, tzinfo=UTC),
        "content_snippet": "replication slots",
        "content_hash": "sample",
        "vector": vector.tolist(),
    }
