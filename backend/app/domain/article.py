from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol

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


class ArticleRepository(Protocol):
    """What the use cases need from the place where articles are stored."""

    def list(
        self, *, offset: int, limit: int, category: Category | None
    ) -> tuple[list[Article], int]:
        """One page in the fixed order, and the number of all matching articles."""
        ...
