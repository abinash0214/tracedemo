import re
import unicodedata
from collections.abc import Iterable
from typing import Literal


Stance = Literal["supports", "contradicts", "unaddressed"]
VALID_STANCES = {"supports", "contradicts", "unaddressed"}
MIN_QUOTE_LENGTH = 21


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold()
    return re.sub(r"\s+", " ", text).strip()


def quote_ok(quote: str, text: str) -> bool:
    normalized_quote = _normalize(quote)
    return (
        len(normalized_quote) >= MIN_QUOTE_LENGTH
        and normalized_quote in _normalize(text)
    )


def verdict(stances: Iterable[Stance]) -> str:
    observed = set(stances)
    unknown = observed - VALID_STANCES
    if unknown:
        raise ValueError(f"Unknown stance(s): {', '.join(sorted(unknown))}")

    supports = "supports" in observed
    contradicts = "contradicts" in observed
    if supports and contradicts:
        return "Mixed"
    if supports:
        return "Supported"
    if contradicts:
        return "Contradicted"
    return "Insufficient evidence"
