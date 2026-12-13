import pickle
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch
from uuid import uuid4

from app.knowledge.bm25 import build_bm25, rank_bm25
from app.knowledge.ingestion import Chunk
from app.knowledge.storage import KnowledgeStorage


class BM25Tests(TestCase):
    def test_exact_identifier_matches(self):
        chunks = [Chunk("a", "DOC-001", "1", "Refund eligibility"), Chunk("b", "DOC-002", "1", "Payment")]
        self.assertEqual(rank_bm25(build_bm25(chunks), "refund", 10), ["a"])
        self.assertEqual(rank_bm25(build_bm25(chunks), "missing", 10), [])


@skipUnless(find_spec("chromadb"), "Install requirements-knowledge.txt")
class StorageTests(TestCase):
    def test_demo_publish_failure_leaves_both_active_generations_intact(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
            root = Path(temporary)
            clinic = uuid4()
            strict = KnowledgeStorage(root, clinic)
            demo = KnowledgeStorage(root, clinic, synthetic_demo=True)
            settings = {"model": "test-model", "dimensions": 2}
            strict_chunk = Chunk("a", "DOC-001", "1", "Payment methods")
            demo_chunk = Chunk(
                "b", "DOC-002", "1", "Consultation process",
                synthetic=True, requires_practitioner_review=True, approval_status="approved",
            )
            strict.publish([strict_chunk], [[1.0, 0.0]], **settings)
            demo.publish([demo_chunk], [[0.0, 1.0]], **settings)
            previous = demo.status()["generation"]
            with patch("app.knowledge.storage.pickle.load", return_value={"lengths": {}}):
                with self.assertRaisesRegex(ValueError, "identities do not match"):
                    demo.publish([demo_chunk], [[0.0, 1.0]], **settings)
            self.assertEqual(demo.status()["generation"], previous)
            fingerprint = demo.fingerprint([demo_chunk], **settings)
            self.assertFalse(strict.matches(fingerprint))
            self.assertFalse(KnowledgeStorage(root, uuid4(), synthetic_demo=True).matches(fingerprint))

    def test_publish_reopen_failure_and_removal(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
            root = Path(temporary)
            clinic = uuid4()
            storage = KnowledgeStorage(root, clinic)
            first = Chunk("a", "DOC-001", "1", "Refund eligibility")
            second = Chunk("b", "DOC-002", "1", "Payment methods")
            settings = {"model": "test-model", "dimensions": 2}
            storage.publish([first, second], [[1.0, 0.0], [0.0, 1.0]], **settings)
            reopened = KnowledgeStorage(root, clinic)
            counts = reopened.status()
            self.assertEqual(counts["chunks"], 2)
            self.assertEqual(counts["chroma_vectors"], 2)
            with Path(counts["bm25_pickle"]).open("rb") as file:
                self.assertEqual(len(pickle.load(file)["lengths"]), counts["bm25_chunks"])
            old = storage.fingerprint([first, second], **settings)
            new = storage.fingerprint([second], **settings)
            self.assertEqual(reopened.search("refund", [1.0, 0.0], fingerprint=old)[0]["id"], "a")
            with self.assertRaisesRegex(ValueError, "sources changed"):
                reopened.search("refund", [1.0, 0.0], fingerprint=new)
            with patch("app.knowledge.storage._write", side_effect=OSError("interrupted")):
                with self.assertRaises(OSError):
                    storage.publish([second], [[0.0, 1.0]], **settings)
            self.assertTrue(reopened.matches(old))
            storage.publish([second], [[0.0, 1.0]], **settings)
            self.assertEqual(
                [result["id"] for result in reopened.search("refund", [1.0, 0.0], fingerprint=new)],
                ["b"],
            )
            self.assertFalse(KnowledgeStorage(root, uuid4()).matches(new))
