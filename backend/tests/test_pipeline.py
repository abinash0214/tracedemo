import unittest
from dataclasses import replace
from threading import Barrier
from unittest.mock import Mock, patch

from backend.app.pipeline import investigate
from backend.app.providers.openalex import Work
from backend.app.schemas import (
    ClaimExtraction,
    EvidenceJudgement,
    EvidenceJudgements,
    ExtractedClaim,
    FactCheckReference,
)


class InvestigationPipelineTests(unittest.TestCase):
    @patch("backend.app.pipeline.search_fact_checks")
    @patch("backend.app.pipeline.search_works")
    @patch("backend.app.pipeline.extract_claims")
    def test_searches_multiple_claims_concurrently(self, extract, search, _fact_checks):
        drafts = [
            ExtractedClaim(original=f"Claim {index}", english=f"Claim {index}", query=f"query {index}")
            for index in range(2)
        ]
        extract.return_value = ClaimExtraction(claims=drafts)
        search_barrier = Barrier(2)

        def wait_for_other_search(_query):
            search_barrier.wait(timeout=5)
            return []

        search.side_effect = wait_for_other_search

        result = investigate("Two claims to investigate.", None, None)

        self.assertEqual(len(result.claims), 2)
        self.assertEqual(search.call_count, 2)

    @patch("backend.app.pipeline.search_fact_checks", return_value=None)
    @patch("backend.app.pipeline.judge_abstracts")
    @patch("backend.app.pipeline.rank_works")
    @patch("backend.app.pipeline.search_works")
    @patch("backend.app.pipeline.extract_claims")
    def test_only_quote_verified_unique_evidence_is_counted(
        self,
        extract,
        search,
        rank,
        judge,
        fact_checks,
    ):
        quote = "A validated abstract sentence with enough characters."
        draft = ExtractedClaim(
            original="The original claim",
            english="The translated claim",
            query="neutral research query",
        )
        item = Work(
            id="https://openalex.org/W1",
            title="A study",
            abstract=quote,
            year=2024,
            doi=None,
            url="https://openalex.org/W1",
            authors="Researcher",
            venue="Journal",
            publication_type="article",
            citation_count=10,
            similarity=0.87,
        )
        extract.return_value = ClaimExtraction(claims=[draft])
        fact_check_reference = FactCheckReference(
            claim_text="The English claim",
            publisher="Independent fact checker",
            url="https://example.test/review",
            title="Prior review",
            textual_rating="False",
        )
        fact_checks.return_value = [fact_check_reference]
        duplicate = replace(
            item,
            id="https://openalex.org/W2",
            title="Another record for the same abstract",
        )
        search.return_value = [item, duplicate]
        rank.return_value = [item]
        judge.return_value = EvidenceJudgements(items=[
            EvidenceJudgement(id=0, stance="supports", quote=quote),
            EvidenceJudgement(id=0, stance="contradicts", quote=quote),
            EvidenceJudgement(id=0, stance="supports", quote="Not present in the abstract."),
        ])

        progress = Mock()
        result = investigate(
            "original input is not persisted",
            None,
            None,
            progress=progress,
        )
        finding = result.claims[0]

        self.assertEqual(result.input_type, "text")
        self.assertEqual(finding.verdict, "Supported")
        self.assertEqual(finding.fact_check_status, "searched")
        self.assertEqual(finding.fact_checks, [fact_check_reference])
        self.assertEqual(len(finding.evidence), 1)
        self.assertEqual(finding.candidate_count, 2)
        self.assertEqual(finding.reviewed_count, 1)
        self.assertEqual(finding.rejected_quote_count, 0)
        self.assertEqual(finding.knowledge_graph.edges[0].relation, "SUPPORTS")
        search.assert_called_once_with("neutral research query")
        rank.assert_called_once_with("The translated claim", [item])
        judge.assert_called_once()
        self.assertEqual(
            [call.args[0] for call in progress.call_args_list],
            ["extracting", "searching", "ranking", "judging", "saving"],
        )


if __name__ == "__main__":
    unittest.main()
