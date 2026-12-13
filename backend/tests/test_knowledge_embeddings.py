from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import IsolatedAsyncioTestCase, TestCase

import httpx

from app.knowledge.embeddings import EmbeddingCheckpoint, EmbeddingError, GeminiEmbeddings
from app.knowledge.fusion import reciprocal_rank_fusion
from app.knowledge.ingestion import prepare_demo, promotion_records


class EmbeddingTests(IsolatedAsyncioTestCase):
    async def test_resume_after_timeout_and_embed_only_new_content(self):
        requests = []
        available = False

        def respond(request):
            import json

            text = json.loads(request.content)["requests"][0]["content"]["parts"][0]["text"]
            requests.append(text)
            if text == "Second" and not available:
                raise httpx.ReadTimeout("simulated")
            return httpx.Response(200, json={"embeddings": [{"values": [1.0] * 768}]})

        with TemporaryDirectory() as directory:
            path = Path(directory) / "checkpoint.sqlite3"
            async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
                provider = GeminiEmbeddings(client, "fake-test-key", attempts=1)
                with self.assertRaises(EmbeddingError):
                    await EmbeddingCheckpoint(path).embed(provider, ["First", "Second"], batch_size=1)
                available = True
                await EmbeddingCheckpoint(path).embed(provider, ["First", "Second", "First"], batch_size=1)
                await EmbeddingCheckpoint(path).embed(provider, ["Second", "Edited"], batch_size=1)
        self.assertEqual(requests, ["First", "Second", "Second", "Edited"])


class FusionTests(TestCase):
    def test_fusion_deduplicates_each_branch(self):
        ranked = reciprocal_rank_fusion(["a", "a", "b"], ["b", "c"])
        self.assertEqual([chunk for chunk, _ in ranked], ["b", "a", "c"])


class CorpusTests(TestCase):
    def test_demo_excludes_held_documents_and_separates_expired_offers(self):
        root = (
            Path(__file__).resolve().parents[1]
            / "app/data/demo/aurelia_demo_dataset/aurelia_demo_dataset"
        )
        chunks, held = prepare_demo(root)
        self.assertTrue(chunks)
        self.assertIn("DOC-002", held)
        self.assertTrue({item.source_id for item in chunks}.isdisjoint(held))
        self.assertEqual(prepare_demo(root)[0], chunks)

        as_of = date(2026, 12, 12)
        current = promotion_records(root, as_of=as_of)
        history = promotion_records(root, as_of=as_of, history=True)
        self.assertNotIn("PROMO-002", {item["promotion_id"] for item in current})
        self.assertEqual(
            [(item["promotion_id"], item["status"]) for item in history],
            [("PROMO-002", "expired")],
        )
