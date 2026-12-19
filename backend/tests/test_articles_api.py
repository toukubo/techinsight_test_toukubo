"""The article API, through the FastAPI test client, on the test database."""

from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app import seed
from app.main import app

SEED_CSV = "/seed/articles.csv"


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def article_body(**changes) -> dict:
    body = {
        "title": "Title",
        "content": "Body",
        "author": "Ito",
        "category": "Backend",
        "published_at": "2025-01-01T09:00:00+09:00",
    }
    body.update(changes)
    return body


def create(client: TestClient, **changes) -> dict:
    response = client.post("/articles", json=article_body(**changes))
    assert response.status_code == 201, response.text
    return response.json()


# --- the list ---


def test_list_total_counts_all_pages(client: TestClient) -> None:
    for _ in range(3):
        create(client)

    data = client.get("/articles", params={"per_page": 2}).json()

    assert data["total"] == 3
    assert len(data["items"]) == 2


def test_list_is_newest_first_and_larger_id_first_at_the_same_time(
    client: TestClient,
) -> None:
    old = create(client, published_at="2025-01-01T09:00:00+09:00")
    new = create(client, published_at="2025-03-01T09:00:00+09:00")
    same_a = create(client, published_at="2025-02-01T09:00:00+09:00")
    same_b = create(client, published_at="2025-02-01T09:00:00+09:00")
    assert same_b["id"] > same_a["id"]

    items = client.get("/articles").json()["items"]

    assert [item["id"] for item in items] == [
        new["id"],
        same_b["id"],
        same_a["id"],
        old["id"],
    ]


def test_list_per_page_is_20_by_default(client: TestClient) -> None:
    for _ in range(21):
        create(client)

    data = client.get("/articles").json()

    assert len(data["items"]) == 20
    assert data["total"] == 21


def test_list_page_2_has_the_rest(client: TestClient) -> None:
    ids = [create(client)["id"] for _ in range(5)]

    page_1 = client.get("/articles", params={"per_page": 2, "page": 1}).json()
    page_3 = client.get("/articles", params={"per_page": 2, "page": 3}).json()

    # The same time everywhere, so the order is the larger id first.
    assert [item["id"] for item in page_1["items"]] == [ids[4], ids[3]]
    assert [item["id"] for item in page_3["items"]] == [ids[0]]


def test_list_per_page_100_is_allowed_and_101_is_422(client: TestClient) -> None:
    assert client.get("/articles", params={"per_page": 100}).status_code == 200
    assert client.get("/articles", params={"per_page": 101}).status_code == 422


def test_list_category_filter(client: TestClient) -> None:
    create(client, category="Backend")
    create(client, category="Backend")
    create(client, category="DevOps")

    data = client.get("/articles", params={"category": "Backend"}).json()

    assert data["total"] == 2
    assert {item["category"] for item in data["items"]} == {"Backend"}


def test_list_unknown_category_is_422(client: TestClient) -> None:
    assert client.get("/articles", params={"category": "Mobile"}).status_code == 422


# --- the detail ---


def test_detail_returns_the_article(client: TestClient) -> None:
    made = create(client, title="One", content="The whole body")

    response = client.get(f"/articles/{made['id']}")

    assert response.status_code == 200
    assert response.json() == made
    assert response.json()["content"] == "The whole body"


def test_detail_unknown_id_is_404(client: TestClient) -> None:
    assert client.get("/articles/999999").status_code == 404


# --- create ---


def test_create_without_published_at_sets_now_in_jst(client: TestClient) -> None:
    body = article_body()
    del body["published_at"]

    response = client.post("/articles", json=body)

    assert response.status_code == 201
    published_at = response.json()["published_at"]
    assert published_at.endswith("+09:00")
    age = datetime.now().astimezone() - datetime.fromisoformat(published_at)
    assert timedelta(0) <= age < timedelta(minutes=1)


def test_create_keeps_a_time_with_an_offset(client: TestClient) -> None:
    jst = create(client, published_at="2025-06-01T12:00:00+09:00")
    utc = create(client, published_at="2025-06-01T12:00:00+00:00")

    assert jst["published_at"] == "2025-06-01T12:00:00+09:00"
    # The same moment, shown with the offset +09:00.
    assert utc["published_at"] == "2025-06-01T21:00:00+09:00"


def test_create_time_without_offset_is_422(client: TestClient) -> None:
    response = client.post(
        "/articles", json=article_body(published_at="2025-06-01T12:00:00")
    )

    assert response.status_code == 422
    assert client.get("/articles").json()["total"] == 0


def test_create_unknown_category_is_422(client: TestClient) -> None:
    response = client.post("/articles", json=article_body(category="Mobile"))

    assert response.status_code == 422
    assert client.get("/articles").json()["total"] == 0


def test_create_empty_title_is_422(client: TestClient) -> None:
    assert client.post("/articles", json=article_body(title="")).status_code == 422


# --- update ---


def test_update_changes_only_the_sent_fields(client: TestClient) -> None:
    made = create(client, title="Old", content="Old body")

    response = client.patch(f"/articles/{made['id']}", json={"title": "New"})

    assert response.status_code == 200
    assert response.json() == {**made, "title": "New"}
    assert client.get(f"/articles/{made['id']}").json() == {**made, "title": "New"}


def test_update_never_changes_published_at(client: TestClient) -> None:
    made = create(client, published_at="2025-01-01T09:00:00+09:00")

    response = client.patch(
        f"/articles/{made['id']}",
        json={"content": "New body", "published_at": "2030-01-01T00:00:00+09:00"},
    )

    assert response.status_code == 200
    assert response.json()["content"] == "New body"
    assert response.json()["published_at"] == "2025-01-01T09:00:00+09:00"


def test_update_unknown_id_is_404(client: TestClient) -> None:
    assert client.patch("/articles/999999", json={"title": "New"}).status_code == 404


def test_update_unknown_category_is_422(client: TestClient) -> None:
    made = create(client)

    response = client.patch(f"/articles/{made['id']}", json={"category": "Mobile"})

    assert response.status_code == 422
    assert client.get(f"/articles/{made['id']}").json()["category"] == "Backend"


# --- delete ---


def test_delete_then_detail_is_404(client: TestClient) -> None:
    made = create(client)

    assert client.delete(f"/articles/{made['id']}").status_code == 204

    assert client.get(f"/articles/{made['id']}").status_code == 404
    assert client.get("/articles").json()["total"] == 0


def test_delete_unknown_id_is_404(client: TestClient) -> None:
    assert client.delete("/articles/999999").status_code == 404


# --- after the import ---


def test_create_after_the_import_gets_the_id_1001(client: TestClient) -> None:
    assert seed.main(SEED_CSV) == 0

    made = create(client)

    assert made["id"] == 1001
    assert client.get("/articles").json()["total"] == 1001
