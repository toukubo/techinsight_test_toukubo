from pathlib import Path

from sqlalchemy import text

from app import seed
from app.db import engine

SEED_CSV = "/seed/articles.csv"


def count_articles() -> int:
    with engine.connect() as conn:
        return conn.execute(text("SELECT count(*) FROM articles")).scalar_one()


def test_seed_twice_keeps_1000_rows() -> None:
    assert seed.main(SEED_CSV) == 0
    assert count_articles() == 1000

    # The second run finds articles and imports nothing.
    assert seed.main(SEED_CSV) == 0
    assert count_articles() == 1000


def test_seed_bad_date_saves_nothing(tmp_path: Path, capsys) -> None:
    csv_file = tmp_path / "articles.csv"
    csv_file.write_text(
        "id,title,content,author,category,published_at\n"
        "1,First,Body one,Ito,Backend,2025-01-01 09:00:00\n"
        "2,Second,Body two,Sato,Frontend,not-a-date\n"
        "3,Third,Body three,Abe,DevOps,2025-01-03 09:00:00\n",
        encoding="utf-8",
    )

    assert seed.main(str(csv_file)) == 1

    # Row 2 of the data is line 3 of the file (line 1 is the header).
    assert "bad row at line 3" in capsys.readouterr().out
    assert count_articles() == 0


def test_next_id_after_seed_is_1001() -> None:
    assert seed.main(SEED_CSV) == 0

    with engine.begin() as conn:
        new_id = conn.execute(
            text(
                "INSERT INTO articles (title, content, author, category, published_at) "
                "VALUES ('New', 'Body', 'Ito', 'Backend', now()) RETURNING id"
            )
        ).scalar_one()

    assert new_id == 1001


def test_seed_resumes_at_committed_boundary(tmp_path, monkeypatch):
    import pytest

    path = tmp_path / "large.csv"
    header = "id,title,content,author,category,published_at\n"
    data = header + "".join(
        f"{i},Title,Body,Ito,Backend,2025-01-01 09:00:00\n"
        for i in range(1, 20_002)
    )
    path.write_text(data)
    original = seed.insert_batch

    def interrupt(conn, rows):
        inserted = original(conn, rows)
        if rows[0][0] == 10_001:
            raise RuntimeError("interrupted before commit")
        return inserted

    with monkeypatch.context() as patch:
        patch.setattr(seed, "insert_batch", interrupt)
        with pytest.raises(RuntimeError, match="interrupted"):
            seed.main(str(path))
    assert count_articles() == 10_000

    path.write_text(data.replace("Body", "Changed", 1))
    assert seed.main(str(path)) == 1
    assert count_articles() == 10_000
    path.write_text(data)
    assert seed.main(str(path)) == 0
    with engine.begin() as conn:
        batches = conn.execute(text(
            "SELECT min(id), max(id), count(*) FROM articles GROUP BY xmin ORDER BY min(id)"
        )).all()
        assert batches == [(1, 10000, 10000), (10001, 20000, 10000), (20001, 20001, 1)]
        assert conn.scalar(text("SELECT to_regclass('seed_progress')")) is None
        conn.execute(text("DELETE FROM articles WHERE id = 1"))
    assert seed.main(str(path)) == 0
    assert count_articles() == 20_000
