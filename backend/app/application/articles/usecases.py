from datetime import datetime

from app.domain.article import (
    JST,
    Article,
    ArticleNotFound,
    ArticleRepository,
    Category,
)


def list_articles(
    repository: ArticleRepository,
    *,
    page: int,
    per_page: int,
    category: Category | None,
) -> tuple[list[Article], int]:
    """One page of the list, and the number of all matching articles."""
    return repository.list(
        offset=(page - 1) * per_page, limit=per_page, category=category
    )


def get_article(repository: ArticleRepository, article_id: int) -> Article:
    article = repository.get(article_id)
    if article is None:
        raise ArticleNotFound(article_id)
    return article


def create_article(
    repository: ArticleRepository,
    *,
    title: str,
    content: str,
    author: str,
    category: Category,
    published_at: datetime | None,
) -> Article:
    """With no `published_at`, the time of creation in Asia/Tokyo is set."""
    if published_at is None:
        published_at = datetime.now(JST)
    return repository.add(
        title=title,
        content=content,
        author=author,
        category=category,
        published_at=published_at,
    )


def update_article(
    repository: ArticleRepository, article_id: int, changes: dict[str, str]
) -> Article:
    """Change only the given fields. `published_at` is never among them."""
    article = repository.update(article_id, changes)
    if article is None:
        raise ArticleNotFound(article_id)
    return article


def delete_article(repository: ArticleRepository, article_id: int) -> None:
    if not repository.delete(article_id):
        raise ArticleNotFound(article_id)
