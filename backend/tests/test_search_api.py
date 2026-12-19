"""The search API, through the FastAPI test client, on the test database.

The vectors are made by one round of the embedding worker, with the real
model of the image.
"""

import subprocess
import sys

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.db import SessionLocal, engine
from app.embedding_worker import run_round
from app.main import app

FIELDS = {"id", "title", "author", "category", "published_at", "snippet", "score"}

ARTICLES = [
    (
        "Tuning PostgreSQL",
        "Query optimization starts with reading the plan of a slow statement. "
        "An index on the filtered column often removes a full table scan.",
        "Backend",
    ),
    (
        "Deploying with Kubernetes",
        "A rolling update replaces the pods one by one, so the service keeps "
        "answering while a new version of the container image goes out.",
        "DevOps",
    ),
    (
        "State in React",
        "A component renders again when its state changes. Keeping the state "
        "close to where it is used makes the user interface easier to follow.",
        "Frontend",
    ),
    (
        "Fine-tuning a language model",
        "Training a neural network on a small set of examples adapts a large "
        "language model to one task without training it from the start.",
        "AI/ML",
    ),
]


def add_article(title: str, content: str, category: str = "Backend") -> int:
    with engine.begin() as conn:
        return conn.execute(
            text(
                "INSERT INTO articles (title, content, author, category, published_at) "
                "VALUES (:title, :content, 'Ito', :category, now()) RETURNING id"
            ),
            {"title": title, "content": content, "category": category},
        ).scalar_one()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def articles() -> dict[str, int]:
    """4 articles with their vectors. title -> id."""
    ids = {title: add_article(title, content, category) for title, content, category in ARTICLES}
    with SessionLocal() as session:
        assert run_round(session) == 4
    return ids


def search(client: TestClient, q: str, mode: str) -> list[dict]:
    response = client.get("/search", params={"q": q, "mode": mode})
    assert response.status_code == 200, response.text
    return response.json()["items"]


@pytest.mark.parametrize("mode", ["semantic", "keyword"])
def test_each_result_has_the_7_fields_and_no_other(
    client: TestClient, articles: dict[str, int], mode: str
) -> None:
    items = search(client, "query optimization", mode)

    assert items
    for item in items:
        assert set(item) == FIELDS
        assert "content" not in item
        assert item["published_at"].endswith("+09:00")


def test_snippet_is_the_first_200_characters_of_the_body(client: TestClient) -> None:
    body = "kubernetes " * 30
    add_article("Long", body)

    items = search(client, "kubernetes", "keyword")

    assert items[0]["snippet"] == body[:200]


def test_semantic_is_the_default_mode_and_orders_by_score(
    client: TestClient, articles: dict[str, int]
) -> None:
    response = client.get("/search", params={"q": "how to make a slow database faster"})

    assert response.status_code == 200
    items = response.json()["items"]
    # No cutoff by score: every article that has a vector comes back.
    assert len(items) == 4
    scores = [item["score"] for item in items]
    assert scores == sorted(scores, reverse=True)
    assert items[0]["id"] == articles["Tuning PostgreSQL"]


def test_semantic_does_not_find_an_article_with_no_vector_yet(
    client: TestClient, articles: dict[str, int]
) -> None:
    # Made after the round of the worker: it has no vector.
    new_id = add_article("Indexes in PostgreSQL", "How a database index is built.")

    items = search(client, "database index", "semantic")

    assert new_id not in [item["id"] for item in items]
    assert len(items) == 4


def test_keyword_orders_by_score(client: TestClient) -> None:
    in_title = add_article("Kubernetes in production", "A short body about clusters.")
    in_body = add_article("Clusters", "This body names kubernetes once, among other words.")
    add_article("React", "Nothing about containers here.")

    items = search(client, "kubernetes", "keyword")

    # The title has more weight than the body.
    assert [item["id"] for item in items] == [in_title, in_body]
    scores = [item["score"] for item in items]
    assert scores == sorted(scores, reverse=True)


def test_at_most_10_results(client: TestClient) -> None:
    for n in range(12):
        add_article(f"Article {n}", "This body is about kubernetes.")

    assert len(search(client, "kubernetes", "keyword")) == 10


def test_keyword_finds_another_form_of_the_words(
    client: TestClient, articles: dict[str, int]
) -> None:
    # The body has "Query optimization"; the query has other forms and another order.
    items = search(client, "optimizing queries", "keyword")

    assert [item["id"] for item in items] == [articles["Tuning PostgreSQL"]]


def test_keyword_with_a_japanese_query_finds_nothing(
    client: TestClient, articles: dict[str, int]
) -> None:
    assert search(client, "クエリの最適化", "keyword") == []


def test_unknown_mode_is_422(client: TestClient) -> None:
    response = client.get("/search", params={"q": "kubernetes", "mode": "hybrid"})

    assert response.status_code == 422


def test_empty_query_is_422(client: TestClient) -> None:
    assert client.get("/search", params={"q": ""}).status_code == 422


def test_search_does_not_import_the_code_that_writes_articles() -> None:
    """In a new Python process, so that the other tests' imports do not count."""
    code = (
        "import sys\n"
        "import app.presentation.search\n"
        "writers = [\n"
        "    'app.infrastructure.article_repository',\n"
        "    'app.application.articles.usecases',\n"
        "    'app.presentation.articles',\n"
        "    'app.embedding_worker',\n"
        "    'app.seed',\n"
        "]\n"
        "loaded = [name for name in writers if name in sys.modules]\n"
        "assert 'app.infrastructure.search' in sys.modules\n"
        "assert not loaded, loaded\n"
    )

    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=120
    )

    assert result.returncode == 0, result.stderr
