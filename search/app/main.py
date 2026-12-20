"""Read-only HTTP search over the LanceDB table maintained by the CDC worker."""

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal

import lancedb
from fastapi import FastAPI, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.config import settings
from app.embedding import embed_query
from app.lancedb_store import ArticleStore

JST = timezone(timedelta(hours=9))


class SearchResult(BaseModel):
    id: int
    title: str
    author: str
    category: Literal["AI/ML", "Backend", "Frontend", "DevOps"]
    published_at: datetime = Field(description="Always with the offset +09:00.")
    snippet: str
    score: float


class SearchResponse(BaseModel):
    items: list[SearchResult]


@asynccontextmanager
async def lifespan(app: FastAPI):
    db = lancedb.connect(settings.lancedb_path)
    while "articles" not in db.list_tables().tables:
        await asyncio.sleep(1)
    app.state.store = ArticleStore.open()
    yield


app = FastAPI(title="TechInsight Search", version="2.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET"],
)


@app.get("/search", tags=["search"])
def search_articles(
    request: Request,
    q: Annotated[str, Query(min_length=1)],
    mode: Literal["semantic", "keyword"] = "semantic",
) -> SearchResponse:
    """Return up to ten hits by meaning or by words in the title and snippet."""
    store: ArticleStore = request.app.state.store
    if mode == "keyword":
        hits = store.keyword(q)
    else:
        hits = store.semantic(embed_query(q))

    return SearchResponse(items=[
        SearchResult(
            id=hit["article_id"],
            title=hit["title"],
            author=hit["author"],
            category=hit["category"],
            published_at=hit["published_at"].astimezone(JST),
            snippet=hit["content_snippet"],
            score=hit["score"],
        )
        for hit in hits
    ])
