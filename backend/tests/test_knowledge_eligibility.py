from unittest import TestCase
from unittest.mock import patch

from app.knowledge.__main__ import CORPUS
from app.knowledge.ingestion import _records, prepare_demo


class EligibilityTests(TestCase):
    def test_demo_preserves_review_metadata_and_existing_chunk_ids(self):
        strict, held = prepare_demo(CORPUS)
        demo, demo_held = prepare_demo(CORPUS, synthetic_demo=True)
        manifest = _records(CORPUS, "knowledge_documents/document_manifest.json", "documents")
        self.assertEqual(demo_held, [])
        self.assertEqual({chunk.source_id for chunk in demo}, {row["document_id"] for row in manifest})
        self.assertEqual(len({chunk.id for chunk in demo}), len(demo))
        self.assertEqual(len({" ".join(chunk.text.casefold().split()) for chunk in demo}), len(demo))
        self.assertEqual(
            len({" ".join(row["content"].casefold().split()) for row in manifest}),
            len(manifest),
        )
        self.assertEqual(len(held), 10)
        self.assertEqual(len(strict), 22)
        self.assertLess({chunk.id for chunk in strict}, {chunk.id for chunk in demo})
        self.assertEqual(
            {chunk.source_id for chunk in demo if chunk.requires_practitioner_review},
            {row["document_id"] for row in manifest if row["requires_practitioner_review"]},
        )
        self.assertTrue(any(chunk.related_document_ids for chunk in demo))

    def test_demo_rejects_non_synthetic_sources(self):
        def records(root, locator, key):
            rows = _records(root, locator, key)
            if key == "documents":
                rows[0]["synthetic"] = False
            return rows

        with patch("app.knowledge.ingestion._records", side_effect=records):
            with self.assertRaisesRegex(ValueError, "marked synthetic"):
                prepare_demo(CORPUS, synthetic_demo=True)
