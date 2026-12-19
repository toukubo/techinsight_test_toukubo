"""One round through the article API: create, read, change, search, delete, read.

Run as: python3 scripts/crud_check.py [the base URL of the API]

It needs the Python standard library only. It prints one line per call: the
method, the path, the status code and the id. The article it makes is deleted
at the end, also when a call in between fails.
"""

import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

# The embedding worker picks up a changed body within a few seconds.
WAIT_SECONDS = 10

NEW_ARTICLE = {
    "title": "crud_check: a temporary article",
    "content": "This article is made by scripts/crud_check.py and is deleted at the end.",
    "author": "crud_check",
    "category": "Backend",
}
# Words on a theme that no article of the CSV has.
NEW_CONTENT = (
    "Growing heirloom tomatoes on a balcony: when to water the seedlings, "
    "how to prune the side shoots, and how to keep aphids away from the leaves."
)
QUERY = "growing tomatoes on a balcony"


def call(base_url: str, method: str, path: str, body: dict | None = None):
    """Send one request. Returns the status code and the parsed body (or None)."""
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(
        base_url + path,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"} if data else {},
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            status, raw = response.status, response.read()
    except urllib.error.HTTPError as e:
        status, raw = e.code, e.read()
    return status, (json.loads(raw) if raw else None)


def main(base_url: str) -> int:
    status, article = call(base_url, "POST", "/articles", NEW_ARTICLE)
    article_id = article["id"] if status == 201 else None
    print(f"POST /articles {status} id={article_id}")
    if article_id is None:
        return 1
    path = f"/articles/{article_id}"

    try:
        status, article = call(base_url, "GET", path)
        print(f"GET {path} {status} id={article_id} published_at={article['published_at']}")
        published_at = article["published_at"]

        status, article = call(base_url, "PATCH", path, {"content": NEW_CONTENT})
        same_time = article["published_at"] == published_at
        print(f"PATCH {path} {status} id={article_id} published_at unchanged={same_time}")

        print(f"wait {WAIT_SECONDS} s for the embedding worker")
        time.sleep(WAIT_SECONDS)

        for mode in ("semantic", "keyword"):
            params = urllib.parse.urlencode({"q": QUERY, "mode": mode})
            status, found = call(base_url, "GET", f"/search?{params}")
            top = found["items"][0]["id"] if found["items"] else None
            print(f"GET /search?q={QUERY}&mode={mode} {status} top id={top}")
    finally:
        status, _ = call(base_url, "DELETE", path)
        print(f"DELETE {path} {status} id={article_id}")

    status, _ = call(base_url, "GET", path)
    print(f"GET {path} {status} id={article_id}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"))
