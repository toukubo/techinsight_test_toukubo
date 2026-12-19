"""The embedding worker: keeps one vector per article up to date.

Run as: python -m app.embedding_worker

A round makes a vector in 2 cases only: the article has no row in
`article_embeddings`, or the hash of its body differs from the hash in that
row. An edit of the title or of the author makes no vector. Nothing tells the
worker about a change: it finds the articles itself with one query per round.

Settings (environment variables, see `app/config.py`):
WORKER_INTERVAL_SECONDS (5) and WORKER_BATCH_SIZE (16).
"""

import logging
import signal
import threading
import time

from pgvector.sqlalchemy import Vector
from sqlalchemy import bindparam, text
from sqlalchemy.orm import Session

from app.config import settings
from app.db import SessionLocal
from app.infrastructure.embedding import embed_documents

log = logging.getLogger("embedding_worker")

# The articles to embed: no vector row yet, or the body has changed since the
# vector was made. `content_hash` is read in the same row as `content`, so the
# hash that is saved later belongs to exactly the body that went into the model.
PICK_ARTICLES = text(
    """
    SELECT a.id, a.content, a.content_hash
    FROM articles a
    LEFT JOIN article_embeddings e ON e.article_id = a.id
    WHERE e.article_id IS NULL
       OR e.content_hash <> a.content_hash
    ORDER BY a.id
    LIMIT :batch_size
    """
)

# Saves the vector with the hash that was read together with the body. If the
# body was edited again while the model ran, the saved hash differs from the
# new `articles.content_hash`, and the next round picks the article again.
#
# The row comes from `articles`, so an article that was deleted in between
# gives 0 rows and is skipped. FOR KEY SHARE keeps the article from being
# deleted between this statement and the commit.
SAVE_VECTOR = text(
    """
    INSERT INTO article_embeddings (article_id, embedding, content_hash)
    SELECT a.id, :embedding, :content_hash
    FROM articles a
    WHERE a.id = :article_id
    FOR KEY SHARE
    ON CONFLICT (article_id) DO UPDATE
    SET embedding = EXCLUDED.embedding,
        content_hash = EXCLUDED.content_hash
    """
).bindparams(bindparam("embedding", type_=Vector(settings.embedding_dim)))


def run_round(session: Session) -> int:
    """One round: pick, embed, save, commit. Returns the number of vectors saved."""
    started = time.monotonic()

    articles = session.execute(
        PICK_ARTICLES, {"batch_size": settings.worker_batch_size}
    ).all()
    if not articles:
        session.rollback()
        log.info("round: 0 articles")
        return 0

    vectors = embed_documents([a.content for a in articles])

    saved = 0
    for article, vector in zip(articles, vectors):
        saved += session.execute(
            SAVE_VECTOR,
            {
                "article_id": article.id,
                "embedding": vector,
                "content_hash": article.content_hash,
            },
        ).rowcount
    session.commit()

    log.info(
        "round: %d articles, %d saved, %.2f seconds",
        len(articles),
        saved,
        time.monotonic() - started,
    )
    return saved


def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(name)s %(message)s"
    )

    # SIGTERM (`docker compose stop`) ends the loop after the running round.
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())

    log.info(
        "started: every %.1f seconds, up to %d articles in one round",
        settings.worker_interval_seconds,
        settings.worker_batch_size,
    )
    while not stop.is_set():
        try:
            with SessionLocal() as session:
                saved = run_round(session)
        except Exception:
            # An error of the model or of the database: the round saved
            # nothing. Try again after the wait.
            log.exception("round failed")
            saved = 0

        # While articles are left, the next round starts at once.
        if saved == 0:
            stop.wait(settings.worker_interval_seconds)
    log.info("stopped")


if __name__ == "__main__":
    main()
