import unittest
from datetime import datetime, timezone

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.app.database import Base
from backend.app.schemas import (
    ClaimFinding,
    EvidenceItem,
    FactCheckReference,
    GraphNode,
    InvestigationResponse,
    KnowledgeGraph,
)
from backend.app.storage import load_investigation, save_investigation


class InvestigationStorageTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.session = Session(self.engine)

    def tearDown(self):
        self.session.close()
        self.engine.dispose()

    def test_stores_claims_and_quote_verified_findings_without_raw_input(self):
        result = InvestigationResponse(
            id="investigation-1",
            created_at=datetime.now(timezone.utc),
            input_type="text",
            claims=[
                ClaimFinding(
                    id="claim-1",
                    original="Original claim",
                    english="English claim",
                    query="neutral query",
                    verdict="Supported",
                    confidence_score=70,
                    confidence_band="Moderate",
                    explanation="One abstract supports the claim.",
                    candidate_count=4,
                    reviewed_count=1,
                    rejected_quote_count=0,
                    evidence=[
                        EvidenceItem(
                            id="evidence-1",
                            work_id="https://openalex.org/W1",
                            stance="supports",
                            quote="A validated source quote that is long enough.",
                            title="Study title",
                            authors="Researcher",
                            venue="Journal",
                            year=2024,
                            doi=None,
                            url="https://openalex.org/W1",
                            publication_type="article",
                            citation_count=8,
                            similarity=0.9,
                            source_signals=["Indexed in OpenAlex"],
                        )
                    ],
                    fact_check_status="searched",
                    fact_checks=[
                        FactCheckReference(
                            claim_text="A previously reviewed political claim.",
                            claimant="Public official",
                            claim_date="2026-01-01",
                            publisher="Independent fact checker",
                            url="https://example.test/review",
                            title="Review title",
                            review_date="2026-01-02",
                            textual_rating="False",
                            language_code="en",
                        )
                    ],
                    knowledge_graph=KnowledgeGraph(
                        nodes=[
                            GraphNode(
                                id="claim:claim-1",
                                type="claim",
                                label="Original claim",
                            )
                        ],
                        edges=[],
                    ),
                )
            ],
        )

        save_investigation(self.session, result)
        loaded = load_investigation(self.session, result.id)

        self.assertIsNotNone(loaded)
        self.assertEqual(loaded.claims[0].original, "Original claim")
        self.assertEqual(loaded.claims[0].evidence[0].work_id, "https://openalex.org/W1")
        self.assertEqual(loaded.claims[0].fact_check_status, "searched")
        self.assertEqual(
            loaded.claims[0].fact_checks[0].textual_rating,
            "False",
        )
        self.assertEqual(loaded.claims[0].knowledge_graph.nodes[0].label, "Original claim")


if __name__ == "__main__":
    unittest.main()
