from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.application.search import usecases
from app.application.search.usecases import SearchMode
from app.db import get_session
from app.domain.search import SearchIndex
from app.infrastructure.search import SqlSearchIndex
from app.presentation.schemas import SearchResponse, SearchResult

# This module must not import the code that writes articles.
router = APIRouter(prefix="/search", tags=["search"])


def get_index(session: Annotated[Session, Depends(get_session)]) -> SearchIndex:
    return SqlSearchIndex(session)


@router.get("", response_model=SearchResponse, summary="Search articles")
def search_articles(
    index: Annotated[SearchIndex, Depends(get_index)],
    q: Annotated[str, Query(min_length=1, description="The search text.")],
    mode: Annotated[
        SearchMode,
        Query(
            description=(
                "`semantic`: by meaning, with the embedding of the text. "
                "`keyword`: English full-text search on the title and the body."
            )
        ),
    ] = "semantic",
) -> SearchResponse:
    """Returns the 10 closest articles. There is no paging.

    `semantic` always returns 10 articles when 10 are in search: there is no
    cutoff by `score`. `keyword` returns only the articles that have the words.
    """
    hits = usecases.search_articles(index, q=q, mode=mode)
    return SearchResponse(items=[SearchResult(**asdict(hit)) for hit in hits])
