import logging
import os
from urllib.parse import urlsplit

import requests

from backend.app.schemas import FactCheckReference


logger = logging.getLogger(__name__)
FACT_CHECK_SEARCH_URL = "https://factchecktools.googleapis.com/v1alpha1/claims:search"
RESULT_LIMIT = 5


class FactCheckToolsError(RuntimeError):
    pass


def search_fact_checks(query: str) -> list[FactCheckReference] | None:
    api_key = os.getenv("FACT_CHECK_TOOLS_API_KEY")
    if not api_key:
        return None

    try:
        response = requests.get(
            FACT_CHECK_SEARCH_URL,
            params={"query": query, "key": api_key, "pageSize": RESULT_LIMIT},
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as error:
        logger.warning(
            "Fact Check Tools request failed (%s).",
            type(error).__name__,
        )
        raise FactCheckToolsError("Fact-check review search failed.") from error

    if not isinstance(payload, dict) or not isinstance(payload.get("claims", []), list):
        raise FactCheckToolsError("Fact-check review search returned an invalid response.")

    references = []
    seen_urls = set()
    for claim in payload.get("claims", []):
        if not isinstance(claim, dict):
            continue
        reviews = claim.get("claimReview", [])
        if not isinstance(reviews, list):
            continue
        for review in reviews:
            if not isinstance(review, dict):
                continue
            url = review.get("url")
            if not isinstance(url, str):
                continue
            parsed_url = urlsplit(url)
            if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
                logger.warning("Skipped a fact-check review with an invalid URL.")
                continue
            if url in seen_urls:
                continue
            seen_urls.add(url)
            publisher = review.get("publisher")
            if not isinstance(publisher, dict):
                publisher = {}
            claim_text = claim.get("text")
            claimant = claim.get("claimant")
            claim_date = claim.get("claimDate")
            publisher_name = publisher.get("name") or publisher.get("site")
            title = review.get("title")
            review_date = review.get("reviewDate")
            rating = review.get("textualRating")
            language_code = review.get("languageCode")
            if not isinstance(claim_text, str):
                claim_text = query
            if not isinstance(claimant, str):
                claimant = None
            if not isinstance(claim_date, str):
                claim_date = None
            if not isinstance(publisher_name, str):
                publisher_name = "Publisher not provided"
            if not isinstance(title, str):
                title = "Fact-check review"
            if not isinstance(review_date, str):
                review_date = None
            if not isinstance(rating, str):
                rating = None
            if not isinstance(language_code, str):
                language_code = None
            references.append(
                FactCheckReference(
                    claim_text=claim_text,
                    claimant=claimant,
                    claim_date=claim_date,
                    publisher=publisher_name,
                    url=url,
                    title=title,
                    review_date=review_date,
                    textual_rating=rating,
                    language_code=language_code,
                )
            )
            if len(references) == RESULT_LIMIT:
                return references
    return references
