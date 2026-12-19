"""create articles and article_embeddings

Revision ID: 0001
Revises:
Create Date: 2026-12-19
"""
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.execute(
        """
        CREATE TABLE articles (
            id SERIAL PRIMARY KEY,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            author TEXT NOT NULL,
            category VARCHAR NOT NULL,
            published_at TIMESTAMP WITH TIME ZONE NOT NULL,
            content_hash TEXT NOT NULL
                GENERATED ALWAYS AS (md5(content)) STORED,
            search_tsv TSVECTOR NOT NULL
                GENERATED ALWAYS AS (
                    setweight(to_tsvector('english', title), 'A') ||
                    setweight(to_tsvector('english', content), 'B')
                ) STORED
        )
        """
    )
    # The fixed order of the list: newest first, then the larger id.
    op.execute(
        "CREATE INDEX ix_articles_published_at_id "
        "ON articles (published_at DESC, id DESC)"
    )
    # Keyword search.
    op.execute(
        "CREATE INDEX ix_articles_search_tsv ON articles USING gin (search_tsv)"
    )

    # One vector per article. No index on `embedding` in v1:
    # semantic search is an exact scan.
    op.execute(
        """
        CREATE TABLE article_embeddings (
            article_id INTEGER PRIMARY KEY
                REFERENCES articles (id) ON DELETE CASCADE,
            embedding VECTOR(1024) NOT NULL,
            content_hash TEXT NOT NULL
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE article_embeddings")
    op.execute("DROP TABLE articles")
