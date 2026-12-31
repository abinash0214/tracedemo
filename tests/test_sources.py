import unittest
from unittest.mock import Mock, patch

from sources import abstract_text, search


class AbstractTextTests(unittest.TestCase):
    def test_reconstructs_abstract_in_word_order(self):
        self.assertEqual(
            abstract_text({"Research": [2], "supports": [0], "claim.": [1]}),
            "supports claim. Research",
        )

    def test_missing_abstract_index_returns_empty_text(self):
        self.assertEqual(abstract_text(None), "")


class OpenAlexSearchTests(unittest.TestCase):
    @patch("sources.requests.get")
    def test_search_returns_cited_scholarly_abstracts(self, get):
        response = Mock()
        response.json.return_value = {
            "results": [
                {
                    "id": "https://openalex.org/W123",
                    "doi": "https://doi.org/10.1234/example",
                    "title": "A research article",
                    "publication_year": 2024,
                    "abstract_inverted_index": {
                        "Evidence": [3],
                        "supports": [0],
                        "this": [1],
                        "claim.": [2],
                    },
                    "authorships": [
                        {"author": {"display_name": "A. Author"}},
                        {"author": {"display_name": "B. Author"}},
                    ],
                    "primary_location": {
                        "source": {"display_name": "Example Journal"}
                    },
                },
                {"id": "https://openalex.org/W456"},
            ]
        }
        get.return_value = response

        documents = search("neutral research query")

        response.raise_for_status.assert_called_once_with()
        get.assert_called_once()
        params = get.call_args.kwargs["params"]
        self.assertEqual(params["filter"], "has_abstract:true,type:article|review")
        self.assertEqual(params["per-page"], 50)
        self.assertEqual(len(documents), 1)
        self.assertEqual(documents[0]["text"], "supports this claim. Evidence")
        self.assertEqual(documents[0]["authors"], "A. Author, B. Author")
        self.assertEqual(documents[0]["source"], "Example Journal")
        self.assertEqual(documents[0]["url"], "https://doi.org/10.1234/example")
