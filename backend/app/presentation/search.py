from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, status

from app.presentation.schemas import SearchResponse

# This module must not import the code that writes articles.
router = APIRouter(prefix="/search", tags=["search"])

SearchMode = Literal["semantic", "keyword"]


@router.get("", response_model=SearchResponse, summary="Search articles")
def search_articles(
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
    """Returns the 10 closest articles. There is no paging."""
    # The body is written in the search step list; until then it answers 501.
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, "not built yet")
