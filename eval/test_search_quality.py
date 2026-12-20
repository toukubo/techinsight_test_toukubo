"""Opt-in smoke test against a running search API with the original seed IDs."""

import json
import os

import pytest

from run_eval import QUERIES, search


def test_semantic_paraphrase_precision():
    url = os.getenv("EVAL_SEARCH_URL")
    if not url:
        pytest.skip("Set EVAL_SEARCH_URL to a running seeded v1 or v2 search API")
    queries = [json.loads(line) for line in QUERIES.read_text(encoding="utf-8").splitlines()]
    paraphrases = [q for q in queries if q["kind"] == "paraphrase"]
    assert len(paraphrases) == 12
    correct = 0
    for query in paraphrases:
        hits = search(url.rstrip("/"), "semantic", query["query"])
        correct += len(set(query["relevant_ids"]).intersection(hit["id"] for hit in hits))
    # First run: 101/120 on both versions. Flag large regressions only.
    assert correct >= 72, f"Paraphrase Precision@10 fell below 60% ({correct}/120)"
