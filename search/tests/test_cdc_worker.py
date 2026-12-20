import struct
from unittest.mock import Mock

import pytest

from app import cdc_worker as worker


# Minimal pgoutput relation and tuples, including a field after the TOAST tag.
REL_ID = struct.pack("!I", 42)
RELATION = (
    b"R" + REL_ID + b"public\0articles\0d" + struct.pack("!H", 3)
    + b"\x01id\0" + struct.pack("!Ii", 23, -1)
    + b"\x00content\0" + struct.pack("!Ii", 25, -1)
    + b"\x00title\0" + struct.pack("!Ii", 25, -1)
)


def text(value):
    return b"t" + struct.pack("!I", len(value)) + value


def change(op, key, body):
    tag = b"K" if op == b"D" else b"N"
    return op + REL_ID + tag + struct.pack("!H", 3) + text(key) + body + text(b"Title")


def test_decode_last_change_and_skip_unchanged_toast(caplog):
    changes = worker.decode([
        ("0/1", RELATION),
        ("0/2", change(b"I", b"1", text(b"first"))),
        ("0/3", change(b"I", b"2", text(b"old"))),
        ("0/4", change(b"U", b"2", text(b"edited"))),
        ("0/5", change(b"D", b"3", b"n")),
        ("0/6", change(b"U", b"4", b"u")),
    ])
    assert changes == {
        1: {"id": "1", "content": "first", "title": "Title"},
        2: {"id": "2", "content": "edited", "title": "Title"},
        3: None,
    }
    assert "Skipping unchanged TOAST at 0/6 for article 4" in caplog.text


def test_only_changed_body_is_embedded(store, monkeypatch, vector):
    embed = Mock(return_value=[vector, vector])
    monkeypatch.setattr(worker, "embed_documents", embed)
    row = dict(title="Original", content="queues", author="Alice",
               category="Backend", published_at="2026-12-20T00:00:00+00:00")
    worker.apply_changes(store, {1: row, 2: row})
    embed.assert_called_once_with(["queues", "queues"])

    embed.reset_mock()
    embed.return_value = [-vector]
    worker.apply_changes(store, {
        1: {**row, "title": "Renamed"},
        2: {**row, "content": "streams"},
    })
    embed.assert_called_once_with(["streams"])
    hits = store.semantic(vector)
    assert [(hit["article_id"], hit["title"]) for hit in hits] == [
        (1, "Renamed"), (2, "Original")
    ]
    assert hits[0]["score"] == pytest.approx(1)
    assert hits[1]["score"] == pytest.approx(-1)
    worker.apply_changes(store, {2: None})
    assert [hit["article_id"] for hit in store.semantic(vector)] == [1]
    assert store.keyword("streams") == []


@pytest.mark.parametrize("fail", [False, True])
def test_advance_only_after_delete_and_index_refresh(fail):
    conn = Mock()
    conn.execute.return_value.fetchall.return_value = [
        ("0/1", RELATION), ("0/2", change(b"D", b"3", b"n")), ("0/3", b"C")
    ]
    store = Mock()

    def refresh():
        store.delete.assert_called_once_with(3)
        assert conn.execute.call_count == 1
        if fail:
            raise RuntimeError("index failed")

    store.refresh_fts.side_effect = refresh
    if fail:
        with pytest.raises(RuntimeError, match="index failed"):
            worker.process_batch(conn, store)
        assert conn.execute.call_count == 1
    else:
        assert worker.process_batch(conn, store)
        assert conn.execute.call_count == 2
        sql, params = conn.execute.call_args.args
        assert "pg_replication_slot_advance" in sql
        assert params == ("0/3",)
    assert "pg_logical_slot_peek_binary_changes" in conn.execute.call_args_list[0].args[0]
    store.refresh_fts.assert_called_once_with()
