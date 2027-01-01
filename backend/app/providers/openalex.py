import os
from dataclasses import dataclass
from typing import Any

import requests


OPENALEX_WORKS_URL = "https://api.openalex.org/works"
RESULT_LIMIT = 50


@dataclass(frozen=True)
class Work:
    id: str
    title: str
    abstract: str
    year: int | None
    doi: str | None
    url: str
    authors: str
    venue: str
    publication_type: str
    citation_count: int
    similarity: float = 0.0


def reconstruct_abstract(inverted_index: Any) -> str:
    if not isinstance(inverted_index, dict):
        return ""

    words_by_position = {
        position: word
        for word, positions in inverted_index.items()
        for position in positions
    }
    if not words_by_position:
        return ""
    return " ".join(words_by_position[position] for position in sorted(words_by_position))


def search_works(query: str) -> list[Work]:
    headers = {}
    api_key = os.getenv("OPENALEX_API_KEY")
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    response = requests.get(
        OPENALEX_WORKS_URL,
        params={
            "search": query,
            "filter": "has_abstract:true,type:article|review",
            "sort": "relevance_score:desc",
            "per-page": RESULT_LIMIT,
            "select": (
                "id,doi,title,publication_year,abstract_inverted_index,"
                "authorships,primary_location,type,cited_by_count"
            ),
        },
        headers=headers,
        timeout=20,
    )
    response.raise_for_status()

    works = []
    for result in response.json().get("results", []):
        abstract = reconstruct_abstract(result.get("abstract_inverted_index"))
        if not abstract:
            continue

        authors = [
            authorship.get("author", {}).get("display_name")
            for authorship in result.get("authorships", [])
            if authorship.get("author", {}).get("display_name")
        ]
        author_text = ", ".join(authors[:3])
        if len(authors) > 3:
            author_text += " et al."

        location = result.get("primary_location") or {}
        source = location.get("source") or {}
        work_id = result.get("id", "")
        doi = result.get("doi")
        works.append(
            Work(
                id=work_id,
                title=result.get("title") or "Untitled scholarly work",
                abstract=abstract,
                year=result.get("publication_year"),
                doi=doi,
                url=doi or work_id,
                authors=author_text or "Author information unavailable",
                venue=source.get("display_name") or "Venue information unavailable",
                publication_type=result.get("type") or "article",
                citation_count=result.get("cited_by_count") or 0,
            )
        )
    return works
