import os
from dataclasses import replace
from functools import lru_cache

import numpy as np
import requests

from backend.app.providers.openalex import Work


class EmbeddingModelError(RuntimeError):
    pass


@lru_cache(maxsize=1)
def _embedder():
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as error:
        raise EmbeddingModelError(
            "Install the backend dependencies to enable semantic retrieval."
        ) from error

    try:
        return SentenceTransformer(
            os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
        )
    except (OSError, RuntimeError, requests.RequestException) as error:
        raise EmbeddingModelError(
            "Could not load the sentence-transformer model. Check model access and EMBEDDING_MODEL."
        ) from error


def rank_works(query: str, works: list[Work], limit: int = 5) -> list[Work]:
    if not works:
        return []

    texts = [f"{work.title}\n{work.abstract}" for work in works]
    try:
        vectors = _embedder().encode(
            [query, *texts],
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
    except (OSError, RuntimeError, ValueError, requests.RequestException) as error:
        raise EmbeddingModelError("Semantic retrieval failed while encoding abstracts.") from error
    scores = np.asarray(vectors[1:] @ vectors[0]).reshape(-1)
    ranked_indices = np.argsort(scores)[::-1][:limit]
    return [
        replace(works[int(index)], similarity=float(scores[index]))
        for index in ranked_indices
    ]
