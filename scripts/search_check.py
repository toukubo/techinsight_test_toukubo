"""Print the search results of the 4 queries that were fixed before the build.

Run as: python3 scripts/search_check.py [the base URL of the API]

It needs the Python standard library only. For each query and each mode it
prints the score and the title of every hit, so that a person can read whether
the top hits are on the theme of the query.
"""

import json
import sys
import urllib.parse
import urllib.request

QUERIES = [
    "how to manage state in React",
    "deploy to Kubernetes with no downtime",
    # No article is about this.
    "a recipe for sourdough bread",
    # Japanese, for articles that are in English.
    "データベースのクエリを速くする方法",
]
MODES = ["semantic", "keyword"]


def search(base_url: str, q: str, mode: str) -> list[dict]:
    params = urllib.parse.urlencode({"q": q, "mode": mode})
    with urllib.request.urlopen(f"{base_url}/search?{params}", timeout=60) as response:
        return json.load(response)["items"]


def main(base_url: str) -> None:
    for mode in MODES:
        for q in QUERIES:
            items = search(base_url, q, mode)
            print(f"== {mode} | {q} | {len(items)} results")
            for item in items:
                print(f"  {item['score']:.4f}  [{item['category']}] {item['title']}")
            print()


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000")
