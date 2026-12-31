import unittest

from verdict import quote_ok, verdict


class QuoteValidationTests(unittest.TestCase):
    def test_matches_case_unicode_and_whitespace_variants(self):
        self.assertTrue(
            quote_ok(
                "THE ﬁnding\nwas significant in participants.",
                "The finding was significant in participants. Another result.",
            )
        )

    def test_rejects_short_or_missing_quote(self):
        self.assertFalse(quote_ok("A short quote.", "A short quote."))
        self.assertFalse(
            quote_ok(
                "This sentence is not present in the provided abstract.",
                "The abstract contains a different result.",
            )
        )


class VerdictTests(unittest.TestCase):
    def test_combines_stances_from_an_iterator(self):
        self.assertEqual(
            verdict(iter(["supports", "unaddressed", "contradicts"])),
            "Mixed",
        )

    def test_unaddressed_evidence_is_insufficient(self):
        self.assertEqual(verdict(["unaddressed"]), "Insufficient evidence")

    def test_rejects_unknown_stances(self):
        with self.assertRaisesRegex(ValueError, "Unknown stance"):
            verdict(["uncertain"])


if __name__ == "__main__":
    unittest.main()
