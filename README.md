# RecallDesk — Agentic Support that remembers

**ContextCon: Remember Everything — Yugabyte / Meko, HackerEarth**
Theme: **Agentic Support** (one of the 8 official themes)

> Status: Stage 2 complete. Web UI, four demo tickets, expanded tests
> and a <5-minute video script are done. **Live Meko: full 4-ticket
> demo verified 2026-12-11** (see `LIVE_VERIFICATION.md`):
> `MEKO_TRANSPORT=live python3 demo/run_demo.py` passed **4/4 in
> 20.35 s** — Agent B recalled the correct ticket's fact with one
> `context_search` on every ticket (scores 0.658 / 0.346 / 0.683 /
> 0.618, `match_quality` mid, 0 re-asked questions; cold agent
> re-asked 3 each time). Datapack `recalldesk-support` holds
> exactly the 4 demo memories. Nothing is submitted yet.
> Everything below runs locally on the mock transport by default —
> no account, no key, no network.

## The problem

Every support agent starts from zero. A customer explains the same
printer, the same firmware version, the same workaround three times to
three different agents — because each agent keeps its own context.

## What RecallDesk does

RecallDesk is a support agent that shares memory across agents and
sessions through **Meko as its single context layer** (one MCP endpoint,
one datapack per support team):

1. **Agent A** resolves a ticket and the durable facts it learned are
   stored in Meko (`memory_add` / conversation capture).
2. **Agent B** — a different agent, a new session — picks up the same
   customer's follow-up, calls `context_search` once, and answers
   **without re-asking** for the device model, firmware version, or the
   workaround that already worked.
3. Every answer carries its provenance: which memory it came from, and
   the trace of how it was produced. Nothing is silently invented.

Demo story (all data synthetic, no real customer data):

- **T-1042 — Maya Chen**, printer `PX-420`, firmware `2.3.1` breaks
  Wi-Fi after an update. Workaround: USB cable + roll back to `2.3.0`.
- **T-1057 — Sam Ortiz**, router `RT-300`, firmware `4.1.0` drops the
  VPN tunnel after every reboot. Fix: turn off fast roaming, static
  Wi-Fi channel 6.
- **T-1061 — Priya Nair**, headset `HS-90`, firmware `1.4.2` cuts out
  the microphone on calls. Fix: reset the headset, turn off
  noise-cancellation boost.
- **T-1068 — Tom Becker**, scanner `SC-55`, driver `3.0.2` scans blank
  pages. Fix: reinstall driver `3.0.1`, clean the feeder roller.
- Day 1, Agent A learns a ticket's fact and stores it.
- Day 2, Agent B gets the same customer's follow-up, recalls the fact
  in one `context_search`, and replies with the known fix — no
  repeated questions. A cold agent with no shared memory has to ask
  all three key facts again (shown side by side in the web UI).

## Why this theme

See `DECISION.md` for the full comparison of the 8 themes. Short version:
shared memory *is* the product here, not a feature bolted on — so the
30% "Use of Meko" judging weight is earned by the core loop, not by a
demo slide. Support is universal (Impact 25%), the demo is visual and
scriptable in under 5 minutes, and it needs no external real data.

## Project structure

```
.
├── README.md            # this file (submission draft)
├── DECISION.md          # theme choice, official-check result, next steps
├── STRUCTURE.md         # architecture + file map
├── MEKO_LIVE.md         # verified live Meko wiring, quotas, verification steps
├── LICENSE              # MIT (to be confirmed at publish time)
├── .env.example         # placeholders only — never put a real key here
├── .gitignore
├── app/
│   ├── __init__.py
│   ├── meko_client.py   # MCP client: mock (default) / live (real JSON-RPC)
│   ├── mock_meko.py     # in-process mock of the Meko MCP tools used here
│   ├── support_agent.py # Agent A / Agent B ticket flow (generic tickets)
│   └── seed_data.json   # 4 synthetic customers + tickets (no real data)
├── web/
│   ├── index.html       # Web UI (ticket queue, chat, trace, memory inspector)
│   ├── style.css        # zero external resources — works offline
│   └── app.js           # same demo logic as the Python code, in the browser
├── demo/
│   ├── run_demo.py      # all 4 memory round-trips + cold-agent comparison
│   └── VIDEO_SCRIPT.md  # <5 min video storyboard + voiceover (no on-camera)
└── tests/
    ├── test_demo.py     # stdlib unittest (round-trips, trace, live guards)
    └── ui_smoke.js      # node smoke test for web/app.js (no browser needed)
```

## Run the demo (no account, no key, no network)

Requires Python 3.11+ only — standard library only, nothing to install.

```bash
cd hackathon-contextcon
python3 demo/run_demo.py
```

Runs all 4 tickets (Agent A resolves → Agent B recalls → cold
agent re-asks), then prints e.g. `4/4 cases PASS`. Exit code 0 =
all pass.

Run the tests:

```bash
python3 -m unittest discover -s tests -v
node tests/ui_smoke.js
```

## Web UI (no account, no key, no network)

Zero external resources — double-click it, or serve it:

```bash
cd hackathon-contextcon/web
python3 -m http.server 8000
# open http://localhost:8000/
```

Pick a ticket, press **Run full story (A → B)**: the chat shows
Agent A resolving and Agent B recalling with its source memory,
the trace panel shows every MCP call in order, the memory
inspector shows the shared datapack, and the Before/After panel
compares the cold agent (3 repeated questions) with RecallDesk (0).

## Live Meko (verified 2026-12-11 — full demo 4/4)

`app/meko_client.py` has a real live path: a standard-library
Streamable-HTTP MCP client speaking JSON-RPC 2.0 to the single
endpoint `https://mcp.mekodata.ai/mcp`, with a `User-Agent`
header and auth from the registered `custom.meko` connector —
the key lives in the Secure Vault and reaches each request as
a surrogate, so no key is read, stored or pasted anywhere
(see `MEKO_LIVE.md` for the verified tool names and
parameters, free-tier quotas, and the corrections made to Stage 1's
mock: `context_search` buckets are `memory` / `knowledge_base` /
`conversation`, `conversation_create` takes `title`/`session_id`,
and there is no `scope` argument since Meko v2.1.0).

Run the demo against live Meko with the key already connected:

```bash
MEKO_TRANSPORT=live python3 demo/run_demo.py
```

Full verification results are in `LIVE_VERIFICATION.md`. Do not
paste a real key into the repo, chat, or `.env`.

Sharing note, from the docs: memories are scoped to
`(datapack_id, user_id)` and `agent_id` is trace attribution, not a
filter — so Agent A and Agent B as the same user in the same
datapack do share memories. Cross-*user* sharing needs
`memory_promote` (owner/maintainer only, one-way); the demo does
not use it and does not claim it.

## Demo video

Script + shot list + voiceover: `demo/VIDEO_SCRIPT.md` (4:30,
screen recording + voiceover, no on-camera). The web-UI shots
visualise the flow on the mock transport; the loop itself was
verified live on Meko Cloud on 2026-12-11 (`MEKO_TRANSPORT=live
python3 demo/run_demo.py`, 4/4 PASS, scores 0.658 / 0.346 /
0.683 / 0.618, all `match_quality` mid) and the script shows that
live terminal run on screen as proof — see `LIVE_VERIFICATION.md`.
Mock visuals are never presented as a live Meko session.

## Competition facts (official page, as verified 2026-12-11)

Source: `~/workspace/research_notes/find-hackathons-muse-full-takeover-20261211-0155/report.md`
§1 and `notes/source-03-contextcon.md` (official page read by index
fetch on 2026-12-11). A fresh `browser.open` re-check on 2026-12-11
timed out, so these numbers were **not** re-confirmed live in Stage 1,
and Stage 2 did not re-check them either — re-check
https://www.hackerearth.com/lp/challenges/contextcon
before registering or submitting.

- Official page: https://www.hackerearth.com/lp/challenges/contextcon
- Submissions due: **2027-01-17 23:59 PT = 2027-01-18 15:59 Beijing**
- Judging: 2027-01-18 to 2027-01-24; Final Demo Day date TBD;
  winners announced Feb 2027 (month only, exact date unconfirmed)
- Prizes: **$10,000 total, 5 awards** — Grand $4,000; Runner-up
  $2,500; Second runner-up $1,500; Best use of shared memory $1,000;
  People's choice $1,000
- Solo: explicit — "Build solo or in a team of up to four people."
  18+, students / professionals / indie builders welcome.
- Format: fully virtual. Finalists demo live to the judges, online.
  Whether a camera is required: **not stated** on the official page.
- Judging weights: Use of Meko 30%, Impact & usefulness 25%,
  Technical execution 20%, Innovation 15%, Presentation 10%
- Submit: recorded demo video **<5 minutes**; public / open-source
  GitHub repo with setup instructions; documentation optional.
- Registration needs (per official page): name, email, company,
  LinkedIn profile, GitHub profile.
- Requirement: every project must use Meko as its context layer via
  a single MCP endpoint; any model / MCP client.

## License

MIT — to be confirmed when the repo is published.
