# Meko live wiring — verified docs + honest status (Stage 2)

Date checked: **2026-12-11**. All facts below come from the official
Meko docs read that day. Nothing in this file is a live call result:
**no Meko account was created, no API key exists in this repo, and no
live Meko call has been made.** The live transport in
`app/meko_client.py` is implemented but unverified until fan supplies
a key via environment variables.

## Sources (official docs, read 2026-12-11)

- MCP server + tools reference:
  https://docs.mekodata.ai/reference/mcp-server/
- Memory concepts: https://docs.mekodata.ai/concepts/memory/
- Connect your agents: https://docs.mekodata.ai/use-meko/connect/
- Connect to an AI agent:
  https://docs.mekodata.ai/use-meko/connect/connect-to-ai-agent/
- Agent tool guide (yugabyte/meko-skills):
  https://github.com/yugabyte/meko-skills/blob/HEAD/skills/meko-mcp-tools/SKILL.md

## Endpoint and auth (confirmed)

- **Single MCP endpoint for every account and datapack:**
  `https://mcp.mekodata.ai/mcp` (Streamable HTTP, JSON-RPC 2.0).
- **Auth:** `Authorization: Bearer <api-key>` **plus** a `User-Agent`
  header. Meko rejects requests without either. The key is created in
  the Meko portal at **Settings > API Keys**; keys start with
  `mko_tkn_`, are shown once, expire after 365 days, and at most 10
  active keys are allowed per account.
- **Recommended setup (fan's step, browser sign-in):** in a terminal,
  `npx @yugabytedb/meko-mcp@latest --client <client> --url
  "https://mcp.mekodata.ai/mcp"` (Node.js 20.18.1+). It opens the
  browser, signs in, and creates a key. Manual setup pastes the key
  into the client's MCP config instead. OAuth is an alternative for
  some clients, but not for command-line clients (local callback
  gets HTTP 403) — use the installer or an API key there.
- **Datapacks:** create one in the portal first
  (name used here: `recalldesk-support`). Tools take a `datapack_id`,
  not a name — `app/meko_client.py` resolves the name to an ID with
  `datapack_list` (or takes `MEKO_DATAPACK_ID` directly).

## Environment variables (live transport)

| Variable | Meaning |
|---|---|
| `MEKO_TRANSPORT=live` | Switches the client from mock to live (default `mock`). |
| `MEKO_MCP_URL` | Optional. Defaults to `https://mcp.mekodata.ai/mcp`. |
| `MEKO_DATAPACK_ID` | Optional. Skips the name→ID lookup. |
| `MEKO_DATAPACK_NAME` | Optional. Defaults to `recalldesk-support`. |
| `MEKO_AGENT_ID` | Optional. Defaults to `recalldesk`. |

No API key is read from the environment. Live auth comes
from the registered `custom.meko` connector: the key lives in
the Secure Vault and reaches each request as a surrogate via
`dynamic_credentials` (provider `custom.meko`, host
`mcp.mekodata.ai`). Never commit a key, never paste it in
chat, and do not put one in `.env`. Constructing a live
client makes no network call. With an unreachable endpoint,
the first tool call raises a clear `RuntimeError` — it never
pretends the call succeeded (covered by `tests/test_demo.py`).

Current server facts (verified live 2026-12-11, not just
from docs): the server lists **63 tools**; **every
tools/call needs a `conversation_id`** from
`conversation_create` (otherwise
`{"error": "conversation_id_required"}`); `memory_add`
takes `metadata` as a **JSON string**, not an object;
`context_search` returns `{"results": {...},
"match_quality", "agent_hint"}`; `memory_add` returns
`{"results": [{id, memory, ...}]}`; `memory_get_all` rows
carry their text in a `data` field. `conversation_create`
works without a datapack id when the server resolves a
default datapack for the caller.

## Tool surface used by RecallDesk (real names and parameters)

From the official MCP server reference (32 tools documented). Only
these are used here; the mapping from RecallDesk's calls to the real
tools is exact, not invented.

| RecallDesk call | Real MCP tool | Real parameters used |
|---|---|---|
| `datapack_list()` | `datapack_list` | `query`, `limit` (returns the array; use `datapack_search` for large accounts) |
| `memory_add(text, source)` | `memory_add` | `text`, `agent_id`, `datapack_id`, `conversation_id` (required), `metadata` as a **JSON string** — there is **no** `source` argument on the real tool |
| `memory_search(query)` | `memory_search` | `query`, `agent_id`, `limit` (default 10), `datapack_id` — results ordered by `score`; an `error`/`detail` in the response means the search **failed**, only an empty `results` array means no match |
| `context_search(query)` | `context_search` | `query`, `agent_id`, `datapack_id`, `limit`, `force_source` (`auto` default), `conversation_id` (required) — returns separate buckets `memory`, `knowledge_base`, `conversation`; also carries a `match_quality` band and an `agent_hint` |
| `conversation_create(title, session_id)` | `conversation_create` | `agent_id`, `session_id` (dedup key — same ID reconnects the same conversation), `title`, `datapack_id` — **no `text` argument**, and no `conversation_id` (its schema forbids extra properties) |
| `conversation_add_message(conv, input, output)` | `conversation_add_message` | `conversation_id`, `input`, `output`, `agent_id`, `datapack_id` — Meko extracts durable facts from saved turns server-side, asynchronously (verified: it created 4 paraphrased duplicate memories from the demo turns; see `LIVE_VERIFICATION.md`) |

Other real tools, not used here but confirmed to exist:
`memory_get_all` (paged, newest first, `page`/`page_size`),
`memory_get_by_id`, `memory_update`, `memory_delete_by_id`,
`memory_delete_all`, `memory_promote`, `knowledgebase_search`,
`knowledgebase_upload_document`, `datapack_create`,
`datapack_describe`, `datapack_search`, `conversation_get`,
`conversation_list`.

## Corrections vs Stage 1 (what was wrong, fixed in Stage 2)

1. **`context_search` bucket name.** Stage 1's mock returned
   `knowledgebase`; the real bucket is `knowledge_base`. Fixed in
   the mock, the client normaliser, the tests, and the web UI.
2. **`conversation_create` signature.** Stage 1's mock took
   `(text, agent_id)`; the real tool takes `(agent_id, session_id,
   title, …)` and has no text argument. Turns are saved with
   `conversation_add_message`. Fixed: `SupportAgent.resolve_ticket`
   now creates the conversation, then saves the turn.
3. **No `scope` argument.** Tool-level `scope` (`"read"`/`"write"`/
   `"admin"`) was retired in Meko v2.1.0 — never send it. The live
   client does not send it.
4. **`memory_add` has no `source` argument.** The source is carried
   in `metadata` for live; the mock keeps it as a plain field for
   the trace view. Same visible result, honest mapping.
5. **Datapack identity is an ID, not a name.** Live calls pass
   `datapack_id`; the client resolves the name first.

## Sharing semantics — read this before claiming "shared memory"

- `memory_search` / `memory_get_all` are scoped to
  `(datapack_id, user_id)`; `agent_id` is trace attribution, **not**
  a filter. So Agent A and Agent B running as the **same user**
  in the **same datapack** do see each other's memories — that is
  exactly the RecallDesk demo (two agents, one user, one datapack).
- **Cross-user** sharing is different: `memory_promote` moves a
  memory into the datapack's shared knowledge layer (one-way,
  owner/maintainer only, removes it from the private store). The
  demo does not need it and does not call it. Do not claim in the
  submission that any teammate automatically sees a private memory.
- The MCP skill guide also warns: `memory_get_all` is a recent
  window (~20 rows + total), not an export; do not invent
  pagination arguments for tools that reject them.

## Free-tier quotas (one-time allowances, per official docs)

Free plan limits are **one-time for the life of the account** and do
not reset; deleting data does not lower the counters. Relevant
meters: 1,000 conversation turns, 10,000 memory adds, 1,000 memory
searches, 1,000 knowledge-base searches, **1,000 context searches**,
2,000 searchable conversation turns, 10M Workbench tokens. A
`context_search` does not count as a memory or knowledge-base
search. Hitting a limit returns a `free_tier_limit_reached` error
naming the meter. The demo's handful of calls is nowhere near these
limits, but the numbers matter for the submission's honesty section:
the video should not claim unlimited free usage.

## Live verification procedure (done 2026-12-11 — keep for re-runs)

The key is connected via the `custom.meko` connector; no key
goes in the environment or the shell. Re-running the demo
reuses the same datapack and the same trace conversation
(session `recalldesk-live-demo`), so run it only once per
verification pass — a second run would store 4 duplicate
memories.

```bash
cd hackathon-contextcon
export MEKO_TRANSPORT=live
# MEKO_MCP_URL defaults to https://mcp.mekodata.ai/mcp
python3 demo/run_demo.py         # 4 tickets, now against live Meko
python3 -m unittest discover -s tests -v
node tests/ui_smoke.js
```

Record for each step: wall-clock latency, whether the datapack was
found by name, whether `context_search` returned the stored fact
in the `memory` bucket, and the exact `score`/`match_quality`.
If any step fails, paste the error message (it never contains key
material) and stop — do not retry with a different key or account.
After verification, check `memory_get_all` (via the
`custom.meko` helper): Meko auto-extracts paraphrased memories
from saved conversation turns, so delete any rows that are not
the 4 explicit demo facts, leaving exactly 4 memories in
`recalldesk-support`.

## Status

- Mock transport: verified locally (demo 4/4, tests, web UI smoke).
- Live transport: **full 4-ticket demo verified 2026-12-11** —
  see `LIVE_VERIFICATION.md`. Fan's Meko account + key are
  connected via the `custom.meko` connector (surrogate auth,
  no key in the environment). `MEKO_TRANSPORT=live python3
  demo/run_demo.py` passed **4/4 in 20.35 s**: Agent B
  recalled the correct ticket's fact with one
  `context_search` on every ticket (scores 0.658 / 0.346 /
  0.683 / 0.618, `match_quality` mid throughout, 0 re-asked
  questions; cold agent re-asked 3 each time). Datapack
  `recalldesk-support` (id
  `635a7e1e-21cb-4eb8-b3ff-93ef9693b0d7`) holds exactly the 4
  demo memories, no duplicates — 4 server-side auto-extracted
  paraphrase rows were found and deleted.
- **API drift, now handled:** the live server lists 63 tools
  (not 32 in the older docs) and requires `conversation_id`
  on every call; `memory_add` takes `metadata` as a JSON
  string. `app/meko_client.py` was updated to the current API
  on 2026-12-11 (surrogate auth, stable demo conversation,
  new response shapes). The earlier single round-trip
  (T-1042, score 0.858, `match_quality` high) is recorded in
  `LIVE_VERIFICATION.md` alongside the full demo.
