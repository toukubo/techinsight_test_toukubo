from datetime import datetime

from sqlalchemy import delete, func, insert, select, update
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

    def get(self, article_id: int) -> Article | None:
        row = self._session.execute(
            select(*_COLUMNS).where(ArticleRow.id == article_id)
        ).one_or_none()
        return Article(*row) if row is not None else None

    # The 3 methods below write `articles` only. The vector of an article is
    # written by the embedding worker, and deleted by ON DELETE CASCADE.

    def add(
        self,
        *,
        title: str,
        content: str,
        author: str,
        category: Category,
        published_at: datetime,
    ) -> Article:
        row = self._session.execute(
            insert(ArticleRow)
            .values(
                title=title,
                content=content,
                author=author,
                category=category,
                published_at=published_at,
            )
            .returning(*_COLUMNS)
        ).one()
        self._session.commit()
        return Article(*row)

    def update(self, article_id: int, changes: dict[str, str]) -> Article | None:
        if not changes:
            return self.get(article_id)
        row = self._session.execute(
            update(ArticleRow)
            .where(ArticleRow.id == article_id)
            .values(**changes)
            .returning(*_COLUMNS)
        ).one_or_none()
        self._session.commit()
        return Article(*row) if row is not None else None

    def delete(self, article_id: int) -> bool:
        deleted = self._session.execute(
            delete(ArticleRow).where(ArticleRow.id == article_id)
        ).rowcount
        self._session.commit()
        return deleted == 1
