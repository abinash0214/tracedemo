import os
import unittest
from unittest.mock import Mock, patch

import requests

from backend.app.providers.fact_check_tools import (
    FactCheckToolsError,
    search_fact_checks,
)


class FactCheckToolsTests(unittest.TestCase):
    @patch.dict(os.environ, {"FACT_CHECK_TOOLS_API_KEY": ""})
    @patch("backend.app.providers.fact_check_tools.requests.get")
    def test_missing_key_skips_lookup(self, get):
        self.assertIsNone(search_fact_checks("claim text"))
        get.assert_not_called()

    @patch.dict(os.environ, {"FACT_CHECK_TOOLS_API_KEY": "test-key"})
    @patch("backend.app.providers.fact_check_tools.requests.get")
    def test_maps_publisher_reviews_without_rating_them(self, get):
        response = Mock()
        response.json.return_value = {
            "claims": [
                {
                    "text": "Claim as indexed by the fact-check provider",
                    "claimant": "Public official",
                    "claimDate": "2026-01-01",
                    "claimReview": [
                        {
                            "publisher": {"name": "Fact checker"},
                            "url": "https://example.test/review",
                            "title": "Review headline",
                            "reviewDate": "2026-01-02",
                            "textualRating": "False",
                            "languageCode": "en",
                        }
                    ],
                }
            ]
        }
        get.return_value = response

        reviews = search_fact_checks("claim text")

        self.assertEqual(len(reviews), 1)
        self.assertEqual(reviews[0].publisher, "Fact checker")
        self.assertEqual(reviews[0].textual_rating, "False")
        self.assertEqual(
            get.call_args.kwargs["params"]["key"],
            "test-key",
        )

    @patch.dict(os.environ, {"FACT_CHECK_TOOLS_API_KEY": "test-key"})
    @patch("backend.app.providers.fact_check_tools.requests.get")
    def test_provider_failure_is_reported_as_provider_error(self, get):
        get.side_effect = requests.Timeout("timeout")

        with self.assertRaises(FactCheckToolsError):
            search_fact_checks("claim text")

    @patch.dict(os.environ, {"FACT_CHECK_TOOLS_API_KEY": "test-key"})
    @patch("backend.app.providers.fact_check_tools.requests.get")
    def test_skips_reviews_without_safe_http_urls(self, get):
        response = Mock()
        response.json.return_value = {
            "claims": [
                {
                    "claimReview": [
                        {"url": "javascript:alert(1)"},
                        {"title": "Missing URL"},
                    ]
                }
            ]
        }
        get.return_value = response

        self.assertEqual(search_fact_checks("claim text"), [])


if __name__ == "__main__":
    unittest.main()
