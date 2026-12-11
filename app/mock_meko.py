"""In-process mock of the Meko MCP tools used by RecallDesk.

Stage 2. This is NOT Meko Cloud and NOT the real MCP server: it is a
deterministic local stand-in that proves the call flow with the same
tool names and the same request/response shapes the agent code uses,
so swapping in the live transport does not change agent code.

Alignment with the real Meko MCP server (docs checked 2026-12-11,
see MEKO_LIVE.md):
- `context_search` returns buckets named `memory`,
  `knowledge_base` and `conversation` (the real names — Stage 1
  used `knowledgebase` for the middle bucket, which was wrong).
- `conversation_create` takes `title` / `session_id` / `agent_id`
  (the real tool has no `text` argument); turns are saved with
  `conversation_add_message` (input/output), which is also how Meko
  extracts durable facts server-side.
- `memory_add` takes `text` (+ `agent_id`, `datapack_id`,
  `metadata`); there is no `source` argument on the real tool, so
  the client's `source` is carried in `metadata` for live and kept
  as a plain field here for the trace view.
- `memory_search` results carry a `score` and are ordered by it,
  like the real tool.
- Ranking here is simple keyword overlap — it deliberately does
  NOT pretend to be Meko's real hybrid (semantic + keyword +
  entity) retrieval. Retrieval quality can only be judged live.

Storage is in-memory only.
"""

from __future__ import annotations

import re
import uuid


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


class MockMeko:
    """A minimal, in-memory Meko datapack."""

    def __init__(self, datapack: str = "recalldesk-support"):
        self.datapack = datapack
        self.memories: list[dict] = []  # {id, text, source, agent_id, score}
        self.conversations: list[dict] = []  # {id, session_id, title, agent_id, messages}

    # -- MCP tools (same names as the live Meko MCP server) -------

    def datapack_list(self, query: str = "") -> list[dict]:
        if query and query.lower() not in self.datapack.lower():
            return []
        return [{"id": self.datapack, "name": self.datapack,
                 "status": "mock"}]

    def memory_add(self, text: str, source: str = "",
                   agent_id: str = "") -> dict:
        item = {"id": f"mem-{uuid.uuid4().hex[:8]}",
                "text": text, "source": source, "agent_id": agent_id}
        self.memories.append(item)
        return {"ok": True, "memory": item}

    def memory_search(self, query: str, limit: int = 10) -> list[dict]:
        return self._search(query, self.memories)[:limit]

    def context_search(self, query: str, limit: int = 10) -> dict:
        """One call across memory + knowledge base + conversations.

        Mock: memory hits (scored) plus conversation turns quoted as
        history; the knowledge base is empty in the mock (no KB
        documents are uploaded in this demo).
        """
        hits = self._search(query, self.memories)[:limit]
        conv_hits = []
        for conv in self.conversations:
            for msg in conv["messages"]:
                text = f"{msg.get('input', '')} {msg.get('output', '')}"
                if _tokens(query) & _tokens(text):
                    conv_hits.append({
                        "id": conv["id"], "text": text,
                        "source": conv.get("title", ""),
                        "agent_id": conv.get("agent_id", ""),
                        "score": len(_tokens(query) & _tokens(text)),
                    })
        return {
            "memory": hits,
            "knowledge_base": [],
            "conversation": conv_hits,
        }

    def conversation_create(self, title: str = "", session_id: str = "",
                            agent_id: str = "") -> dict:
        item = {
            "id": f"conv-{uuid.uuid4().hex[:8]}",
            "session_id": session_id or f"recalldesk-{uuid.uuid4().hex[:8]}",
            "title": title, "agent_id": agent_id, "messages": [],
        }
        self.conversations.append(item)
        return {"ok": True, "conversation": item}

    def conversation_add_message(self, conversation_id: str,
                                 input_text: str, output_text: str,
                                 agent_id: str = "") -> dict:
        for conv in self.conversations:
            if conv["id"] == conversation_id:
                conv["messages"].append({
                    "input": input_text, "output": output_text,
                    "agent_id": agent_id,
                })
                return {"ok": True, "conversation": conv}
        return {"ok": False, "error": "conversation not found"}

    # -- helpers ---------------------------------------------------

    def _search(self, query: str, items: list[dict]) -> list[dict]:
        q = _tokens(query)
        scored = []
        for item in items:
            overlap = len(q & _tokens(item["text"]))
            if overlap:
                hit = dict(item)
                hit["score"] = overlap
                scored.append((overlap, hit))
        scored.sort(key=lambda pair: -pair[0])
        return [item for _, item in scored]
