import unittest
from unittest.mock import Mock, patch

from backend.app.providers.openalex import reconstruct_abstract, search_works


class AbstractIndexTests(unittest.TestCase):
    def test_reconstructs_words_in_position_order(self):
        self.assertEqual(
            reconstruct_abstract({"Research": [2], "supports": [0], "claim.": [1]}),
            "supports claim. Research",
        )

    def test_missing_abstract_is_empty(self):
        self.assertEqual(reconstruct_abstract(None), "")


class OpenAlexSearchTests(unittest.TestCase):
    @patch("backend.app.providers.openalex.requests.get")
    def test_search_returns_abstract_and_source_metadata(self, get):
        response = Mock()
        response.json.return_value = {
            "results": [{
                "id": "https://openalex.org/W123",
                "doi": "https://doi.org/10.1234/example",
                "title": "Scholarly article",
                "publication_year": 2024,
                "abstract_inverted_index": {
                    "Evidence": [3],
                    "supports": [0],
                    "this": [1],
                    "claim.": [2],
                },
                "authorships": [
                    {"author": {"display_name": "A. Researcher"}},
                    {"author": {"display_name": "B. Researcher"}},
                ],
                "primary_location": {
                    "source": {"display_name": "Research Journal"}
                },
                "type": "article",
                "cited_by_count": 42,
            }]
        }
        get.return_value = response

        works = search_works("neutral query")

        self.assertEqual(len(works), 1)
        self.assertEqual(works[0].abstract, "supports this claim. Evidence")
        self.assertEqual(works[0].authors, "A. Researcher, B. Researcher")
        self.assertEqual(works[0].venue, "Research Journal")
        self.assertEqual(works[0].citation_count, 42)
        self.assertEqual(works[0].url, "https://doi.org/10.1234/example")
        params = get.call_args.kwargs["params"]
        self.assertEqual(params["filter"], "has_abstract:true,type:article|review")
        self.assertEqual(params["per-page"], 50)


if __name__ == "__main__":
    unittest.main()
