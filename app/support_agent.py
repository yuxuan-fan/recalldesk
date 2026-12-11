"""RecallDesk support agents (Agent A resolves, Agent B recalls).

Both agents share one Meko datapack through MekoClient. Agent A
stores what it learns; Agent B recalls it with a single
context_search and answers without re-asking.

Generic across tickets: a ticket carries `issue`, `resolution` and
`key_facts` (the questions a cold agent with no memory would have
to ask). Nothing here is specific to printers — the same code runs
the router, headset and scanner cases in the seed data.

Every public method returns a `trace`: the ordered MCP calls it
made (tool name, arguments summary, result summary), so the web UI
and the demo can show provenance for every answer.
"""

from __future__ import annotations

from .meko_client import MekoClient


class SupportAgent:
    def __init__(self, agent_id: str, client: MekoClient):
        self.agent_id = agent_id
        self.client = client
        self.trace: list[dict] = []

    # -- helpers ---------------------------------------------------

    def _record(self, tool: str, args: dict, result: str) -> None:
        self.trace.append({"tool": tool, "args": args, "result": result})

    @staticmethod
    def build_fact(ticket: dict, resolution: str, agent_id: str) -> str:
        """The durable fact stored in Meko for a resolved ticket."""
        return (
            f"{ticket['customer_name']} — {ticket['device']} — "
            f"{ticket['issue']}; fix: {resolution}. "
            f"Source: {ticket['id']}, {agent_id}."
        )

    # -- Agent A: resolve and store --------------------------------

    def resolve_ticket(self, ticket: dict, resolution: str) -> dict:
        """Resolve a ticket and store the durable fact in Meko.

        Returns {"memory", "conversation_id", "trace"}.
        """
        self.trace = []
        fact = self.build_fact(ticket, resolution, self.agent_id)
        stored = self.client.memory_add(
            fact, source=ticket["id"], agent_id=self.agent_id)
        self._record("memory_add",
                     {"text": fact[:80] + "…", "source": ticket["id"]},
                     f"stored {stored['memory']['id']}")
        created = self.client.conversation_create(
            title=f"Ticket {ticket['id']}: {ticket['summary']}",
            session_id=f"ticket-{ticket['id']}",
            agent_id=self.agent_id)
        conv_id = created["conversation"]["id"]
        self._record("conversation_create",
                     {"session_id": f"ticket-{ticket['id']}",
                      "title": ticket["summary"]},
                     f"created {conv_id}")
        self.client.conversation_add_message(
            conv_id, input_text=ticket["summary"],
            output_text=f"Resolved: {resolution}",
            agent_id=self.agent_id)
        self._record("conversation_add_message",
                     {"conversation_id": conv_id},
                     "saved 1 turn (user issue + resolution)")
        return {"memory": stored["memory"],
                "conversation_id": conv_id,
                "trace": list(self.trace)}

    # -- Agent B: recall and answer --------------------------------

    def handle_followup(self, customer_name: str, message: str,
                        key_facts: list[str] | None = None) -> dict:
        """Answer a follow-up using shared memory only.

        Returns {"reply", "memory_used", "reasked", "trace"}.
        `reasked` must be empty when recall succeeds: a good recall
        means no repeated questions. When nothing is recalled, the
        agent falls back to asking the ticket's key facts.
        """
        self.trace = []
        query = f"{customer_name} {message}"
        result = self.client.context_search(query, agent_id=self.agent_id)
        hits = result.get("memory", [])
        match_quality = result.get("match_quality")
        self._record("context_search", {"query": query},
                     f"{len(hits)} memory hit(s)"
                     + (f", top {hits[0]['id']} "
                        f"(score {hits[0].get('score')})" if hits else "")
                     + (f", match_quality {match_quality}"
                        if match_quality else "")
                     + f"; knowledge_base 0, conversation "
                       f"{len(result.get('conversation', []))}")
        if not hits:
            facts = list(key_facts or ["device model", "firmware version",
                                       "fix"])
            return {
                "reply": (
                    f"Thanks {customer_name} — could you tell me your "
                    f"{' and '.join(facts)} so I can help?"
                ),
                "memory_used": None,
                "reasked": facts,
                "match_quality": match_quality,
                "trace": list(self.trace),
            }
        fact = hits[0]["text"]
        reply = (
            f"Hi {customer_name} — I can see from your earlier ticket "
            f"that this is the known issue with your {self._device_word(fact)}. "
            f"From what we learned: {fact} "
            f"Please try that again and let me know if it holds."
        )
        return {"reply": reply, "memory_used": hits[0], "reasked": [],
                "match_quality": match_quality,
                "trace": list(self.trace)}

    @staticmethod
    def _device_word(fact: str) -> str:
        """Best-effort device word for the reply ('printer', 'router'…).

        The fact text is `Name — device — issue; fix: …`, so the
        device is the token after the first ' — '. Falls back to
        'device' if the shape is unexpected.
        """
        parts = fact.split(" — ")
        if len(parts) >= 2:
            return parts[1].split(" ")[0]
        return "device"

    # -- Cold agent (no memory) for the before/after comparison ----

    def cold_followup(self, customer_name: str, message: str,
                      key_facts: list[str] | None = None) -> dict:
        """What an agent with no shared memory has to do: ask.

        Returns {"reply", "memory_used": None, "reasked", "trace"}.
        The trace shows the agent had no memory call that could help.
        """
        facts = list(key_facts or ["device model", "firmware version",
                                   "fix"])
        self.trace = [{"tool": "(no memory call)",
                       "args": {"reason": "cold agent has no datapack"},
                       "result": "must ask the customer"}]
        questions = "; ".join(
            f"what is the {fact}?" for fact in facts)
        return {
            "reply": (
                f"Hi {customer_name} — I don't have any record of a "
                f"previous ticket. Could you tell me {questions}"
            ),
            "memory_used": None,
            "reasked": facts,
            "trace": list(self.trace),
        }
