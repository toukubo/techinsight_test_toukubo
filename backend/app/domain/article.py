from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Literal, Protocol

# Japan has no summer time, so a fixed offset is enough (no tz database needed).
JST = timezone(timedelta(hours=9), "Asia/Tokyo")

# The 4 categories of the provided CSV. The database stores a plain string;
# the API and the CSV import check the value against this type.
Category = Literal["AI/ML", "Backend", "Frontend", "DevOps"]


@dataclass(frozen=True)
class Article:
    id: int
    title: str
    content: str
    author: str
    category: str
    published_at: datetime


class ArticleNotFound(Exception):
    """No article has the id that was asked for."""


class ArticleRepository(Protocol):
    """What the use cases need from the place where articles are stored."""

    def list(
        self, *, offset: int, limit: int, category: Category | None
    ) -> tuple[list[Article], int]:
        """One page in the fixed order, and the number of all matching articles."""
        ...

    def get(self, article_id: int) -> Article | None:
        """The article with this id, or None."""
        ...

    def add(
        self,
        *,
        title: str,
        content: str,
        author: str,
        category: Category,
        published_at: datetime,
    ) -> Article:
        """Store a new article and return it with its id."""
        ...

    def update(self, article_id: int, changes: dict[str, str]) -> Article | None:
        """Change the given fields. None when no article has this id."""
        ...

    def delete(self, article_id: int) -> bool:
        """Delete the article. False when no article has this id."""
        ...
