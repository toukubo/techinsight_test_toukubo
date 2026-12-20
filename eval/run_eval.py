"""Compare keyword and semantic search through HTTP on a seeded test instance.

v1: python3 eval/run_eval.py --search-url http://localhost:8000 --article-url http://localhost:8000
v2: python3 eval/run_eval.py --search-url http://localhost:8001 --article-url http://localhost:8000

Creates, edits and deletes one temporary article after the quality measurements.
Run against the original 1,000 seed IDs. Send stdout to a Markdown file.
"""

import argparse
import json
import math
import statistics
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

MODES = ("keyword", "semantic")
QUERIES = Path(__file__).with_name("queries.jsonl")


def request(url, method="GET", body=None):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json"} if data else {}
    with urlopen(Request(url, data=data, headers=headers, method=method), timeout=60) as response:
        raw = response.read()
    return json.loads(raw) if raw else None


def search(base, mode, query):
    params = urlencode({"mode": mode, "q": query})
    return request(f"{base}/search?{params}")["items"][:10]


def measure(search_url, mode, queries):
    search(search_url, mode, "warmup")
    samples = []
    for query in queries:
        start = time.perf_counter()
        hits = search(search_url, mode, query["query"])
        elapsed_ms = (time.perf_counter() - start) * 1000
        samples.append((query, hits, elapsed_ms))
    return samples


def summarize(samples):
    # Missing positions contribute zero. The six exact-body model checks have
    # fewer than ten relevant IDs, so report their hit rate separately.
    precision = {"same_word": [], "paraphrase": []}
    hit_rate = {"paraphrase": [], "model_check": []}
    titles, related, unrelated, latency = [], [], [], []
    for query, hits, elapsed in samples:
        kind = query["kind"]
        expected = set(query["relevant_ids"])
        ids = [hit["id"] for hit in hits]
        latency.append(elapsed)
        if kind in precision:
            precision[kind].append(len(expected.intersection(ids)) / 10)
        if kind in hit_rate:
            hit_rate[kind].append(bool(expected.intersection(ids[:3])))
        if kind != "unrelated":
            titles.append(len({hit["title"] for hit in hits}))
        if hits:
            scores = unrelated if kind == "unrelated" else related
            scores.append(hits[0]["score"])

    def percent(values):
        return f"{statistics.mean(values):.1%}"

    p95 = sorted(latency)[math.ceil(len(latency) * 0.95) - 1]
    return {
        "same_word": percent(precision["same_word"]),
        "paraphrase": percent(precision["paraphrase"]),
        "hit": f'{percent(hit_rate["paraphrase"])} / {percent(hit_rate["model_check"])}',
        "titles": f"{statistics.mean(titles):.2f}",
        "score": (f"{statistics.mean(related):.3f} / {statistics.mean(unrelated):.3f}"
                  if related and unrelated else "n/a"),
        "latency": f"{statistics.median(latency):.2f} / {p95:.2f}",
    }


def wait_for_index(search_url, article_id, text, start):
    """Record first visibility per mode, polling every 0.5 s for up to 60 s."""
    observed = {}
    while len(observed) < len(MODES):
        tick = time.perf_counter()
        for mode in MODES:
            if mode in observed:
                continue
            if time.perf_counter() - start >= 60:
                raise TimeoutError(f"article {article_id} not visible in {mode} after 60 s")
            hits = search(search_url, mode, text)
            if any(h["id"] == article_id and h["snippet"] == text for h in hits):
                observed[mode] = time.perf_counter() - start
        if len(observed) < len(MODES):
            time.sleep(max(0, tick + 0.5 - time.perf_counter()))
    return observed


def measure_edit(article_url, search_url):
    before = "PostgreSQL query optimization using composite indexes and execution plans"
    after = "Balcony tomatoes and heirloom vegetable gardening"
    article = request(f"{article_url}/articles", "POST", {
        "title": "Temporary search evaluation",
        "content": before, "author": "run_eval", "category": "Backend",
    })
    article_id = article["id"]
    url = f"{article_url}/articles/{article_id}"
    try:
        # Ensure the worker has processed the insert before sending the edit.
        wait_for_index(search_url, article_id, before, time.perf_counter())
        # v1 can serve the new snippet with the old vector. Require a new
        # top-ten entry, not just a change in the text of an existing hit.
        for mode in MODES:
            if any(hit["id"] == article_id for hit in search(search_url, mode, after)):
                raise RuntimeError(
                    f"Invalid edit probe: article {article_id} already in {mode} "
                    "top 10 for the post-edit query"
                )

        start = time.perf_counter()
        request(url, "PATCH", {"content": after})
        return wait_for_index(search_url, article_id, after, start)
    finally:
        request(url, "DELETE")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--search-url", required=True)
    parser.add_argument("--article-url", required=True)
    args = parser.parse_args()
    search_url = args.search_url.rstrip("/")
    article_url = args.article_url.rstrip("/")
    queries = [json.loads(line) for line in QUERIES.read_text(encoding="utf-8").splitlines()]
    results = {mode: summarize(measure(search_url, mode, queries)) for mode in MODES}
    # Keyword ranking scores have different scales and may be absent.
    results["keyword"]["score"] = "n/a"
    delays = measure_edit(article_url, search_url)
    for mode in MODES:
        results[mode]["edit"] = f"{delays[mode]:.2f}"

    print("| 指標 | keyword | semantic |")
    print("|---|---:|---:|")
    for key, label in [
        ("same_word", "画面・Precision@10（同じ語句）"),
        ("paraphrase", "画面・Precision@10（言い換え）"),
        ("titles", "画面・上位10件の異なるタイトル数（関連30問の平均）"),
        ("hit", "エージェント・Hit@3（言い換え / モデル確認）"),
        ("score", "エージェント・1位の平均スコア（関連 / 無関係）"),
        ("edit", "運用・編集から検索反映まで（秒）"),
        ("latency", "運用・応答時間（全34問の中央値 / p95、ms）"),
    ]:
        print(f'| {label} | {results["keyword"][key]} | {results["semantic"][key]} |')


if __name__ == "__main__":
    main()
