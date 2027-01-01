import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from collections.abc import Callable
from time import perf_counter
from uuid import uuid4

from backend.app.analysis import (
    confidence,
    derive_verdict,
    explanation,
    knowledge_graph,
    normalize_quote,
    quote_matches,
)
from backend.app.providers.gemini import extract_claims, judge_abstracts
from backend.app.providers.fact_check_tools import (
    FactCheckToolsError,
    search_fact_checks,
)
from backend.app.providers.openalex import Work, search_works
from backend.app.retrieval import rank_works
from backend.app.schemas import (
    ClaimFinding,
    EvidenceItem,
    FactCheckReference,
    FactCheckStatus,
    InvestigationResponse,
)


logger = logging.getLogger(__name__)


def _deduplicate_abstracts(works: list[Work]) -> list[Work]:
    unique_works: list[Work] = []
    seen_abstracts: set[str] = set()
    for work in works:
        abstract = normalize_quote(work.abstract)
        if abstract in seen_abstracts:
            continue
        seen_abstracts.add(abstract)
        unique_works.append(work)
    return unique_works


def _source_signals(work: Work) -> list[str]:
    signals = [
        "Indexed as a scholarly work by OpenAlex",
        "Review article" if work.publication_type == "review" else "Research article",
    ]
    if work.doi:
        signals.append("DOI available")
    if work.citation_count:
        signals.append(f"Cited by {work.citation_count} works")
    return signals


def _investigate_claim(
    draft,
    candidates: list[Work],
    fact_check_status: FactCheckStatus,
    fact_checks: list[FactCheckReference],
    progress: Callable[[str, str], None] | None = None,
    claim_index: int = 1,
    claim_count: int = 1,
) -> ClaimFinding:
    claim_id = str(uuid4())
    if progress:
        progress("ranking", f"Ranking {len(candidates)} candidate abstracts…")
    started_at = perf_counter()
    reviewed = rank_works(draft.english, _deduplicate_abstracts(candidates))
    logger.info(
        "Abstract ranking for claim %d/%d took %.2fs (%d candidates, %d reviewed)",
        claim_index,
        claim_count,
        perf_counter() - started_at,
        len(candidates),
        len(reviewed),
    )
    evidence: list[EvidenceItem] = []
    rejected_quotes = 0

    if reviewed:
        if progress:
            progress(
                "judging",
                f"Checking the top {len(reviewed)} abstracts for claim {claim_index} of {claim_count}…",
            )
        started_at = perf_counter()
        passages = "\n\n".join(
            f"[{index}] {work.title}\n{work.abstract}"
            for index, work in enumerate(reviewed)
        )
        judgements = judge_abstracts(draft.english, passages)
        logger.info(
            "Gemini evidence judgment for claim %d/%d took %.2fs",
            claim_index,
            claim_count,
            perf_counter() - started_at,
        )
        seen_work_ids = set()
        for judgement in judgements.items:
            if not 0 <= judgement.id < len(reviewed):
                continue
            work = reviewed[judgement.id]
            if work.id in seen_work_ids:
                continue
            if judgement.stance == "unaddressed":
                continue
            if not quote_matches(judgement.quote, work.abstract):
                rejected_quotes += 1
                continue

            seen_work_ids.add(work.id)
            evidence.append(
                EvidenceItem(
                    id=str(uuid4()),
                    work_id=work.id,
                    stance=judgement.stance,
                    quote=judgement.quote,
                    title=work.title,
                    authors=work.authors,
                    venue=work.venue,
                    year=work.year,
                    doi=work.doi,
                    url=work.url,
                    publication_type=work.publication_type,
                    citation_count=work.citation_count,
                    similarity=work.similarity,
                    source_signals=_source_signals(work),
                )
            )

    result_verdict = derive_verdict(evidence)
    confidence_score, confidence_band = confidence(evidence)
    return ClaimFinding(
        id=claim_id,
        original=draft.original,
        english=draft.english,
        query=draft.query,
        verdict=result_verdict,
        confidence_score=confidence_score,
        confidence_band=confidence_band,
        explanation=explanation(result_verdict, len(evidence)),
        candidate_count=len(candidates),
        reviewed_count=len(reviewed),
        rejected_quote_count=rejected_quotes,
        evidence=evidence,
        fact_check_status=fact_check_status,
        fact_checks=fact_checks,
        knowledge_graph=knowledge_graph(claim_id, draft.original, evidence),
    )


def investigate(
    text: str | None,
    image: bytes | None,
    mime_type: str | None,
    progress: Callable[[str, str], None] | None = None,
):
    if progress:
        progress("extracting", "Extracting checkable claims…")
    started_at = perf_counter()
    extraction = extract_claims(text, image, mime_type)
    logger.info("Gemini claim extraction took %.2fs", perf_counter() - started_at)
    drafts = extraction.claims[:3]

    def lookup_fact_checks(index: int, draft):
        try:
            references = search_fact_checks(draft.english)
        except FactCheckToolsError:
            logger.warning(
                "Fact Check Tools lookup failed for claim %d/%d",
                index,
                len(drafts),
            )
            return "unavailable", []
        if references is None:
            return "not_configured", []
        logger.info(
            "Fact Check Tools lookup for claim %d/%d found %d reviews",
            index,
            len(drafts),
            len(references),
        )
        return "searched", references

    def search_openalex(index: int, draft):
        search_started_at = perf_counter()
        candidates = search_works(draft.query)
        logger.info(
            "OpenAlex search for claim %d/%d took %.2fs (%d abstracts)",
            index,
            len(drafts),
            perf_counter() - search_started_at,
            len(candidates),
        )
        return candidates

    candidates_by_claim = []
    fact_checks_by_claim = []
    if drafts:
        max_workers = min(6, len(drafts) * 2)
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            search_futures = []
            fact_check_futures = []
            for index, draft in enumerate(drafts, start=1):
                if progress:
                    progress(
                        "searching",
                        f"Searching sources for claim {index} of {len(drafts)}…",
                    )
                search_futures.append(
                    executor.submit(search_openalex, index, draft)
                )
                fact_check_futures.append(
                    executor.submit(lookup_fact_checks, index, draft)
                )
            candidates_by_claim = [future.result() for future in search_futures]
            fact_checks_by_claim = [
                future.result() for future in fact_check_futures
            ]

    claims = [
        _investigate_claim(
            draft,
            candidates_by_claim[index - 1],
            fact_checks_by_claim[index - 1][0],
            fact_checks_by_claim[index - 1][1],
            progress,
            index,
            len(drafts),
        )
        for index, draft in enumerate(drafts, start=1)
    ]
    if progress:
        progress("saving", "Saving the evidence report…")
    return InvestigationResponse(
        id=str(uuid4()),
        created_at=datetime.now(timezone.utc),
        input_type="image" if image is not None else "text",
        claims=claims,
    )
