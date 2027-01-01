import unittest
from unittest.mock import Mock, patch

from fastapi import HTTPException
from google.genai import errors

from backend.app.main import create_investigation
from backend.app.providers.gemini import GeminiProviderError, _generate
from backend.app.schemas import ClaimExtraction


class GeminiProviderTests(unittest.TestCase):
    @patch("backend.app.providers.gemini._client")
    def test_provider_error_preserves_upstream_status(self, client_factory):
        client = Mock()
        client.models.generate_content.side_effect = errors.APIError(
            503, {"error": {"status": "UNAVAILABLE"}}
        )
        client_factory.return_value = client

        with self.assertRaises(GeminiProviderError) as raised:
            _generate("prompt", ClaimExtraction)

        self.assertEqual(raised.exception.status_code, 503)

    @patch(
        "backend.app.main.investigate",
        side_effect=GeminiProviderError("upstream unavailable", status_code=503),
    )
    def test_temporary_gemini_outage_returns_retryable_service_unavailable(
        self, _investigate
    ):
        with self.assertRaises(HTTPException) as raised:
            create_investigation("A sufficiently long claim", None, Mock())

        self.assertEqual(raised.exception.status_code, 503)
        self.assertIn("temporarily unavailable", raised.exception.detail)

    @patch(
        "backend.app.main.investigate",
        side_effect=GeminiProviderError("provider failure"),
    )
    def test_other_gemini_errors_remain_bad_gateway(self, _investigate):
        with self.assertRaises(HTTPException) as raised:
            create_investigation("A sufficiently long claim", None, Mock())

        self.assertEqual(raised.exception.status_code, 502)


if __name__ == "__main__":
    unittest.main()
