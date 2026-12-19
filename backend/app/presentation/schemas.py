from datetime import datetime, timedelta, timezone

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_serializer

from app.domain.article import Category

# Japan has no summer time, so a fixed offset is enough (no tz database needed).
JST = timezone(timedelta(hours=9), "Asia/Tokyo")


class ArticleCreate(BaseModel):
    """The body of POST /articles. The CSV import checks each row with it too."""

    title: str = Field(min_length=1, description="The title of the article.")
    content: str = Field(min_length=1, description="The body of the article.")
    author: str = Field(min_length=1, description="The name of the author.")
    category: Category = Field(description="One of the 4 categories.")
    published_at: AwareDatetime | None = Field(
        default=None,
        description=(
            "When the article was published. It must carry an offset "
            "(for example +09:00); a value with no offset gets a 422. "
            "When it is left out, the server sets the time of creation."
        ),
    )


class ArticleUpdate(BaseModel):
    """The body of PATCH /articles/{article_id}.

    Every field is optional and only the fields that were sent are changed.
    A field sent as null is treated as not sent. There is no `published_at`:
    an edit never changes it, and one that a client sends anyway is dropped.
    """

    title: str | None = Field(default=None, min_length=1, description="The new title.")
    content: str | None = Field(
        default=None,
        min_length=1,
        description="The new body. A changed body is embedded again within a few seconds.",
    )
    author: str | None = Field(default=None, min_length=1, description="The new author.")
    category: Category | None = Field(default=None, description="The new category.")


class ArticleOut(BaseModel):
    """One article, with its whole body."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    content: str
    author: str
    category: Category
    published_at: datetime = Field(description="Always with the offset +09:00.")

    @field_serializer("published_at")
    def _published_at_in_jst(self, value: datetime) -> str:
        return value.astimezone(JST).isoformat()


class ArticleList(BaseModel):
    """One page of the list."""

    items: list[ArticleOut] = Field(description="The articles of this page.")
    total: int = Field(description="The number of articles that match, over all pages.")


class SearchResult(BaseModel):
    """One search hit. The whole body comes from GET /articles/{article_id}."""

    id: int
    title: str
    author: str
    category: Category
    published_at: datetime = Field(description="Always with the offset +09:00.")
    snippet: str = Field(description="The first 200 characters of the body.")
    score: float = Field(
        description=(
            "Higher is closer. It only orders the hits of one response: "
            "it is not a probability and is not comparable between responses."
        )
    )

    @field_serializer("published_at")
    def _published_at_in_jst(self, value: datetime) -> str:
        return value.astimezone(JST).isoformat()


class SearchResponse(BaseModel):
    items: list[SearchResult] = Field(description="At most 10 hits, the closest first.")


class ErrorMessage(BaseModel):
    """The error body of FastAPI's HTTPException (for example a 404)."""

    detail: str
