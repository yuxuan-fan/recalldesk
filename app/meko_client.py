"""Meko MCP client — transport abstraction for RecallDesk.

Transports:
- "mock" (default): in-process MockMeko, no network, no account,
  no key. This is what the demo, the web UI and the tests run.
- "live": the real Meko Cloud MCP endpoint over Streamable HTTP
  (JSON-RPC 2.0). Verified live against the current Meko server
  on 2026-12-11 — see MEKO_LIVE.md and LIVE_VERIFICATION.md.
  The live server lists 63 tools (not the 32 in the older docs)
  and requires a `conversation_id` from `conversation_create` on
  every tools/call. Auth comes from the registered `custom.meko`
  connector: the key lives in the Secure Vault and reaches each
  request as a surrogate via `dynamic_credentials` — no key is
  ever read, printed or stored here, and MEKO_API_KEY is not
  used. A live call with no reachable endpoint fails loudly
  instead of pretending to succeed.

The agent code only ever calls this client's methods, so swapping
transports does not change agent code. The client normalises live
responses into the same shapes the mock returns:
  memory item: {"id", "text", "source", "agent_id", "score"?}
  context_search: {"memory": [...], "knowledge_base": [...],
                   "conversation": [...]}
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
import uuid

from .mock_meko import MockMeko

DEFAULT_DATAPACK = "recalldesk-support"
DEFAULT_MCP_URL = "https://mcp.mekodata.ai/mcp"
DEFAULT_AGENT_ID = "recalldesk"

# Meko rejects requests without both of these headers (per docs).
USER_AGENT = "recalldesk/0.2 (ContextCon)"


class MekoConfigError(RuntimeError):
    """Raised when the live transport cannot be configured."""


def _live_config() -> tuple[str, str, str]:
    """Read live-transport settings from the environment.

    Returns (mcp_url, datapack_id, datapack_name). No API key is
    read here: auth comes from the registered `custom.meko`
    connector (see `_apply_surrogate`), so the live client never
    needs MEKO_API_KEY in the environment. MEKO_MCP_URL defaults
    to https://mcp.mekodata.ai/mcp ; set MEKO_DATAPACK_ID if the
    datapack already exists, or create a datapack named
    'recalldesk-support' in the portal.
    """
    url = os.environ.get("MEKO_MCP_URL", DEFAULT_MCP_URL).strip()
    url = url or DEFAULT_MCP_URL
    datapack_id = os.environ.get("MEKO_DATAPACK_ID", "").strip()
    datapack_name = os.environ.get(
        "MEKO_DATAPACK_NAME", DEFAULT_DATAPACK).strip() or DEFAULT_DATAPACK
    return url, datapack_id, datapack_name


# -- credential surrogate (registered custom.meko connector) ------

_DYNAMIC_CREDENTIALS_PATH = (
    "/opt/muse/skills/custom-connector-setup/bin")
_MEKO_PROVIDER = "custom.meko"
_MEKO_HOST = "mcp.mekodata.ai"


def _apply_surrogate(request: urllib.request.Request) -> None:
    """Attach the Meko credential surrogate to a request.

    The real key lives in the Secure Vault under `custom.meko`
    and is swapped in by authd only on an approved request to
    the registered host. This function never sees the key value
    — only the `hsurr:` surrogate — so there is nothing here to
    print, log or leak. Raises MekoConfigError if the helper
    cannot be imported, and a RuntimeError (via
    DynamicCredentialError) if no surrogate can be obtained.
    """
    try:
        if _DYNAMIC_CREDENTIALS_PATH not in sys.path:
            sys.path.insert(0, _DYNAMIC_CREDENTIALS_PATH)
        from dynamic_credentials import add_surrogate_to_request
    except ImportError as exc:
        raise MekoConfigError(
            "live transport needs the registered custom.meko "
            "connector (dynamic_credentials helper not found). "
            "Connect Meko first; no key is read from the "
            "environment."
        ) from exc
    add_surrogate_to_request(request, _MEKO_PROVIDER,
                             allowed_hosts=[_MEKO_HOST])


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Refuse redirects on authenticated requests."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise RuntimeError(
            "Meko MCP endpoint redirected; verify the endpoint "
            "before continuing")


class _LiveMeko:
    """Minimal Streamable-HTTP MCP client for Meko Cloud.

    Speaks JSON-RPC 2.0: `initialize`, `notifications/initialized`,
    then `tools/call`. Standard library only (urllib). Auth is the
    `custom.meko` credential surrogate (see `_apply_surrogate`);
    no API key is stored on this object. The current Meko server
    (63 tools, verified 2026-12-11) requires a `conversation_id`
    from `conversation_create` on every tools/call, so this client
    creates one stable conversation (session `recalldesk-live-demo`)
    on first use and passes its id on every call.
    """

    # Stable dedup key for the demo's trace conversation: re-running
    # the demo reconnects the same conversation instead of creating
    # a new one on every run.
    DEMO_SESSION_ID = "recalldesk-live-demo"

    def __init__(self, url: str, datapack_id: str,
                 datapack_name: str, agent_id: str):
        self._url = url
        self._datapack_id = datapack_id
        self._datapack_name = datapack_name
        self.agent_id = agent_id
        self._session_id: str | None = None
        self._conversation_id: str | None = None
        self._next_id = 1
        self._initialised = False
        self._opener = urllib.request.build_opener(_NoRedirect())

    # -- low-level JSON-RPC ----------------------------------------

    def _post(self, payload: dict) -> dict:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(self._url, data=data, method="POST")
        req.add_header("Content-Type", "application/json")
        req.add_header("Accept", "application/json, text/event-stream")
        req.add_header("User-Agent", USER_AGENT)
        _apply_surrogate(req)
        if self._session_id:
            req.add_header("Mcp-Session-Id", self._session_id)
        try:
            with self._opener.open(req, timeout=30) as resp:
                session = resp.headers.get("Mcp-Session-Id")
                if session:
                    self._session_id = session
                body = resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:300]
            raise RuntimeError(
                f"Meko MCP request failed: HTTP {exc.code} "
                f"(no key material in this message). Detail: {detail}"
            ) from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(
                f"Meko MCP request failed: could not reach {self._url} "
                f"({exc.reason}). Check the URL and your network."
            ) from exc
        return self._parse_response(body)

    @staticmethod
    def _parse_response(body: str) -> dict:
        body = body.strip()
        if not body:
            return {}
        # Streamable HTTP may return Server-Sent Events: one JSON-RPC
        # message per `data:` line. Take the last complete message.
        if body.startswith("event:") or "\ndata:" in body or body.startswith("data:"):
            last: dict = {}
            for line in body.splitlines():
                line = line.strip()
                if line.startswith("data:"):
                    try:
                        last = json.loads(line[len("data:"):].strip())
                    except json.JSONDecodeError:
                        pass
            return last
        return json.loads(body)

    def _rpc(self, method: str, params: dict) -> dict:
        if not self._initialised:
            init = {
                "jsonrpc": "2.0",
                "id": self._next_id,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "recalldesk",
                                   "version": "0.2.0"},
                },
            }
            self._next_id += 1
            self._post(init)  # result ignored; failure raises
            note = {"jsonrpc": "2.0",
                    "method": "notifications/initialized"}
            self._post(note)
            self._initialised = True
        self._next_id += 1
        resp = self._post({
            "jsonrpc": "2.0", "id": self._next_id - 1,
            "method": method, "params": params,
        })
        if "error" in resp:
            raise RuntimeError(
                f"Meko MCP error calling {method}: {resp['error']}")
        return resp.get("result", {})

    def _ensure_conversation(self) -> str:
        """Create (or reconnect) the demo's trace conversation.

        Returns its id. The server requires a `conversation_id`
        on every tools/call, and `conversation_create` itself is
        the one call that does not take one — so this method calls
        the raw `tools/call` for `conversation_create` directly.
        The stable session id means re-running the demo reuses
        the same conversation instead of creating a new one.
        """
        if self._conversation_id:
            return self._conversation_id
        result = self._rpc("tools/call", {
            "name": "conversation_create",
            "arguments": {
                "agent_id": self.agent_id,
                "session_id": self.DEMO_SESSION_ID,
                "title": "RecallDesk live demo",
            },
        })
        if result.get("isError"):
            raise RuntimeError(
                f"Meko tool conversation_create returned an error: "
                f"{result}")
        content = result.get("content", [])
        texts = [c.get("text", "") for c in content
                 if isinstance(c, dict) and c.get("type") == "text"]
        if not texts:
            raise RuntimeError(
                "conversation_create returned no content; cannot "
                "obtain a conversation_id for live calls")
        try:
            parsed = json.loads("\n".join(texts))
        except json.JSONDecodeError as exc:
            raise RuntimeError(
                "conversation_create returned unparsable content"
            ) from exc
        conv = parsed.get("conversation", parsed) \
            if isinstance(parsed, dict) else {}
        conv_id = conv.get("id", "") if isinstance(conv, dict) else ""
        if not conv_id:
            raise RuntimeError(
                "conversation_create returned no conversation id")
        self._conversation_id = str(conv_id)
        return self._conversation_id

    def call_tool(self, name: str, arguments: dict) -> dict:
        """Call one Meko MCP tool; returns the parsed tool result.

        Every call except `conversation_create` carries the demo
        conversation's id (`conversation_id`), which the current
        server requires — without it the server answers
        `{"error": "conversation_id_required"}`. An explicitly
        passed `conversation_id` (for example a ticket
        conversation) is never overwritten. A tool result that
        carries an `error` field raises instead of silently
        returning an empty result.
        """
        args = dict(arguments)
        if name != "conversation_create":
            args.setdefault("conversation_id",
                            self._ensure_conversation())
        result = self._rpc("tools/call",
                           {"name": name, "arguments": args})
        if result.get("isError"):
            raise RuntimeError(
                f"Meko tool {name} returned an error: {result}")
        content = result.get("content", [])
        texts = [c.get("text", "") for c in content
                 if isinstance(c, dict) and c.get("type") == "text"]
        if not texts:
            return {}
        joined = "\n".join(texts)
        try:
            parsed = json.loads(joined)
        except json.JSONDecodeError:
            return {"text": joined}
        if isinstance(parsed, dict) and "error" in parsed:
            raise RuntimeError(
                f"Meko tool {name} returned an error: "
                f"{parsed.get('error')} "
                f"({parsed.get('detail', '')})")
        return parsed if isinstance(parsed, dict) else {"value": parsed}

    # -- datapack resolution ---------------------------------------

    def _ensure_datapack_id(self) -> str:
        if self._datapack_id:
            return self._datapack_id
        found = self.datapack_list(query=self._datapack_name)
        for pack in found:
            if pack.get("name") == self._datapack_name:
                self._datapack_id = str(pack.get("id", ""))
                return self._datapack_id
        raise RuntimeError(
            f"No datapack named {self._datapack_name!r} found on this "
            "Meko account. Create it in the Meko portal "
            "(Datapacks > Create), or set MEKO_DATAPACK_ID to an "
            "existing datapack's ID."
        )

    # -- tools (same names/shapes as the mock) ---------------------

    def datapack_list(self, query: str = "") -> list[dict]:
        args: dict = {}
        if query:
            args["query"] = query
        result = self.call_tool("datapack_list", args)
        if isinstance(result, dict):
            # The tool result may be a bare list (returned as
            # {"value": [...]}) or an object with a datapacks /
            # results array. Live rows use datapack_id /
            # datapack_name keys.
            packs = result.get("value", result.get(
                "datapacks", result.get("results", [])))
        elif isinstance(result, list):
            packs = result
        else:
            packs = []
        return [{"id": p.get("id", p.get("datapack_id", "")),
                 "name": p.get("name", p.get("datapack_name", "")),
                 "status": p.get("status", "live")}
                for p in packs if isinstance(p, dict)]

    def memory_add(self, text: str, source: str = "",
                   agent_id: str = "") -> dict:
        args: dict = {
            "text": text,
            "agent_id": agent_id or self.agent_id,
            "datapack_id": self._ensure_datapack_id(),
        }
        if source:
            # The current server takes metadata as a JSON string,
            # not an object — an object is rejected.
            args["metadata"] = json.dumps({"source": source})
        result = self.call_tool("memory_add", args)
        memory: dict = {}
        if isinstance(result, dict):
            if isinstance(result.get("results"), list) \
                    and result["results"]:
                # Current server shape: {"results": [{id, memory,
                # event, ...}]} — one row per stored fact.
                item = result["results"][0]
                if isinstance(item, dict):
                    memory = {
                        "id": str(item.get("id", "")),
                        "text": item.get("memory", text),
                        "source": source,
                        "agent_id": item.get("agent_id", ""),
                    }
            elif isinstance(result.get("memory"), dict):
                memory = dict(result["memory"])
                memory.setdefault("text", text)
                memory.setdefault("source", source)
            else:
                memory = {"text": text, "source": source}
        if not memory.get("id"):
            raise RuntimeError(
                "memory_add returned no memory id; the fact may "
                "not have been stored")
        return {"ok": True, "memory": memory}

    def memory_search(self, query: str, agent_id: str = "",
                      limit: int = 10) -> list[dict]:
        result = self.call_tool("memory_search", {
            "query": query,
            "agent_id": agent_id or self.agent_id,
            "limit": limit,
            "datapack_id": self._ensure_datapack_id(),
        })
        return self._normalise_memories(result)

    def context_search(self, query: str, agent_id: str = "",
                       limit: int = 10) -> dict:
        result = self.call_tool("context_search", {
            "query": query,
            "agent_id": agent_id or self.agent_id,
            "limit": limit,
            "datapack_id": self._ensure_datapack_id(),
        })
        if not isinstance(result, dict):
            return {"memory": [], "knowledge_base": [], "conversation": []}
        # Current server shape: {"results": {"memory": [...],
        # "knowledge_base": [...], "conversation": {"hits": [...],
        # "thread": [...]}}, "match_quality": "...",
        # "agent_hint": "..."}.
        buckets = result.get("results", result) \
            if isinstance(result.get("results", result), dict) else {}
        return {
            "memory": self._normalise_memories(buckets.get("memory", [])),
            "knowledge_base": self._normalise_memories(
                buckets.get("knowledge_base",
                            buckets.get("knowledgebase", []))),
            "conversation": self._normalise_memories(
                buckets.get("conversation", [])),
            "match_quality": result.get("match_quality"),
            "agent_hint": result.get("agent_hint"),
        }

    def conversation_create(self, title: str = "", session_id: str = "",
                            agent_id: str = "") -> dict:
        result = self.call_tool("conversation_create", {
            "agent_id": agent_id or self.agent_id,
            "session_id": session_id or f"recalldesk-{uuid.uuid4().hex[:8]}",
            "title": title,
            "datapack_id": self._ensure_datapack_id(),
        })
        conv = result.get("conversation", result) if isinstance(result, dict) else {}
        return {"ok": True, "conversation": conv}

    def conversation_add_message(self, conversation_id: str,
                                 input_text: str, output_text: str,
                                 agent_id: str = "") -> dict:
        result = self.call_tool("conversation_add_message", {
            "conversation_id": conversation_id,
            "input": input_text,
            "output": output_text,
            "agent_id": agent_id or self.agent_id,
            "datapack_id": self._ensure_datapack_id(),
        })
        return {"ok": True, "result": result}

    # -- helpers ---------------------------------------------------

    @staticmethod
    def _normalise_memories(raw) -> list[dict]:
        if isinstance(raw, dict):
            # Buckets arrive as {"results": [...]}, {"memories":
            # [...]}, or — for the conversation bucket — {"hits":
            # [...], "thread": [...]}.
            raw = raw.get("results", raw.get(
                "memories", raw.get("hits", [])))
        if not isinstance(raw, list):
            return []
        out = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            metadata = item.get("metadata")
            source = ""
            if isinstance(metadata, dict):
                source = str(metadata.get("source", ""))
            elif isinstance(metadata, str):
                try:
                    source = str(json.loads(metadata).get("source", ""))
                except (json.JSONDecodeError, AttributeError):
                    source = ""
            out.append({
                "id": str(item.get("memory_id", item.get("id", ""))),
                "text": item.get("text", item.get("memory", "")),
                "source": source,
                "agent_id": item.get("agent_id", ""),
                "score": item.get("score"),
            })
        return out


class MekoClient:
    """Transport abstraction: `mock` (default) or `live` (Meko Cloud)."""

    def __init__(self, transport: str = "mock",
                 datapack: str = DEFAULT_DATAPACK):
        self.transport = transport
        self.datapack = datapack
        self.agent_id = os.environ.get("MEKO_AGENT_ID", DEFAULT_AGENT_ID)
        if transport == "mock":
            self._mock = MockMeko(datapack)
            self._live: _LiveMeko | None = None
        elif transport == "live":
            url, datapack_id, datapack_name = _live_config()
            # No network traffic here: the endpoint is only contacted
            # on the first tool call, so constructing the client
            # never proves (or fakes) a live call. Auth is the
            # custom.meko credential surrogate, obtained per
            # request — no key is held by this object.
            self._live = _LiveMeko(url, datapack_id,
                                   datapack_name, self.agent_id)
            self._mock = None  # type: ignore[assignment]
            self.datapack = datapack_name
        else:
            raise ValueError(f"unknown transport: {transport!r}")

    # -- tools the agents use --------------------------------------

    def datapack_list(self, query: str = "") -> list[dict]:
        if self._live is not None:
            return self._live.datapack_list(query=query)
        return self._mock.datapack_list()

    def memory_add(self, text: str, source: str = "",
                   agent_id: str = "") -> dict:
        if self._live is not None:
            return self._live.memory_add(text, source=source,
                                         agent_id=agent_id or self.agent_id)
        return self._mock.memory_add(text, source=source,
                                     agent_id=agent_id or self.agent_id)

    def memory_search(self, query: str, agent_id: str = "",
                      limit: int = 10) -> list[dict]:
        if self._live is not None:
            return self._live.memory_search(query, agent_id=agent_id
                                            or self.agent_id, limit=limit)
        return self._mock.memory_search(query, limit=limit)

    def context_search(self, query: str, agent_id: str = "",
                       limit: int = 10) -> dict:
        if self._live is not None:
            return self._live.context_search(query, agent_id=agent_id
                                             or self.agent_id, limit=limit)
        return self._mock.context_search(query, limit=limit)

    def conversation_create(self, title: str = "", session_id: str = "",
                            agent_id: str = "") -> dict:
        if self._live is not None:
            return self._live.conversation_create(
                title=title, session_id=session_id,
                agent_id=agent_id or self.agent_id)
        return self._mock.conversation_create(
            title=title, session_id=session_id,
            agent_id=agent_id or self.agent_id)

    def conversation_add_message(self, conversation_id: str,
                                 input_text: str, output_text: str,
                                 agent_id: str = "") -> dict:
        if self._live is not None:
            return self._live.conversation_add_message(
                conversation_id, input_text, output_text,
                agent_id=agent_id or self.agent_id)
        return self._mock.conversation_add_message(
            conversation_id, input_text, output_text,
            agent_id=agent_id or self.agent_id)


def make_client() -> MekoClient:
    """Default client for demos/tests: mock unless MEKO_TRANSPORT=live."""
    transport = os.environ.get("MEKO_TRANSPORT", "mock")
    return MekoClient(transport=transport)
