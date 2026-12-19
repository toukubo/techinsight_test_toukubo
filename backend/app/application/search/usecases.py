from typing import Literal

from app.domain.search import SearchHit, SearchIndex

SearchMode = Literal["semantic", "keyword"]


def search_articles(index: SearchIndex, *, q: str, mode: SearchMode) -> list[SearchHit]:
    """At most 10 hits, the closest first. The 2 modes are not mixed."""
    if mode == "keyword":
        return index.keyword(q)
    return index.semantic(q)
