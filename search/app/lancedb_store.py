"""The CDC worker writes articles. The search API only opens an existing table."""

from datetime import timedelta

import lancedb
import pyarrow as pa
from lancedb.index import FTS

from app.config import settings

SCHEMA = pa.schema([
    ("article_id", pa.int64()),
    ("title", pa.string()),
    ("author", pa.string()),
    ("category", pa.string()),
    ("published_at", pa.timestamp("us", tz="UTC")),
    ("content_snippet", pa.string()),
    ("content_hash", pa.string()),
    ("vector", pa.list_(pa.float32(), settings.embedding_dim)),
])
FIELDS = ["article_id", "title", "author", "category", "published_at", "content_snippet"]
TEXT_FIELDS = ["title", "content_snippet"]
CANDIDATES = 50


def _top_hits(rows: list[dict]) -> list[dict]:
    rows.sort(key=lambda row: (-round(row["score"], 6), row["article_id"]))
    return rows[:10]


class ArticleStore:
    def __init__(self, table):
        self.table = table

    @classmethod
    def create(cls):
        db = lancedb.connect(settings.lancedb_path)
        return cls(db.create_table("articles", schema=SCHEMA, exist_ok=True))

    @classmethod
    def open(cls):
        db = lancedb.connect(settings.lancedb_path, read_consistency_interval=timedelta(0))
        return cls(db.open_table("articles"))

    def upsert(self, rows: list[dict]) -> None:
        if rows:
            (
                self.table.merge_insert("article_id")
                .when_matched_update_all()
                .when_not_matched_insert_all()
                .execute(pa.Table.from_pylist(rows, schema=SCHEMA))
            )

    def delete(self, article_id: int) -> None:
        self.table.delete(f"article_id = {int(article_id)}")

    def semantic(self, vector) -> list[dict]:
        rows = (
            self.table.search(vector, query_type="vector")
            .distance_type("cosine")
            .select([*FIELDS, "_distance"])
            .limit(CANDIDATES)
            .to_list()
        )
        for row in rows:
            row["score"] = 1 - row.pop("_distance")
        return _top_hits(rows)

    def refresh_fts(self) -> None:
        """Rebuild once per batch, after all article changes are applied."""
        for field in TEXT_FIELDS:
            self.table.create_index(
                field, config=FTS(stem=True, remove_stop_words=True), replace=True
            )

    def keyword(self, query: str) -> list[dict]:
        rows = (
            self.table.search(query, query_type="fts", fts_columns=TEXT_FIELDS)
            .select([*FIELDS, "_score"])
            .limit(CANDIDATES)
            .to_list()
        )
        for row in rows:
            row["score"] = row.pop("_score")
        return _top_hits(rows)
