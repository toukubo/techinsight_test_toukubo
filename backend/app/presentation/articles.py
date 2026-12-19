from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy.orm import Session

from app.application.articles import usecases
from app.db import get_session
from app.domain.article import ArticleNotFound, ArticleRepository, Category
from app.infrastructure.article_repository import SqlArticleRepository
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


def get_repository(
    session: Annotated[Session, Depends(get_session)],
) -> ArticleRepository:
    return SqlArticleRepository(session)


Repository = Annotated[ArticleRepository, Depends(get_repository)]


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "article not found")


@router.get("", response_model=ArticleList, summary="List articles, newest first")
def list_articles(
    repository: Repository,
    page: Annotated[int, Query(ge=1, description="The page number, from 1.")] = 1,
    per_page: Annotated[
        int, Query(ge=1, le=100, description="Articles per page, at most 100.")
    ] = 20,
    category: Annotated[
        Category | None, Query(description="Only the articles of this category.")
    ] = None,
) -> ArticleList:
    """The order is fixed: `published_at` descending, then `id` descending."""
    items, total = usecases.list_articles(
        repository, page=page, per_page=per_page, category=category
    )
    return ArticleList(
        items=[ArticleOut.model_validate(item) for item in items], total=total
    )


@router.get(
    "/{article_id}",
    response_model=ArticleOut,
    responses=NOT_FOUND,
    summary="Get one article",
)
def get_article(article_id: ArticleId, repository: Repository) -> ArticleOut:
    try:
        article = usecases.get_article(repository, article_id)
    except ArticleNotFound:
        raise _not_found() from None
    return ArticleOut.model_validate(article)


@router.post(
    "",
    response_model=ArticleOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create an article",
)
def create_article(body: ArticleCreate, repository: Repository) -> ArticleOut:
    """The new article is in search a few seconds later."""
    article = usecases.create_article(
        repository,
        title=body.title,
        content=body.content,
        author=body.author,
        category=body.category,
        published_at=body.published_at,
    )
    return ArticleOut.model_validate(article)


@router.patch(
    "/{article_id}",
    response_model=ArticleOut,
    responses=NOT_FOUND,
    summary="Change the fields that are sent",
)
def update_article(
    article_id: ArticleId, body: ArticleUpdate, repository: Repository
) -> ArticleOut:
    """`published_at` is never changed. A changed body is in search a few seconds later."""
    # A field that was left out or sent as null is not changed.
    changes = body.model_dump(exclude_none=True)
    try:
        article = usecases.update_article(repository, article_id, changes)
    except ArticleNotFound:
        raise _not_found() from None
    return ArticleOut.model_validate(article)


@router.delete(
    "/{article_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=NOT_FOUND,
    summary="Delete an article",
)
def delete_article(article_id: ArticleId, repository: Repository) -> None:
    """The article leaves search at once: its vector is deleted with it."""
    try:
        usecases.delete_article(repository, article_id)
    except ArticleNotFound:
        raise _not_found() from None
