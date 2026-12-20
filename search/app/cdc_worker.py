"""Copy committed article changes from PostgreSQL to LanceDB."""

import hashlib
import logging
import os
import struct
import time
from datetime import datetime
from io import BytesIO

import psycopg

from app.embedding import embed_documents
from app.lancedb_store import ArticleStore

log = logging.getLogger(__name__)
UNCHANGED = object()


def _cstring(stream: BytesIO) -> str:
    start = stream.tell()
    end = stream.getvalue().index(b"\0", start)
    stream.seek(end + 1)
    return stream.getvalue()[start:end].decode()


def _tuple(stream: BytesIO, columns: list[str]) -> dict:
    count, = struct.unpack("!H", stream.read(2))
    if count != len(columns):
        raise ValueError("Unexpected pgoutput column count")
    row = {}
    for column in columns:
        kind = stream.read(1)
        if kind == b"t":
            length, = struct.unpack("!I", stream.read(4))
            row[column] = stream.read(length).decode()
        elif kind == b"n":
            row[column] = None
        elif kind == b"u":
            row[column] = UNCHANGED  # No length or payload follows this tag.
        else:
            raise ValueError(f"Unsupported pgoutput field {kind!r}")
    return row


def decode(messages: list[tuple[str, bytes]]) -> dict[int, dict | None]:
    """Keep the last change per ID in this batch. None means delete."""
    changes = {}
    relations = {}
    for lsn, data in messages:
        stream = BytesIO(data)
        op = stream.read(1)
        if op in (b"B", b"C"):  # BEGIN / COMMIT
            continue
        relation = stream.read(4)
        if op == b"R":
            if (_cstring(stream), _cstring(stream)) != ("public", "articles"):
                raise ValueError("Unexpected relation in articles_pub")
            stream.read(1)  # replica identity
            count, = struct.unpack("!H", stream.read(2))
            columns = []
            for _ in range(count):
                stream.read(1)  # flags
                columns.append(_cstring(stream))
                stream.read(8)  # type OID and modifier
            relations[relation] = columns
            continue

        if op not in (b"I", b"U", b"D"):
            raise ValueError(f"Unsupported pgoutput message {op!r}")
        columns = relations[relation]
        tag = stream.read(1)
        old_id = None
        if tag in (b"K", b"O"):
            old_id = int(_tuple(stream, columns)["id"])
            if op == b"D":
                changes[old_id] = None
                continue
            tag = stream.read(1)
        if tag != b"N" or op == b"D":
            raise ValueError("Missing pgoutput row")
        row = _tuple(stream, columns)
        if UNCHANGED in row.values():
            log.warning("Skipping unchanged TOAST at %s for article %s", lsn, row["id"])
            continue
        if old_id is not None:
            changes[old_id] = None
        changes[int(row["id"])] = row
    return changes


def apply_changes(store: ArticleStore, changes: dict[int, dict | None]) -> None:
    ids = [key for key, row in changes.items() if row is not None]
    cached = {}
    if ids:
        existing = (
            store.table.search()
            .where("article_id IN (" + ",".join(map(str, ids)) + ")")
            .select(["article_id", "content_hash", "vector"])
            .limit(len(ids))
            .to_list()
        )
        cached = {row["article_id"]: row for row in existing}

    rows, bodies, pending = [], [], []
    for key, article in changes.items():
        if article is None:
            store.delete(key)
            continue
        body = article["content"]
        digest = hashlib.md5(body.encode(), usedforsecurity=False).hexdigest()
        row = dict(
            article_id=key,
            title=article["title"],
            author=article["author"],
            category=article["category"],
            published_at=datetime.fromisoformat(article["published_at"]),
            content_snippet=body[:200],
            content_hash=digest,
        )
        if key in cached and cached[key]["content_hash"] == digest:
            row["vector"] = cached[key]["vector"]
        else:
            pending.append(row)
            bodies.append(body)
        rows.append(row)

    if bodies:
        for row, vector in zip(pending, embed_documents(bodies), strict=True):
            row["vector"] = vector.tolist()
    store.upsert(rows)
    if changes:
        store.refresh_fts()
    log.info("Applied %d changes, embedded %d bodies", len(changes), len(bodies))


def process_batch(conn: psycopg.Connection, store: ArticleStore) -> bool:
    messages = conn.execute(
        """
        SELECT lsn::text, data
        FROM pg_logical_slot_peek_binary_changes(
            'articles_slot', NULL, 100,
            'proto_version', '1', 'publication_names', 'articles_pub'
        )
        """
    ).fetchall()
    if not messages:
        return False

    last_lsn, last_message = messages[-1]
    if last_message[:1] != b"C":
        raise ValueError("Incomplete pgoutput transaction")
    apply_changes(store, decode(messages))
    # A failure before this point leaves the batch available for replay.
    conn.execute(
        "SELECT pg_replication_slot_advance('articles_slot', %s::pg_lsn)",
        (last_lsn,),
    )
    return True


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    dsn = os.environ["DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://", 1)
    store = ArticleStore.create()
    with psycopg.connect(dsn, autocommit=True) as conn:
        while True:
            if not process_batch(conn, store):
                time.sleep(1)


if __name__ == "__main__":
    main()
