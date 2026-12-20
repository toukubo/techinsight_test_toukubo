from app.lancedb_store import ArticleStore


def test_reader_sees_upsert_and_delete(store, article, vector):
    store.upsert([article])
    store.refresh_fts()
    reader = ArticleStore.open()
    assert [row["article_id"] for row in reader.keyword("postgresql")] == [7]
    assert [row["article_id"] for row in reader.keyword("replication")] == [7]

    store.upsert([{**article, "title": "Kafka"}])
    store.refresh_fts()
    assert reader.keyword("postgresql") == []
    assert [row["title"] for row in reader.semantic(vector)] == ["Kafka"]
    assert [row["article_id"] for row in reader.keyword("kafka")] == [7]

    store.delete(7)
    store.refresh_fts()
    assert reader.keyword("kafka") == []
    assert reader.semantic(vector) == []


def test_ties_use_ascending_id_before_cutoff(store, article, vector):
    store.upsert([{**article, "article_id": i} for i in range(12, 0, -1)])
    store.refresh_fts()
    for hits in (store.semantic(vector), store.keyword("replication")):
        assert [row["article_id"] for row in hits] == list(range(1, 11))
