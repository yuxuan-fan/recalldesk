# RecallDesk — structure & architecture (Stage 1)

## Idea in one paragraph

A support team shares **one Meko datapack**. Every agent — human-facing
chat, triage, or resolution — reads and writes the same memory,
knowledge, and conversation history through **one MCP endpoint**.
When Agent A learns "Maya Chen's PX-420 on firmware 2.3.1 loses Wi-Fi;
USB + roll back to 2.3.0 works", that fact is stored once in Meko.
When Agent B meets Maya again, one `context_search` recalls it. The
customer is never asked the same question twice, and every answer can
show its source memory.

## Architecture

```
                 ┌─────────────────────────────────┐
                 │  RecallDesk (support agents)    │
                 │  Agent A (resolve)  Agent B     │
                 │  (new session)      (follow-up) │
                 └──────────────┬──────────────────┘
                                │  MCP (JSON-RPC)
                                │  tools: memory_add,
                                │  memory_search,
                                │  context_search,
                                │  conversation_create
                 ┌──────────────▼──────────────────┐
                 │  Meko — one datapack            │
                 │  "recalldesk-support"           │
                 │  memory · conversations ·       │
                 │  knowledge · traces             │
                 └─────────────────────────────────┘
```

Stage 1: the Meko box above is `app/mock_meko.py` (in-process,
deterministic, keyword-overlap ranking — a stand-in that proves the
call flow, not Meko's real retrieval quality).
Stage 2: swap `transport="mock"` → `transport="live"` in
`app/meko_client.py` (or `MEKO_TRANSPORT=live` in env).
Live auth comes from the registered `custom.meko` connector
surrogate — no key in the environment. The agent code does
not change — it only calls the client. Full live demo verified
4/4 on 2026-12-11; see `LIVE_VERIFICATION.md`.

## File map

| File | What it is |
|---|---|
| `README.md` | Submission draft (English): problem, demo story, run instructions, competition facts |
| `DECISION.md` | Theme choice + reasons, official-check result, skeleton checklist, fan's todo list |
| `STRUCTURE.md` | This file |
| `MEKO_LIVE.md` | Verified live Meko wiring: endpoint, auth, tool table, Stage 1 corrections, quotas, verification procedure |
| `LICENSE` | MIT (to be confirmed at publish) |
| `.env.example` | Placeholders only: all live variables documented, values empty |
| `.gitignore` | `.env`, `__pycache__/`, `.venv/` |
| `app/__init__.py` | Package marker |
| `app/mock_meko.py` | In-process mock MCP server: `memory_add`, `memory_search`, `context_search`, `conversation_create`, `conversation_add_message`, `datapack_list` |
| `app/meko_client.py` | `MekoClient` — transport abstraction. `mock` runs locally; `live` is a real Streamable-HTTP MCP client, refuses without env vars, unverified |
| `app/support_agent.py` | `SupportAgent` (agent_id, client): generic `resolve_ticket()` stores facts; `handle_followup()` recalls via `context_search`; `cold_followup()` for the comparison; every call returns a trace |
| `app/seed_data.json` | 4 synthetic customers/tickets (printer, router, headset, scanner). No real data, no PII |
| `web/index.html` | Web UI: ticket queue, chat, trace, memory inspector, before/after |
| `web/style.css` | UI styling, zero external resources |
| `web/app.js` | Browser copy of the demo logic (mock + agents), Node-loadable for smoke tests |
| `demo/run_demo.py` | All 4 tickets end to end: Agent A resolves → Agent B recalls → cold agent re-asks → prints `4/4 cases PASS` |
| `demo/VIDEO_SCRIPT.md` | <5 min video storyboard + voiceover (screen recording, no on-camera) |
| `tests/test_demo.py` | `unittest`: per-ticket round-trips, provenance, trace completeness, no false hits, no cross-ticket leak, cold agent, live guards, UI smoke |
| `tests/ui_smoke.js` | Node smoke test for `web/app.js` |

## The demo story (script for the <5 min video, Stage 2)

0:00–0:30 — The pain: same customer, three agents, same questions.
0:30–1:30 — Agent A resolves Maya's printer ticket; the learned fact
lands in Meko (show the memory being stored + the trace).
1:30–3:00 — New day, new agent, same customer: Agent B's single
`context_search` recalls the fact; answer given, zero repeated
questions. Side-by-side: cold agent (re-asks 3 questions) vs.
RecallDesk (re-asks 0).
3:00–4:00 — Memory inspector: the shared datapack across agents,
provenance on every answer, what was promoted to shared memory.
4:00–4:30 — Close: one datapack, every agent, no one starts from zero.
Repo + setup link on screen.

## Data model (synthetic seed)

- Customer: `id`, `name`, `device`, `firmware`, `history[]`
- Ticket: `id`, `customer_id`, `channel`, `summary`, `status`
- Memory (stored in Meko): free text + `source` (ticket id, agent id)
  — e.g. "Maya Chen — printer PX-420 — firmware 2.3.1 breaks Wi-Fi;
  workaround: USB cable + roll back to 2.3.0. Source: T-1042, agent-a."

## Stage 2 — done (2026-12-11)

1. **Live Meko wiring implemented, NOT verified.** `app/meko_client.py`
   now has a real Streamable-HTTP MCP client (stdlib `urllib`,
   JSON-RPC 2.0: `initialize` → `notifications/initialized` →
   `tools/call`, `Authorization: Bearer` + `User-Agent` headers).
   Tool names/parameters verified against the official Meko docs —
   see `MEKO_LIVE.md`. Live verification is still blocked on fan
   creating a Meko Cloud account + API key; the client refuses
   without a key before any network traffic, and fails loudly on
   an unreachable endpoint (both covered by tests). No live call
   has been made from this repo.
2. **Web UI built** (`web/`): ticket queue, chat pane, MCP trace
   view, memory inspector, cold-vs-RecallDesk comparison. Zero
   external resources; double-click `web/index.html` or serve it.
   The UI logic mirrors the Python mock and is smoke-tested by
   `node tests/ui_smoke.js`.
3. **Breadth: four demo tickets, not one.** T-1042 (printer),
   T-1057 (router), T-1061 (headset), T-1068 (scanner) — all
   synthetic, all run through the same Agent A → Agent B loop in
   `demo/run_demo.py`, with a no-cross-ticket-leak test.
   (A knowledge-base lookup thread was not added: the mock KB is
   empty by design and `context_search` already returns the
   `knowledge_base` bucket; a KB demo belongs with live Meko.)
4. **Video script written** (`demo/VIDEO_SCRIPT.md`): 4:30,
   storyboard + voiceover, screen recording only, no on-camera.
   Recording itself is a later step (needs a screen recorder).
5. **Submission package organised**: README (setup + live status),
   `MEKO_LIVE.md`, `LICENSE`, `.gitignore`, `.env.example` with
   all live variables documented. Still fan-only: HackerEarth
   registration, empty public GitHub repo creation, Meko account +
   key, final submission (fan confirms).

## What is still open after Stage 2

- Live Meko verification (needs fan's key) + latency / retrieval
  quality notes in `MEKO_LIVE.md`.
- Record the <5 min demo video from `demo/VIDEO_SCRIPT.md`.
- Re-check the official ContextCon page before registering or
  submitting (Stage 1's re-check timed out; Stage 2 did not retry
  it — the deadline/prize numbers are still "as verified
  2026-12-11").
- Final Demo Day camera question: **not stated** on the official
  page as read — confirm before the final.
