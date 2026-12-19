from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True)
class SearchHit:
    """One search hit: the 7 fields of the search response."""

    id: int
    title: str
    author: str
    category: str
    published_at: datetime
    # The first 200 characters of the body.
    snippet: str
    # Higher is closer. It only orders the hits of one search.
    score: float


class SearchIndex(Protocol):
    """What the search use case needs from the place where articles are searched.

    v1 implements it on PostgreSQL. A later version can put another store
    behind it without a change to the API.
    """

    def semantic(self, q: str) -> list[SearchHit]:
        """The 10 articles closest in meaning, the closest first."""
        ...

    def keyword(self, q: str) -> list[SearchHit]:
        """The 10 best articles that have the words of `q`, the best first."""
        ...
