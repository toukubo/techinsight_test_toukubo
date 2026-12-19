"""Search on PostgreSQL.

This module only reads. It must not import the code that writes articles
(the article repository, the use cases of articles, the worker), so that the
search can move to its own service later.
"""

from pgvector.sqlalchemy import Vector
from sqlalchemy import bindparam, text
from sqlalchemy.orm import Session

from app.config import settings
from app.domain.search import SearchHit
from app.infrastructure.embedding import embed_query

# Semantic search: an exact scan, there is no index on `embedding`.
# `<=>` is the cosine distance of pgvector (0 = the same direction), so the
# score is `1 - distance`. `a.id` makes the order fixed when 2 articles have
# the same distance (2 articles with the same body). An article with no vector
# yet has no row in `article_embeddings` and is not found.
SEMANTIC_SEARCH = text(
    """
    SELECT a.id, a.title, a.author, a.category, a.published_at,
           left(a.content, 200) AS snippet,
           1 - (e.embedding <=> :q) AS score
    FROM article_embeddings e
    JOIN articles a ON a.id = e.article_id
    ORDER BY e.embedding <=> :q, a.id
    LIMIT 10
    """
).bindparams(bindparam("q", type_=Vector(settings.embedding_dim)))


# Keyword search: the English full-text search of PostgreSQL on the generated
# column `search_tsv` (the title has the label A, the body has the label B);
# the GIN index ix_articles_search_tsv serves the `@@`.
# `websearch_to_tsquery` reads the text the way a search box is used: words
# are joined with AND, "quoted words" are a phrase, `or` and `-word` work, and
# no input is a syntax error. A text with no English word (a Japanese query,
# or stop words only) gives an empty query and 0 rows.
# The score is `ts_rank` with its default weights (A = 1.0, B = 0.4).
KEYWORD_SEARCH = text(
    """
    SELECT a.id, a.title, a.author, a.category, a.published_at,
           left(a.content, 200) AS snippet,
           ts_rank(a.search_tsv, query) AS score
    FROM articles a,
         websearch_to_tsquery('english', :q) AS query
    WHERE a.search_tsv @@ query
    ORDER BY score DESC, a.id
    LIMIT 10
    """
)


class SqlSearchIndex:
    """The search index on PostgreSQL."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def semantic(self, q: str) -> list[SearchHit]:
        rows = self._session.execute(SEMANTIC_SEARCH, {"q": embed_query(q)})
        return [SearchHit(*row) for row in rows]

    def keyword(self, q: str) -> list[SearchHit]:
        rows = self._session.execute(KEYWORD_SEARCH, {"q": q})
        return [SearchHit(*row) for row in rows]
