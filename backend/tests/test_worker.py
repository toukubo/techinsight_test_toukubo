"""The embedding worker, one round at a time, with the real model of the image."""

from sqlalchemy import text

from app.db import SessionLocal, engine
from app.embedding_worker import run_round


def add_article(content: str, author: str = "Ito") -> int:
    with engine.begin() as conn:
        return conn.execute(
            text(
                "INSERT INTO articles (title, content, author, category, published_at) "
                "VALUES ('Title', :content, :author, 'Backend', now()) RETURNING id"
            ),
            {"content": content, "author": author},
        ).scalar_one()


def one_round() -> int:
    with SessionLocal() as session:
        return run_round(session)


def vector_rows() -> dict[int, tuple[str, str]]:
    """article_id -> (the saved hash, the vector as text)."""
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT article_id, content_hash, embedding::text "
                "FROM article_embeddings"
            )
        )
        return {row[0]: (row[1], row[2]) for row in rows}


def article_hashes() -> dict[int, str]:
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT id, content_hash FROM articles"))
        return {row[0]: row[1] for row in rows}


def test_round_fills_missing_vectors() -> None:
    first = add_article("PostgreSQL keeps the rows of a table in pages.")
    second = add_article("React renders a component again when its state changes.")

    assert one_round() == 2

    rows = vector_rows()
    hashes = article_hashes()
    assert set(rows) == {first, second}
    assert rows[first][0] == hashes[first]
    assert rows[second][0] == hashes[second]

    # Nothing is left for the next round.
    assert one_round() == 0


def test_body_edit_rebuilds_one_vector() -> None:
    # 2 articles with the same body: each has a vector row of its own.
    edited = add_article("Kubernetes replaces the pods one by one.")
    other = add_article("Kubernetes replaces the pods one by one.")
    assert one_round() == 2
    before = vector_rows()

    with engine.begin() as conn:
        conn.execute(
            text("UPDATE articles SET content = :content WHERE id = :id"),
            {"content": "A blue-green deployment keeps 2 full copies.", "id": edited},
        )

    assert one_round() == 1

    after = vector_rows()
    assert after[edited][0] == article_hashes()[edited]
    assert after[edited] != before[edited]
    # The article with the same old body keeps its hash and its vector.
    assert after[other] == before[other]


def test_author_edit_rebuilds_nothing() -> None:
    article = add_article("An index makes a read faster and a write slower.")
    assert one_round() == 1
    before = vector_rows()

    with engine.begin() as conn:
        conn.execute(
            text("UPDATE articles SET author = 'Sato', title = 'New title' WHERE id = :id"),
            {"id": article},
        )

    assert one_round() == 0
    assert vector_rows() == before


def test_delete_removes_vector() -> None:
    deleted = add_article("A queue takes the load between 2 services.")
    kept = add_article("A queue takes the load between 2 services.")
    assert one_round() == 2
    before = vector_rows()

    with engine.begin() as conn:
        conn.execute(text("DELETE FROM articles WHERE id = :id"), {"id": deleted})

    # The vector row goes with the article (ON DELETE CASCADE); no round is needed.
    after = vector_rows()
    assert set(after) == {kept}
    assert after[kept] == before[kept]
    assert one_round() == 0
