import re
import unicodedata

from backend.app.schemas import EvidenceItem, GraphEdge, GraphNode, KnowledgeGraph, Verdict


def normalize_quote(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", text).casefold()
    return re.sub(r"\s+", " ", normalized).strip()


def quote_matches(quote: str, source_text: str) -> bool:
    normalized_quote = normalize_quote(quote)
    return len(normalized_quote) >= 21 and normalized_quote in normalize_quote(source_text)


def derive_verdict(evidence: list[EvidenceItem]) -> Verdict:
    stances = {item.stance for item in evidence}
    if stances == {"supports", "contradicts"}:
        return "Mixed"
    if stances == {"supports"}:
        return "Supported"
    if stances == {"contradicts"}:
        return "Contradicted"
    return "Insufficient evidence"


def confidence(evidence: list[EvidenceItem]) -> tuple[int, str]:
    if not evidence:
        return 0, "Low"

    support_count = sum(item.stance == "supports" for item in evidence)
    contradiction_count = len(evidence) - support_count
    agreement = max(support_count, contradiction_count) / len(evidence)
    coverage = min(len(evidence) / 5, 1)
    source_quality = sum(
        0.85 if item.publication_type == "review" else 0.7
        for item in evidence
    ) / len(evidence)

    # This is an evidence-coverage heuristic, not a calibrated probability.
    score = round(100 * (0.45 * coverage + 0.35 * agreement + 0.2 * source_quality))
    band = "High" if score >= 75 else "Moderate" if score >= 50 else "Low"
    return score, band


def explanation(verdict: Verdict, evidence_count: int) -> str:
    if verdict == "Mixed":
        return (
            f"Quote-verified scholarly abstracts include support and contradiction "
            f"({evidence_count} evidence items)."
        )
    if verdict == "Supported":
        return (
            f"At least one quote-verified abstract supports the claim, with no "
            f"counted contradiction ({evidence_count} evidence items)."
        )
    if verdict == "Contradicted":
        return (
            f"At least one quote-verified abstract contradicts the claim, with no "
            f"counted support ({evidence_count} evidence items)."
        )
    return "No supporting or contradicting abstract passed the quote and relevance checks."


def knowledge_graph(claim_id: str, claim: str, evidence: list[EvidenceItem]) -> KnowledgeGraph:
    nodes = [GraphNode(id=f"claim:{claim_id}", type="claim", label=claim)]
    edges = []
    for item in evidence:
        nodes.append(
            GraphNode(
                id=item.work_id,
                type="source",
                label=item.title,
                stance=item.stance,
            )
        )
        edges.append(
            GraphEdge(
                source=item.work_id,
                target=f"claim:{claim_id}",
                relation="SUPPORTS" if item.stance == "supports" else "CONTRADICTS",
            )
        )
    return KnowledgeGraph(nodes=nodes, edges=edges)
