from unittest import TestCase

from app.knowledge.chunking import MAX_BYTES, split_markdown


class ChunkingTests(TestCase):
    def test_headings_and_policy_exceptions_stay_together(self):
        source = (
            "# Clinic guide\n## Cancellation\nGive notice. Exceptions apply.\n\n"
            "Contact reception for exceptions.\n## Payments\nPay at reception."
        )
        chunks = list(split_markdown("Clinic guide", source))
        self.assertEqual([heading for heading, _ in chunks], [
            "Clinic guide > Cancellation", "Clinic guide > Payments",
        ])
        self.assertIn("Contact reception for exceptions.", chunks[0][1])
        self.assertNotIn("Pay at reception", chunks[0][1])
        self.assertEqual(chunks, list(split_markdown("Clinic guide", source)))

    def test_long_table_preserves_header_and_respects_utf8_budget(self):
        header = "| Service | Notes |\n| --- | --- |"
        rows = [f"| Item {i} | {'é' * 100} |" for i in range(20)]
        source = f"## Services\n{header}\n" + "\n".join(rows)
        chunks = [text for _, text in split_markdown("Guide", source)]
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(header in text and len(text.encode()) <= MAX_BYTES for text in chunks))
        for row in rows:
            self.assertEqual(sum(row in text for text in chunks), 1)
