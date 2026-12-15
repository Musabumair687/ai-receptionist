from concurrent.futures import ThreadPoolExecutor
from unittest import TestCase
from uuid import uuid4

import httpx

from app.core.config import Settings
from app.schemas.receptionist import ReceptionistIntent, ReceptionistRequest, TranscriptTurn
from app.services.receptionist_graph import ListedService, build_receptionist_graph
from app.services.receptionist_llm import ReceptionistModel
from phase4_test_support import Phase4DatabaseCase


class ReceptionistGraphTests(TestCase):
    def test_catalog_aliases_and_misspelled_service(self):
        graph = build_receptionist_graph(
            (
                ListedService("Skin Consultation", 2500),
                ListedService("Aurelia Renewal Facial", 7500),
                ListedService("Dermaplaning Facial", 5500),
                ListedService("LED Light Therapy", 4000),
                ListedService("LED Add-On", 2500),
                ListedService("Dermal Filler Treatment", 22000, starting_price=True),
            ), "GBP", lambda *_: {}, lambda _: [],
        )

        def answer(message, history=()):
            request = ReceptionistRequest(conversation_id=uuid4(), request_id=uuid4(), message=message)
            return graph.invoke({"clinic_id": uuid4(), "request": request, "history": history})["response"].message

        self.assertIn("Skin Consultation", answer("I'm intrested in skin consulatation"))
        facials = answer("Do you offer facials?")
        self.assertIn("Aurelia Renewal Facial", facials)
        self.assertNotIn("Dermal Filler", facials)
        led = answer("How much is the LED facial?")
        self.assertIn("GBP 40.00", led)
        self.assertIn("GBP 25.00", led)
        self.assertIn("starts at GBP 220.00", answer("How much do fillers start at"))
        self.assertIn("GBP 55.00", answer("Dermaplaning Facial prizing?"))
        offer = answer("Dermaplaning Facial")
        self.assertIn("GBP 55.00", answer("yeah", (TranscriptTurn("assistant", offer),)))
        self.assertNotIn("GBP", answer("yeah", (TranscriptTurn("assistant", "How can I help?"),)))
        self.assertNotEqual(answer("hi"), answer("how are you"))

    def test_routes_grounding_memory_and_safety(self):
        paragraph = ("Please give at least 48 hours’ notice to cancel your appointment. "
                     "The clinic does not guarantee exceptions.")
        hits = [
            {"id": "held", "source_id": "DOC-002", "text": "This paragraph is under practitioner review.",
             "approval_status": "approved", "requires_practitioner_review": True, "clinically_sensitive": False},
            {"id": "approved", "source_id": "DOC-011", "text": paragraph,
             "approval_status": "approved", "requires_practitioner_review": False, "clinically_sensitive": False},
        ]
        graph = build_receptionist_graph(
            (ListedService("Lip Filler", 17500),), "GBP",
            lambda instruction, data: {"index": 0} if "excerpts" in data else {},
            lambda query: hits,
            historical_promotions=("Autumn Peel Offer expired on 2026-10-31.",),
            active_promotions=("Winter Glow Offer runs through 2026-12-31.",),
        )

        def answer(message, history=()):
            request = ReceptionistRequest(conversation_id=uuid4(), request_id=uuid4(), message=message)
            return graph.invoke({"clinic_id": uuid4(), "request": request, "history": history})["response"]

        self.assertEqual(answer("Hi").intent, ReceptionistIntent.GREETING)
        self.assertEqual(answer("What services do you offer?").intent, ReceptionistIntent.SERVICE)
        self.assertIn("lists Lip Filler", answer("Could you offer lip filler?").message)
        self.assertIn("GBP 175.00", answer("What is the price of lip filler?").message)
        self.assertIn("GBP 175.00", answer("Pricing", (TranscriptTurn("contact", "Lip Filler"),)).message)
        different = answer("How much is an unknown treatment?", (TranscriptTurn("contact", "Lip Filler"),))
        self.assertNotIn("175.00", different.message)
        policy = answer("How much notice do I need to cancel?")
        self.assertEqual(policy.message, paragraph)
        self.assertEqual(policy.sources[0].chunk_id, "approved")
        self.assertIn("expired", answer("What expired offers did you have?").message)
        active = answer("Do you have any offers?")
        self.assertIn("Winter Glow", active.message)
        self.assertNotIn("Autumn", active.message)
        for query in ("Diagnose my rash", "I need a human", "Do you have an offer on fillers?", "Unknown", "I'm unhappy"):
            with self.subTest(query=query):
                self.assertTrue(answer(query).requires_human)
        for query in ("I can't breathe", "I cant breathe", "I cannot breathe", "I can’t breathe"):
            with self.subTest(query=query):
                self.assertIn("emergency", answer(query).message)

    def test_provider_retry_budget_and_json(self):
        for provider in ("gemini", "groq"):
            with self.subTest(provider=provider):
                calls = []

                def handler(request):
                    calls.append(request)
                    if len(calls) == 1:
                        return httpx.Response(503)
                    if provider == "gemini":
                        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": '{"index":0}'}]}}]})
                    return httpx.Response(200, json={"choices": [{"message": {"content": '{"index":0}'}}]})

                config = Settings(receptionist_provider=provider, receptionist_model="test-model",
                                  gemini_api_key="test-key", groq_api_key="test-key")
                with httpx.Client(transport=httpx.MockTransport(handler)) as client:
                    self.assertEqual(ReceptionistModel(client, config).choose("Select", {}), {"index": 0})
                self.assertEqual(len(calls), 2)
        with httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(503))) as client:
            config = Settings(receptionist_model="test-model", gemini_api_key="test-key")
            self.assertEqual(ReceptionistModel(client, config).choose("Select", {}), {})


class ReceptionistDatabaseTests(Phase4DatabaseCase):
    def test_concurrent_replays_write_one_turn(self):
        conversation = self.conversation(self.contact())
        path = f"/conversations/{conversation}/messages"
        payload = {"conversation_id": conversation, "request_id": str(uuid4()), "message": "Hi"}
        with ThreadPoolExecutor(max_workers=2) as pool:
            first, second = list(pool.map(lambda _: self.call("POST", path + "/receptionist", payload), range(2)))
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(second.status_code, 200, second.text)
        self.assertEqual(first.json(), second.json())
        history = self.call("GET", path).json()["items"]
        self.assertEqual([item["author_kind"] for item in history], ["contact", "assistant", "system"])
        changed = self.call("POST", path + "/receptionist", {**payload, "message": "Hello"})
        self.assertEqual(changed.status_code, 409)
        other = str(uuid4())
        missing = self.call("POST", f"/conversations/{other}/messages/receptionist",
                            {**payload, "conversation_id": other})
        self.assertEqual(missing.status_code, 404)
