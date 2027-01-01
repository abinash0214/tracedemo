import unittest

from backend.app.analysis import (
    confidence,
    derive_verdict,
    knowledge_graph,
    quote_matches,
)
from backend.app.schemas import EvidenceItem


def evidence(stance, work_id, publication_type="article"):
    return EvidenceItem(
        id=f"evidence-{work_id}",
        work_id=work_id,
        stance=stance,
        quote="A source-verified sentence with enough characters.",
        title=f"Study {work_id}",
        authors="Researcher",
        venue="Research Journal",
        year=2024,
        doi=None,
        url=f"https://openalex.org/{work_id}",
        publication_type=publication_type,
        citation_count=12,
        similarity=0.8,
        source_signals=["Indexed in OpenAlex"],
    )


class QuoteVerificationTests(unittest.TestCase):
    def test_quote_match_normalizes_case_unicode_and_whitespace(self):
        self.assertTrue(
            quote_matches(
                "THE ﬁnding\nwas statistically significant for participants.",
                "The finding was statistically significant for participants.",
            )
        )

    def test_quote_must_be_long_enough_and_present(self):
        self.assertFalse(quote_matches("A short quote.", "A short quote."))
        self.assertFalse(
            quote_matches(
                "A sentence absent from this particular source abstract.",
                "An unrelated source abstract reports something else.",
            )
        )


class EvidenceAssessmentTests(unittest.TestCase):
    def test_verdict_uses_only_counted_support_and_contradiction(self):
        self.assertEqual(derive_verdict([]), "Insufficient evidence")
        self.assertEqual(derive_verdict([evidence("supports", "W1")]), "Supported")
        self.assertEqual(derive_verdict([evidence("contradicts", "W2")]), "Contradicted")
        self.assertEqual(
            derive_verdict([
                evidence("supports", "W1"),
                evidence("contradicts", "W2"),
            ]),
            "Mixed",
        )

    def test_confidence_is_heuristic_and_drops_for_mixed_evidence(self):
        consistent, band = confidence([
            evidence("supports", f"W{index}", "review")
            for index in range(1, 6)
        ])
        mixed, _ = confidence([
            evidence("supports", "W1"),
            evidence("contradicts", "W2"),
        ])

        self.assertEqual(consistent, 97)
        self.assertEqual(band, "High")
        self.assertLess(mixed, consistent)
        self.assertEqual(confidence([]), (0, "Low"))

    def test_knowledge_graph_links_sources_to_claim_with_stance(self):
        graph = knowledge_graph(
            "claim-1",
            "The claim",
            [evidence("contradicts", "W1")],
        )

        self.assertEqual(len(graph.nodes), 2)
        self.assertEqual(graph.edges[0].source, "W1")
        self.assertEqual(graph.edges[0].target, "claim:claim-1")
        self.assertEqual(graph.edges[0].relation, "CONTRADICTS")


if __name__ == "__main__":
    unittest.main()
