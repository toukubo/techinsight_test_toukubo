"""Import the provided CSV into `articles`.

Run as: python -m app.seed /seed/articles.csv

It imports only when `articles` is empty, so a second start changes nothing
and the edits made on the screen stay. Everything runs in one transaction:
a bad row stops the import and nothing is saved. No vectors are made here;
the embedding worker finds the new articles on its own.
"""

import csv
import sys
import time
from datetime import datetime

from pydantic import ValidationError
from sqlalchemy import text

from app.db import engine
from app.presentation.schemas import JST, ArticleCreate

COLUMNS = ("id", "title", "content", "author", "category", "published_at")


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


def main(path: str) -> int:
    started = time.monotonic()
    with engine.begin() as conn:
        if conn.execute(text("SELECT count(*) FROM articles")).scalar_one() != 0:
            print("skipped: articles is not empty")
            return 0

        try:
            rows = read_rows(path)
        except BadRow as e:
            print(e)
            return 1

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
