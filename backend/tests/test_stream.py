import asyncio
import unittest
from datetime import datetime, timezone
from unittest.mock import Mock, patch

from backend.app.main import create_investigation_stream
from backend.app.schemas import InvestigationResponse


class InvestigationStreamTests(unittest.TestCase):
    @patch("backend.app.main.save_investigation")
    @patch("backend.app.main.SessionLocal")
    @patch("backend.app.main.investigate")
    def test_streams_progress_and_saved_result(
        self,
        investigate,
        session_factory,
        save,
    ):
        session_factory.return_value = Mock()
        result = InvestigationResponse(
            id="investigation-id",
            created_at=datetime.now(timezone.utc),
            input_type="text",
            claims=[],
        )

        def fake_investigate(text, image, mime_type, progress):
            progress("extracting", "Extracting checkable claims…")
            progress("saving", "Saving the evidence report…")
            return result

        investigate.side_effect = fake_investigate
        response = create_investigation_stream("A checkable factual claim.", None)

        async def collect():
            return "".join([chunk async for chunk in response.body_iterator])

        body = asyncio.run(collect())

        self.assertIn('event: progress\ndata: {"stage": "extracting"', body)
        self.assertIn('event: progress\ndata: {"stage": "saving"', body)
        self.assertIn('event: result\ndata: {"id": "investigation-id"', body)
        save.assert_called_once_with(session_factory.return_value, result)

    @patch("backend.app.main.investigate", side_effect=ValueError("internal detail"))
    def test_streams_safe_error_for_unexpected_failure(self, _investigate):
        response = create_investigation_stream("A checkable factual claim.", None)

        async def collect():
            return "".join([chunk async for chunk in response.body_iterator])

        body = asyncio.run(collect())

        self.assertIn("event: error\n", body)
        self.assertIn(
            "The investigation could not be completed due to an unexpected server error.",
            body,
        )
        self.assertNotIn("internal detail", body)


if __name__ == "__main__":
    unittest.main()
