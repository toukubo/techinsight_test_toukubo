"""Import the provided CSV into `articles`.

Run as: python -m app.seed /seed/articles.csv

Validate the whole file before writing. Commit at most 10,000 articles at a
time so the CDC worker can checkpoint between transactions. A progress row
exists only during a multi-transaction import.
"""

import csv
import hashlib
import sys
import time
from datetime import datetime

from pydantic import ValidationError
from sqlalchemy import text

from app.db import engine
from app.presentation.schemas import JST, ArticleCreate

COLUMNS = ("id", "title", "content", "author", "category", "published_at")


BATCH_SIZE = 10_000


class BadRow(Exception):
    pass


def read_rows(path: str) -> list[tuple]:
    """Read the CSV and check every row with the model of the create API."""
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for raw in reader:
            line = reader.line_num
            try:
                article_id = int(raw["id"])
                if article_id < 1:
                    raise ValueError("id must be 1 or more")
                # The CSV times have no time zone: they are read as Asia/Tokyo.
                published_at = datetime.fromisoformat(raw["published_at"])
                if published_at.tzinfo is None:
                    published_at = published_at.replace(tzinfo=JST)
                article = ArticleCreate(
                    title=raw["title"],
                    content=raw["content"],
                    author=raw["author"],
                    category=raw["category"],
                    published_at=published_at,
                )
            except (KeyError, TypeError, ValueError, ValidationError) as e:
                raise BadRow(f"bad row at line {line} of {path}: {e}") from e
            rows.append(
                (
                    article_id,
                    article.title,
                    article.content,
                    article.author,
                    article.category,
                    article.published_at,
                )
            )
    return rows


def insert_batch(conn, rows: list[tuple]) -> int:
    conn.execute(
        text(
            """
            CREATE TEMPORARY TABLE articles_import (
                id integer,
                title text,
                content text,
                author text,
                category varchar,
                published_at timestamptz
            ) ON COMMIT DROP
            """
        )
    )
    # COPY needs the psycopg cursor under the SQLAlchemy connection.
    # It is the same connection, so it is the same transaction.
    with conn.connection.cursor() as cursor:
        with cursor.copy(
            f"COPY articles_import ({', '.join(COLUMNS)}) FROM STDIN"
        ) as copy:
            for row in rows:
                copy.write_row(row)

    inserted = conn.execute(
        text(
            f"""
            INSERT INTO articles ({', '.join(COLUMNS)})
            SELECT {', '.join(COLUMNS)} FROM articles_import
            ON CONFLICT (id) DO NOTHING
            """
        )
    ).rowcount
    # The ids of the CSV are kept, so the sequence is moved behind them:
    # the next article made on the screen gets max(id) + 1.
    conn.execute(
        text(
            "SELECT setval(pg_get_serial_sequence('articles', 'id'), "
            "(SELECT max(id) FROM articles))"
        )
    )
    return inserted


def main(path: str) -> int:
    started = time.monotonic()
    with engine.begin() as conn:
        resuming = conn.scalar(text("SELECT to_regclass('seed_progress') IS NOT NULL"))
        if not resuming and conn.scalar(text("SELECT EXISTS (SELECT 1 FROM articles)")):
            print("skipped: articles is not empty")
            return 0

        try:
            rows = read_rows(path)
        except BadRow as e:
            print(e)
            return 1

        offset = 0
        if resuming or len(rows) > BATCH_SIZE:
            # Identify the validated rows, including their order, on a restart.
            digest = hashlib.sha256()
            for row in rows:
                digest.update(repr(row).encode())
            source = digest.hexdigest()
            if resuming:
                previous, offset = conn.execute(
                    text("SELECT source, next_row FROM seed_progress")
                ).one()
                if previous != source:
                    print("unfinished import: restore the original CSV to resume")
                    return 1

    inserted = 0
    for start in range(offset, len(rows), BATCH_SIZE):
        batch = rows[start:start + BATCH_SIZE]
        end = start + len(batch)
        with engine.begin() as conn:
            inserted += insert_batch(conn, batch)
            # Record progress atomically with the rows it describes.
            if start == 0 and end < len(rows):
                conn.execute(text("CREATE TABLE seed_progress (source text, next_row integer)"))
                conn.execute(
                    text("INSERT INTO seed_progress VALUES (:source, :n)"),
                    {"source": source, "n": end},
                )
            elif end < len(rows):
                conn.execute(text("UPDATE seed_progress SET next_row = :n"), {"n": end})
            elif start:
                conn.execute(text("DROP TABLE seed_progress"))

    seconds = time.monotonic() - started
    print(
        f"read {len(rows)}, inserted {inserted}, "
        f"skipped {len(rows) - inserted}, seconds {seconds:.2f}"
    )
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("usage: python -m app.seed /seed/articles.csv")
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
