import os

import requests


OPENALEX = "https://api.openalex.org/works"


def abstract_text(inverted_index):
    if not isinstance(inverted_index, dict):
        return ""

    positioned_words = {
        position: word
        for word, positions in inverted_index.items()
        for position in positions
    }
    return " ".join(positioned_words[position] for position in sorted(positioned_words))


def search(query):
    headers = {}
    api_key = os.getenv("OPENALEX_API_KEY")
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    response = requests.get(
        OPENALEX,
        params={
            "search": query,
            "filter": "has_abstract:true,type:article|review",
            "sort": "relevance_score:desc",
            "per-page": 50,
            "select": (
                "id,doi,title,publication_year,abstract_inverted_index,"
                "authorships,primary_location"
            ),
        },
        headers=headers,
        timeout=20,
    )
    response.raise_for_status()

    documents = []
    for work in response.json().get("results", []):
        abstract = abstract_text(work.get("abstract_inverted_index"))
        if not abstract:
            continue

        authors = [
            authorship.get("author", {}).get("display_name")
            for authorship in work.get("authorships", [])
            if authorship.get("author", {}).get("display_name")
        ]
        author_text = ", ".join(authors[:3])
        if len(authors) > 3:
            author_text += " et al."

        location = work.get("primary_location") or {}
        source = location.get("source") or {}
        documents.append({
            "title": work.get("title") or "Untitled scholarly article",
            "text": abstract,
            "year": work.get("publication_year") or "n.d.",
            "url": work.get("doi") or work.get("id"),
            "authors": author_text,
            "source": source.get("display_name") or "Scholarly article",
        })
    return documents
