from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query, status

from app.domain.article import Category
from app.presentation.schemas import (
    ArticleCreate,
    ArticleList,
    ArticleOut,
    ArticleUpdate,
    ErrorMessage,
)

router = APIRouter(prefix="/articles", tags=["articles"])

ArticleId = Annotated[int, Path(ge=1, description="The id of the article.")]
NOT_FOUND = {404: {"model": ErrorMessage, "description": "No article has this id."}}


def _not_built_yet() -> HTTPException:
    # Each endpoint body is written in its own step list; until then it answers 501.
    return HTTPException(status.HTTP_501_NOT_IMPLEMENTED, "not built yet")


@router.get("", response_model=ArticleList, summary="List articles, newest first")
def list_articles(
    page: Annotated[int, Query(ge=1, description="The page number, from 1.")] = 1,
    per_page: Annotated[
        int, Query(ge=1, le=100, description="Articles per page, at most 100.")
    ] = 20,
    category: Annotated[
        Category | None, Query(description="Only the articles of this category.")
    ] = None,
) -> ArticleList:
    """The order is fixed: `published_at` descending, then `id` descending."""
    raise _not_built_yet()


@router.get(
    "/{article_id}",
    response_model=ArticleOut,
    responses=NOT_FOUND,
    summary="Get one article",
)
def get_article(article_id: ArticleId) -> ArticleOut:
    raise _not_built_yet()


@router.post(
    "",
    response_model=ArticleOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create an article",
)
def create_article(body: ArticleCreate) -> ArticleOut:
    """The new article is in search a few seconds later."""
    raise _not_built_yet()


@router.patch(
    "/{article_id}",
    response_model=ArticleOut,
    responses=NOT_FOUND,
    summary="Change the fields that are sent",
)
def update_article(article_id: ArticleId, body: ArticleUpdate) -> ArticleOut:
    """`published_at` is never changed. A changed body is in search a few seconds later."""
    raise _not_built_yet()


@router.delete(
    "/{article_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=NOT_FOUND,
    summary="Delete an article",
)
def delete_article(article_id: ArticleId) -> None:
    """The article leaves search at once: its vector is deleted with it."""
    raise _not_built_yet()
