from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from backend.app.models import (
    ClaimRecord,
    EvidenceRecord,
    FactCheckLookupRecord,
    InvestigationRecord,
)
from backend.app.schemas import (
    ClaimFinding,
    EvidenceItem,
    FactCheckReference,
    InvestigationResponse,
    KnowledgeGraph,
)


def save_investigation(
    session: Session,
    result: InvestigationResponse,
) -> None:
    record = InvestigationRecord(
        id=result.id,
        created_at=result.created_at,
        input_type=result.input_type,
        claims=[
            ClaimRecord(
                id=claim.id,
                position=position,
                original=claim.original,
                english=claim.english,
                query=claim.query,
                verdict=claim.verdict,
                confidence_score=claim.confidence_score,
                confidence_band=claim.confidence_band,
                explanation=claim.explanation,
                candidate_count=claim.candidate_count,
                reviewed_count=claim.reviewed_count,
                rejected_quote_count=claim.rejected_quote_count,
                graph=claim.knowledge_graph.model_dump(mode="json"),
                fact_check_lookup=FactCheckLookupRecord(
                    status=claim.fact_check_status,
                    references=[
                        reference.model_dump()
                        for reference in claim.fact_checks
                    ],
                ),
                evidence=[
                    EvidenceRecord(claim_id=claim.id, **item.model_dump())
                    for item in claim.evidence
                ],
            )
            for position, claim in enumerate(result.claims)
        ],
    )
    session.add(record)
    session.commit()


def load_investigation(session: Session, investigation_id: str) -> InvestigationResponse | None:
    statement = (
        select(InvestigationRecord)
        .where(InvestigationRecord.id == investigation_id)
        .options(
            selectinload(InvestigationRecord.claims).selectinload(ClaimRecord.evidence),
            selectinload(InvestigationRecord.claims).selectinload(
                ClaimRecord.fact_check_lookup
            ),
        )
    )
    record = session.scalar(statement)
    if record is None:
        return None

    claims = [
        ClaimFinding(
            id=claim.id,
            original=claim.original,
            english=claim.english,
            query=claim.query,
            verdict=claim.verdict,
            confidence_score=claim.confidence_score,
            confidence_band=claim.confidence_band,
            explanation=claim.explanation,
            candidate_count=claim.candidate_count,
            reviewed_count=claim.reviewed_count,
            rejected_quote_count=claim.rejected_quote_count,
            fact_check_status=(
                claim.fact_check_lookup.status
                if claim.fact_check_lookup is not None
                else "not_configured"
            ),
            fact_checks=[
                FactCheckReference.model_validate(reference)
                for reference in (
                    claim.fact_check_lookup.references
                    if claim.fact_check_lookup is not None
                    else []
                )
            ],
            evidence=[
                EvidenceItem(
                    id=item.id,
                    work_id=item.work_id,
                    stance=item.stance,
                    quote=item.quote,
                    title=item.title,
                    authors=item.authors,
                    venue=item.venue,
                    year=item.year,
                    doi=item.doi,
                    url=item.url,
                    publication_type=item.publication_type,
                    citation_count=item.citation_count,
                    similarity=item.similarity,
                    source_signals=item.source_signals,
                )
                for item in claim.evidence
            ],
            knowledge_graph=KnowledgeGraph.model_validate(claim.graph),
        )
        for claim in record.claims
    ]
    return InvestigationResponse(
        id=record.id,
        created_at=record.created_at,
        input_type=record.input_type,
        claims=claims,
    )
