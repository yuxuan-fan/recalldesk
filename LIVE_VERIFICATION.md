# Live Meko verification — 2026-12-11

First real call against Meko Cloud, using fan's key via the
`custom.meko` connector (key stored in the Secure Vault, never in
this repo or in chat). Helper:
`~/workspace/custom-connectors/custom.meko/bin/meko_mcp.py`.

## Account and datapack

- Meko account exists, owner is fan's account, user id
  `36064238-dee9-4b5f-bece-cadfc88e4dca`.
- Account had one default datapack, `meko_default_datapack`
  (created 2026-12-11 02:39 UTC, id
  `c4d374cf-9fb9-480b-847e-72b06df8138d`).
- Created `recalldesk-support`, datapack id
  `635a7e1e-21cb-4eb8-b3ff-93ef9693b0d7`, for the demo.
- Verification conversation id
  `0b63e03d676e9e4d4b7a4c4ba7492295`
  (title "RecallDesk live verification", session
  `recalldesk-live-verify`).

## Round-trip result: PASS

1. Agent A (`agent_id` `recalldesk-agent-a`) stored the T-1042
   fact with `memory_add`: "Customer Maya Chen, printer PX-420,
   firmware 2.3.1 breaks Wi-Fi after update. Workaround: USB
   cable plus roll back to firmware 2.3.0." Memory id
   `eb3e37e8-572e-4c1e-9139-c61fd8424040`.
2. Agent B (`agent_id` `recalldesk-agent-b`, a different agent)
   called `context_search` once. The fact came back in the
   `memory` bucket, score **0.858**, `match_quality` **high**,
   `agent_hint` "Strong match: use these results to answer."
   `knowledge_base` was empty, as expected.
3. `memory_search` from Agent B also found it (raw similarity
   0.754). This confirms the docs claim: memory search is
   cross-agent within a datapack, scoped by datapack plus user,
   not by `agent_id`.
4. The smoke-test memory was deleted with
   `memory_delete_by_id` ("Memory deleted successfully!") and
   `memory_get_all` confirmed the datapack is empty again
   (`total` 0), ready for the real demo run.

## API drift found (important)

The live server in December 2026 is **not** the 32-tool API the
Stage 2 docs and `app/meko_client.py` were written against:

- The server lists **63 tools** (`tools/list`).
- **Every call needs a `conversation_id`** from
  `conversation_create`. Without it the server returns
  `{"error": "conversation_id_required"}`. This applies to
  `datapack_list`, `datapack_search`, `memory_add`,
  `context_search` and the rest.
- `memory_add` takes `metadata` as a **JSON string**, not an
  object.
- `conversation_create` works without a datapack id when the
  server can resolve a default datapack for the caller.

Consequence: `app/meko_client.py`'s live transport will fail
against the current server (it sends no `conversation_id` and
passes `metadata` as an object). The full 4-ticket live demo
has **not** run yet. Next step: update the live client to the
current API, then run `demo/run_demo.py` with the live
transport and record the result here.

## Demo video — recorded 2026-12-11

`demo/recalldesk-demo.mp4` — **2:29, 1920×992, H.264 + AAC**,
14 MB. Voiceover is TTS (single voice, Helio), scripted from
`demo/VIDEO_SCRIPT.md`. Shots: web-UI flow in a real browser
(T-1042 Agent A → Agent B + cold-agent comparison, then
T-1057/T-1061/T-1068 full stories, ending on 4 memories),
live-proof terminal shot, end card with the repo URL.

For the video the datapack was cleared first, then the live
demo was re-run once (2026-12-11, `demo/raw/live-demo-run.log`):
**4/4 PASS in 17.09 s**, scores T-1042 **0.658**, T-1057
**0.345**, T-1061 **0.683**, T-1068 **0.618**, all
`match_quality` mid. The 4 auto-extracted paraphrase rows
reappeared after this run and were deleted again; final
datapack state re-checked: exactly the 4 demo memories, no
paraphrase rows. The terminal shot shows verbatim key lines
from that real run (full output in
`demo/raw/live-demo-run.log`); the web-UI shots are a mock
visualisation of the flow, as the video and its end card state.
Raw captures and voiceover tracks are in `demo/raw/`.
Not uploaded to YouTube, not submitted.

Side fix made while recording: `web/index.html` footer
previously said "Live Meko has not been called from this repo"
— now stale, corrected to state the loop was verified live on
2026-12-11. Local change, not pushed yet.

## Full live demo — PASS 4/4, 2026-12-11

Client updated to the current API (see "What changed in the
client" below), then the demo ran **once** against live Meko:

```bash
MEKO_TRANSPORT=live python3 demo/run_demo.py
# 4/4 cases PASS (20.35s total), exit 0
```

Auth: no key in the environment. The client authenticates
through the registered `custom.meko` connector surrogate
(`dynamic_credentials`, provider `custom.meko`, host
`mcp.mekodata.ai`). No key was read, printed or stored.

Per-ticket results (Agent A resolves and stores, Agent B
recalls with one `context_search`, cold agent re-asks 3
questions each time):

| Ticket | Top-hit score | match_quality | Memory hits returned | Latency |
|---|---|---|---|---|
| T-1042 Maya Chen, PX-420 printer Wi-Fi | 0.658 | mid | 1 | 5.18 s |
| T-1057 Sam Ortiz, RT-300 router VPN | 0.346 | mid | 3 | 4.85 s |
| T-1061 Priya Nair, HS-90 headset mic | 0.683 | mid | 5 | 5.95 s |
| T-1068 Tom Becker, SC-55 scanner blank pages | 0.618 | mid | 6 | 4.37 s |

Every Agent B recall returned the correct ticket's own fact
(the recalled text names that ticket id and device — the
demo checks this, a wrong-ticket top hit would FAIL), and
Agent B re-asked **0** questions on all four tickets. The
cold agent re-asked all 3 key facts on all four.

Honest notes on the numbers:

- Scores are lower than the earlier single round-trip (0.858,
  high), because the demo follow-ups are natural customer
  messages ("printer dropped off Wi-Fi again"), not a
  near-verbatim repeat of the stored fact. The top hit was
  still the right ticket every time.
- The hit count grows as memories accumulate (1, 3, 5, 6):
  later queries also surface other tickets' facts as lower
  hits. Ranking holds up, but the demo does not hide that
  cross-ticket near-misses exist in the result list.
- `match_quality` was `mid` on all four tickets, never `high`.

## What changed in the client

`app/meko_client.py` (`_LiveMeko`), updated 2026-12-11:

- Auth: the `Authorization: Bearer <key>` header is gone.
  Each request gets the `custom.meko` surrogate via
  `dynamic_credentials.add_surrogate_to_request`. No key is
  held by the client object and `MEKO_API_KEY` is no longer
  read. Redirects are refused (`_NoRedirect`).
- Conversation: the client creates one stable trace
  conversation on first use (session id
  `recalldesk-live-demo`, which reconnects the same
  conversation on re-runs) and passes its id as
  `conversation_id` on every tools/call except
  `conversation_create` itself (that tool takes no
  `conversation_id` — its schema forbids extra properties).
  An explicitly passed `conversation_id`, such as a ticket
  conversation, is never overwritten.
- `memory_add` sends `metadata` as a JSON string and unwraps
  the current `{"results": [{id, memory, ...}]}` shape.
- `context_search` unwraps the current `{"results": {...},
  "match_quality", "agent_hint"}` shape and returns
  `match_quality` / `agent_hint` alongside the three buckets.
  The conversation bucket arrives as `{"hits": [...],
  "thread": [...]}` and is normalised from `hits`.
- `datapack_list` handles the bare-list result and the live
  `datapack_id` / `datapack_name` row keys.
- Tool results carrying an `error` field now raise instead
  of returning an empty result.
- Mock transport and all public method signatures are
  unchanged. `demo/run_demo.py` now times each case, prints
  the top-hit score and `match_quality`, and FAILS a case if
  Agent B's top hit is not that ticket's own fact.
- `tests/test_demo.py`: the two live-transport guard tests
  were updated to the new auth model (live construction needs
  no env key; a dead local URL still fails loudly). Mock tests
  still pass: `python3 -m unittest discover -s tests -v`
  12/12, `node tests/ui_smoke.js` OK.

## Server-side conversation extraction (found during cleanup)

After the demo, `memory_get_all` showed **8** memories, not
4. The extra 4 were paraphrased issue summaries that Meko
extracted server-side from the `conversation_add_message`
turns (for example: "On December 11, 2026, the user reported
a scanning issue: their scanner produces blank pages...").
They name no customer, device or fix — they are restatements
of the same 4 tickets, not new facts.

All 4 extracted rows were deleted with
`memory_delete_by_id`. Final state, confirmed with
`memory_get_all`: **total 4**, exactly the 4 explicit demo
facts, no duplicates:

- `3661aa00-d29b-4ef4-9886-cfedb1fb16ba` — T-1042 Maya Chen,
  PX-420, USB cable + roll back to 2.3.0
- `862fa36b-e42b-4372-8252-12299d44e873` — T-1057 Sam Ortiz,
  RT-300, fast roaming off + static channel 6
- `421e1aa6-6001-485d-a01e-0da8e047f891` — T-1061 Priya Nair,
  HS-90, reset + noise-cancellation boost off
- `92f66fdc-2b2b-438e-b333-98ac21682665` — T-1068 Tom Becker,
  SC-55, reinstall driver 3.0.1 + clean feeder roller

Watch item: the extraction is a server-side background job,
so if the datapack is re-checked later and paraphrased rows
have reappeared, that is Meko re-extracting from the stored
conversation turns, not a new demo run. The 4 ticket
conversations themselves remain stored (that is what the
`conversation` bucket is for); only the duplicate memory
rows were removed.
