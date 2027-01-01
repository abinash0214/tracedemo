from datetime import datetime

from sqlalchemy import (
    JSON,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database import Base


class InvestigationRecord(Base):
    __tablename__ = "investigations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    input_type: Mapped[str] = mapped_column(String(12), nullable=False)
    claims: Mapped[list["ClaimRecord"]] = relationship(
        back_populates="investigation",
        cascade="all, delete-orphan",
        order_by="ClaimRecord.position",
    )


class ClaimRecord(Base):
    __tablename__ = "claims"
    __table_args__ = (Index("ix_claims_investigation_id", "investigation_id"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    investigation_id: Mapped[str] = mapped_column(
        ForeignKey("investigations.id", ondelete="CASCADE"), nullable=False
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    original: Mapped[str] = mapped_column(Text, nullable=False)
    english: Mapped[str] = mapped_column(Text, nullable=False)
    query: Mapped[str] = mapped_column(Text, nullable=False)
    verdict: Mapped[str] = mapped_column(String(32), nullable=False)
    confidence_score: Mapped[int] = mapped_column(Integer, nullable=False)
    confidence_band: Mapped[str] = mapped_column(String(16), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    candidate_count: Mapped[int] = mapped_column(Integer, nullable=False)
    reviewed_count: Mapped[int] = mapped_column(Integer, nullable=False)
    rejected_quote_count: Mapped[int] = mapped_column(Integer, nullable=False)
    graph: Mapped[dict] = mapped_column(JSON, nullable=False)
    investigation: Mapped[InvestigationRecord] = relationship(back_populates="claims")
    evidence: Mapped[list["EvidenceRecord"]] = relationship(
        back_populates="claim",
        cascade="all, delete-orphan",
        order_by="EvidenceRecord.title",
    )
    fact_check_lookup: Mapped["FactCheckLookupRecord | None"] = relationship(
        back_populates="claim",
        cascade="all, delete-orphan",
        uselist=False,
    )


class EvidenceRecord(Base):
    __tablename__ = "evidence"
    __table_args__ = (
        UniqueConstraint("claim_id", "work_id", name="uq_evidence_claim_work"),
        Index("ix_evidence_claim_id", "claim_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    claim_id: Mapped[str] = mapped_column(
        ForeignKey("claims.id", ondelete="CASCADE"), nullable=False
    )
    work_id: Mapped[str] = mapped_column(String(255), nullable=False)
    stance: Mapped[str] = mapped_column(String(16), nullable=False)
    quote: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    authors: Mapped[str] = mapped_column(Text, nullable=False)
    venue: Mapped[str] = mapped_column(Text, nullable=False)
    year: Mapped[int | None] = mapped_column(Integer)
    doi: Mapped[str | None] = mapped_column(String(512))
    url: Mapped[str] = mapped_column(Text, nullable=False)
    publication_type: Mapped[str] = mapped_column(String(32), nullable=False)
    citation_count: Mapped[int] = mapped_column(Integer, nullable=False)
    similarity: Mapped[float] = mapped_column(Float, nullable=False)
    source_signals: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    claim: Mapped[ClaimRecord] = relationship(back_populates="evidence")


class FactCheckLookupRecord(Base):
    __tablename__ = "fact_check_lookups"

    claim_id: Mapped[str] = mapped_column(
        ForeignKey("claims.id", ondelete="CASCADE"),
        primary_key=True,
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    references: Mapped[list[dict]] = mapped_column(JSON, nullable=False)
    claim: Mapped[ClaimRecord] = relationship(back_populates="fact_check_lookup")
