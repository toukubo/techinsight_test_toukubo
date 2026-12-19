from app.domain.article import Article, ArticleRepository, Category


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
