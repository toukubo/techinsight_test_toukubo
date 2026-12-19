"""Loads the embedding model once per process and turns text into vectors.

The model files are read from `settings.model_dir` (they are inside the image).
Nothing is downloaded at run time.
"""

import json
from functools import lru_cache
from pathlib import Path

import numpy as np
import torch
from transformers import AutoModel, AutoTokenizer

from app.config import settings

DOCUMENT_BATCH_SIZE = 16


class _Embedder:
    def __init__(self) -> None:
        model_dir = Path(settings.model_dir)

        # The official prefixes for queries and documents come with the model.
        prompts = json.loads(
            (model_dir / "config_sentence_transformers.json").read_text()
        )["prompts"]
        self.query_prefix: str = prompts["query"]
        self.document_prefix: str = prompts["document"]

        self.tokenizer = AutoTokenizer.from_pretrained(model_dir, local_files_only=True)
        # `trust_remote_code` runs `modeling_qwen3_bidirectional.py` from model_dir:
        # the model needs this code, and it is pinned to the same revision as the weights.
        self.model = AutoModel.from_pretrained(
            model_dir,
            local_files_only=True,
            trust_remote_code=True,
            dtype=torch.float32,
        )
        self.model.eval()

    def encode(self, texts: list[str]) -> np.ndarray:
        inputs = self.tokenizer(
            texts,
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=settings.embedding_max_tokens,
        )
        with torch.inference_mode():
            hidden = self.model(**inputs).last_hidden_state

            # Mean of the token vectors, without the padding tokens.
            mask = inputs["attention_mask"].unsqueeze(-1).to(hidden.dtype)
            pooled = (hidden * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1e-9)

            # The model gives 2,048 values. Keep the first `embedding_dim`
            # and scale the vector to length 1 again.
            cut = pooled[:, : settings.embedding_dim]
            unit = torch.nn.functional.normalize(cut, p=2, dim=1)
        return unit.to(torch.float32).numpy()


@lru_cache(maxsize=1)
def _embedder() -> _Embedder:
    return _Embedder()


def embed_query(text: str) -> np.ndarray:
    """One search text -> one vector of `embedding_dim` float32 values."""
    embedder = _embedder()
    return embedder.encode([embedder.query_prefix + text])[0]


def embed_documents(texts: list[str]) -> np.ndarray:
    """Article bodies -> one row of `embedding_dim` float32 values per body."""
    embedder = _embedder()
    rows = [
        embedder.encode(
            [embedder.document_prefix + t for t in texts[i : i + DOCUMENT_BATCH_SIZE]]
        )
        for i in range(0, len(texts), DOCUMENT_BATCH_SIZE)
    ]
    if not rows:
        return np.empty((0, settings.embedding_dim), dtype=np.float32)
    return np.concatenate(rows)
