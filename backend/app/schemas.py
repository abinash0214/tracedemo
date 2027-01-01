from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


Stance = Literal["supports", "contradicts", "unaddressed"]
Verdict = Literal["Supported", "Contradicted", "Mixed", "Insufficient evidence"]
FactCheckStatus = Literal["not_configured", "searched", "unavailable"]


class ExtractedClaim(BaseModel):
    original: str
    english: str
    query: str


class ClaimExtraction(BaseModel):
    claims: list[ExtractedClaim] = Field(default_factory=list)


class EvidenceJudgement(BaseModel):
    id: int
    stance: Stance
    quote: str


class EvidenceJudgements(BaseModel):
    items: list[EvidenceJudgement] = Field(default_factory=list)


class EvidenceItem(BaseModel):
    id: str
    work_id: str
    stance: Literal["supports", "contradicts"]
    quote: str
    title: str
    authors: str
    venue: str
    year: int | None
    doi: str | None
    url: str
    publication_type: str
    citation_count: int
    similarity: float = Field(ge=-1, le=1)
    source_signals: list[str]


class FactCheckReference(BaseModel):
    claim_text: str
    claimant: str | None = None
    claim_date: str | None = None
    publisher: str
    url: str
    title: str
    review_date: str | None = None
    textual_rating: str | None = None
    language_code: str | None = None


class GraphNode(BaseModel):
    id: str
    type: Literal["claim", "source"]
    label: str
    stance: Literal["supports", "contradicts"] | None = None


class GraphEdge(BaseModel):
    source: str
    target: str
    relation: Literal["SUPPORTS", "CONTRADICTS"]


class KnowledgeGraph(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]


class ClaimFinding(BaseModel):
    id: str
    original: str
    english: str
    query: str
    verdict: Verdict
    confidence_score: int = Field(ge=0, le=100)
    confidence_band: Literal["Low", "Moderate", "High"]
    explanation: str
    candidate_count: int
    reviewed_count: int
    rejected_quote_count: int
    evidence: list[EvidenceItem]
    fact_check_status: FactCheckStatus = "not_configured"
    fact_checks: list[FactCheckReference] = Field(default_factory=list)
    knowledge_graph: KnowledgeGraph


class InvestigationResponse(BaseModel):
    id: str
    created_at: datetime
    input_type: Literal["text", "image"]
    claims: list[ClaimFinding]
