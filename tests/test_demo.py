"""Stdlib unittest for the RecallDesk memory round-trips.

Covers: recall for every seed ticket, no false hits, trace
completeness and provenance on every answer, the cold-agent
comparison, mock bucket names matching the real Meko API, and
live-transport construction / failure behaviour (no key is ever
used, no live call is ever made successfully here — live auth
comes from the registered custom.meko connector surrogate, not
from an environment variable).
"""

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.meko_client import MekoClient
from app.support_agent import SupportAgent

ROOT = Path(__file__).resolve().parent.parent


def load_seed():
    return json.loads((ROOT / "app" / "seed_data.json").read_text())


class TestMemoryRoundTrip(unittest.TestCase):
    def setUp(self):
        self.client = MekoClient(transport="mock")
        self.seed = load_seed()

    def test_every_ticket_recalls_without_reasking(self):
        for ticket in self.seed["tickets"]:
            with self.subTest(ticket=ticket["id"]):
                client = MekoClient(transport="mock")
                agent_a = SupportAgent("agent-a", client)
                agent_a.resolve_ticket(ticket, ticket["resolution"])
                agent_b = SupportAgent("agent-b", client)
                result = agent_b.handle_followup(
                    ticket["customer_name"], ticket["followup"],
                    key_facts=ticket["key_facts"])
                self.assertIsNotNone(result["memory_used"],
                                     "Agent B should recall the fact")
                self.assertEqual(result["reasked"], [])
                self.assertIn(ticket["resolution"].split(" + ")[0]
                              .split(" and ")[0],
                              result["reply"])

    def test_memory_used_carries_provenance(self):
        ticket = self.seed["tickets"][0]
        agent_a = SupportAgent("agent-a", self.client)
        stored = agent_a.resolve_ticket(ticket, ticket["resolution"])
        self.assertIn("id", stored["memory"])
        self.assertIn("text", stored["memory"])
        self.assertEqual(stored["memory"]["source"], ticket["id"])
        agent_b = SupportAgent("agent-b", self.client)
        result = agent_b.handle_followup(
            ticket["customer_name"], ticket["followup"],
            key_facts=ticket["key_facts"])
        used = result["memory_used"]
        self.assertEqual(used["id"], stored["memory"]["id"])
        self.assertIn(ticket["id"], used["text"])
        self.assertIn(ticket["device"], used["text"])

    def test_trace_is_complete(self):
        ticket = self.seed["tickets"][1]
        agent_a = SupportAgent("agent-a", self.client)
        stored = agent_a.resolve_ticket(ticket, ticket["resolution"])
        tools = [s["tool"] for s in stored["trace"]]
        self.assertEqual(tools, ["memory_add", "conversation_create",
                                 "conversation_add_message"])
        agent_b = SupportAgent("agent-b", self.client)
        result = agent_b.handle_followup(
            ticket["customer_name"], ticket["followup"],
            key_facts=ticket["key_facts"])
        self.assertEqual(len(result["trace"]), 1)
        step = result["trace"][0]
        self.assertEqual(step["tool"], "context_search")
        self.assertIn(ticket["customer_name"], step["args"]["query"])
        self.assertIn("1 memory hit", step["result"])
        self.assertIn(result["memory_used"]["id"], step["result"])

    def test_unrelated_query_gets_no_false_hit(self):
        agent_a = SupportAgent("agent-a", self.client)
        agent_a.resolve_ticket(self.seed["tickets"][0],
                               self.seed["tickets"][0]["resolution"])
        hits = self.client.memory_search("quantum banana spaceship")
        self.assertEqual(hits, [])
        # …and an unrelated customer gets the ask-again fallback.
        agent_b = SupportAgent("agent-b", self.client)
        result = agent_b.handle_followup(
            "Nobody Known", "my toaster is on fire",
            key_facts=["device model", "firmware version", "fix"])
        self.assertIsNone(result["memory_used"])
        self.assertEqual(result["reasked"],
                         ["device model", "firmware version", "fix"])

    def test_no_cross_ticket_leak(self):
        # Recalling Maya's printer must not surface Sam's router fact.
        for ticket in self.seed["tickets"]:
            SupportAgent("agent-a", self.client).resolve_ticket(
                ticket, ticket["resolution"])
        agent_b = SupportAgent("agent-b", self.client)
        result = agent_b.handle_followup(
            "Maya Chen", "printer dropped off Wi-Fi again",
            key_facts=["printer model", "firmware version", "workaround"])
        self.assertIn("PX-420", result["memory_used"]["text"])
        self.assertNotIn("RT-300", result["memory_used"]["text"])

    def test_cold_agent_reasks_everything(self):
        ticket = self.seed["tickets"][2]
        agent = SupportAgent("agent-b", self.client)
        cold = agent.cold_followup(ticket["customer_name"],
                                   ticket["followup"],
                                   key_facts=ticket["key_facts"])
        self.assertIsNone(cold["memory_used"])
        self.assertEqual(cold["reasked"], ticket["key_facts"])
        self.assertEqual(cold["trace"][0]["tool"], "(no memory call)")

    def test_context_search_bucket_names_match_real_api(self):
        agent_a = SupportAgent("agent-a", self.client)
        agent_a.resolve_ticket(self.seed["tickets"][0],
                               self.seed["tickets"][0]["resolution"])
        buckets = self.client.context_search("Maya Chen printer Wi-Fi")
        self.assertEqual(set(buckets.keys()),
                         {"memory", "knowledge_base", "conversation"})
        self.assertEqual(len(buckets["memory"]), 1)

    def test_conversation_round_trip(self):
        created = self.client.conversation_create(
            title="Ticket T-1042: printer Wi-Fi",
            session_id="ticket-T-1042", agent_id="agent-a")
        conv_id = created["conversation"]["id"]
        added = self.client.conversation_add_message(
            conv_id, input_text="Printer dropped off Wi-Fi.",
            output_text="Resolved: USB cable + roll back to 2.3.0",
            agent_id="agent-a")
        self.assertTrue(added["ok"])
        buckets = self.client.context_search("printer Wi-Fi")
        self.assertTrue(any(c["id"] == conv_id
                            for c in buckets["conversation"]))


class TestLiveTransportGuards(unittest.TestCase):
    def test_live_transport_needs_no_env_key(self):
        # Auth now comes from the registered custom.meko connector
        # surrogate, not from MEKO_API_KEY: constructing a live
        # client with no key in the environment must succeed.
        # Construction makes no network call, so this never proves
        # (or fakes) a live call.
        os.environ.pop("MEKO_API_KEY", None)
        os.environ.pop("MEKO_MCP_URL", None)
        client = MekoClient(transport="live")
        self.assertEqual(client.transport, "live")

    def test_live_transport_fails_loudly_when_unreachable(self):
        # A dead local URL: the client must fail with a clear
        # error, never pretend the live call succeeded. The
        # surrogate step refuses any host other than the
        # registered mcp.mekodata.ai before any traffic leaves
        # the machine (DynamicCredentialError is a RuntimeError).
        os.environ["MEKO_MCP_URL"] = "http://127.0.0.1:1/mcp"
        try:
            client = MekoClient(transport="live")
            with self.assertRaises(RuntimeError):
                client.datapack_list()
        finally:
            os.environ.pop("MEKO_MCP_URL", None)

    def test_unknown_transport_rejected(self):
        with self.assertRaises(ValueError):
            MekoClient(transport="carrier-pigeon")


class TestWebUiLogic(unittest.TestCase):
    def test_ui_js_syntax_and_logic(self):
        node = subprocess.run(
            ["node", "tests/ui_smoke.js"],
            cwd=ROOT, capture_output=True, text=True, timeout=30)
        self.assertEqual(node.returncode, 0, node.stdout + node.stderr)
        self.assertIn("UI logic OK", node.stdout)


if __name__ == "__main__":
    unittest.main()
