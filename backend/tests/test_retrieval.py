import unittest
from unittest.mock import patch

import numpy as np

from backend.app.providers.openalex import Work
from backend.app.retrieval import rank_works


class FakeEmbedder:
    def encode(self, texts, **_kwargs):
        return np.array([[1, 0], [0.6, 0.8], [0.9, 0.1]], dtype=float)


def work(work_id):
    return Work(
        id=work_id,
        title=work_id,
        abstract=f"Abstract for {work_id}",
        year=2024,
        doi=None,
        url=work_id,
        authors="Researcher",
        venue="Journal",
        publication_type="article",
        citation_count=0,
    )


class SemanticRetrievalTests(unittest.TestCase):
    @patch("backend.app.retrieval._embedder", return_value=FakeEmbedder())
    def test_ranks_by_cosine_similarity_and_limits_results(self, _embedder):
        ranked = rank_works("claim", [work("first"), work("second")], limit=1)

        self.assertEqual(len(ranked), 1)
        self.assertEqual(ranked[0].id, "second")
        self.assertAlmostEqual(ranked[0].similarity, 0.9)


if __name__ == "__main__":
    unittest.main()
