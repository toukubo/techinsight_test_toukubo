from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.article import Article, Category
from app.infrastructure.models import Article as ArticleRow

# The generated columns (`content_hash`, `search_tsv`) are not read here.
_COLUMNS = (
    ArticleRow.id,
    ArticleRow.title,
    ArticleRow.content,
    ArticleRow.author,
    ArticleRow.category,
    ArticleRow.published_at,
)


class SqlArticleRepository:
    """The article repository on PostgreSQL."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def list(
        self, *, offset: int, limit: int, category: Category | None
    ) -> tuple[list[Article], int]:
        rows = select(*_COLUMNS)
        count = select(func.count()).select_from(ArticleRow)
        if category is not None:
            rows = rows.where(ArticleRow.category == category)
            count = count.where(ArticleRow.category == category)
        # The fixed order of the list; the index ix_articles_published_at_id serves it.
        rows = (
            rows.order_by(ArticleRow.published_at.desc(), ArticleRow.id.desc())
            .offset(offset)
            .limit(limit)
        )
        items = [Article(*row) for row in self._session.execute(rows)]
        total = self._session.execute(count).scalar_one()
        return items, total
