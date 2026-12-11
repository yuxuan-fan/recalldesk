# ContextCon — theme decision + official check (Stage 1)

Date: 2026-12-11. Author: Muse (subagent, Stage 1 only — no registration,
no submission, no GitHub push, no personal data entered).

## 1. Official-page check — result: NOT re-confirmed live

- Attempted: `browser.open` on
  https://www.hackerearth.com/lp/challenges/contextcon on 2026-12-11.
- Result: **failed — receive timeout, no page content returned.**
  Per instruction the same fetch was not retried.
- Fallback source: the deep-research report of 2026-12-11, which read
  the official page by index fetch that day:
  `~/workspace/research_notes/find-hackathons-muse-full-takeover-20261211-0155/report.md`
  §1 and `notes/source-03-contextcon.md`.
- **Therefore every competition fact below is "as verified 2026-12-11",
  not "re-confirmed today".** Before registering or submitting, open
  the official page again and re-check deadline, themes, weights and
  submission rules. If anything changed, the changed value wins.

### Facts carried over (2026-12-11 verification)

| Item | Value |
|---|---|
| Competition | ContextCon: Remember Everything — Yugabyte / Meko, HackerEarth |
| Official page | https://www.hackerearth.com/lp/challenges/contextcon |
| Submissions due | 2027-01-17 23:59 PT = **2027-01-18 15:59 Beijing** |
| Judging | 2027-01-18 – 2027-01-24 |
| Final Demo Day | Date TBD; finalists demo live to judges, online |
| Winners announced | Feb 2027 (exact date unconfirmed) |
| Prizes | $10,000 total, 5 awards: Grand $4,000; Runner-up $2,500; Second runner-up $1,500; Best use of shared memory $1,000; People's choice $1,000 |
| Solo | Explicit: "Build solo or in a team of up to four people." 18+; students, professionals, indie builders welcome |
| Format | Fully virtual. Finalist live demo is online. Camera requirement: **not stated** |
| Judging weights | Use of Meko 30%, Impact & usefulness 25%, Technical execution 20%, Innovation 15%, Presentation 10% |
| Submit | Recorded demo video <5 minutes; public/open-source GitHub repo with setup instructions; documentation optional |
| Registration needs | Name, email, company, LinkedIn profile, GitHub profile (per official page) |
| Hard requirement | Every project must use Meko as its context layer via a single MCP endpoint; any model / MCP client |

### The 8 official themes (as listed 2026-12-11)

1. Coding agents / agent development lifecycle
2. Agentic support
3. Fraud detection
4. Marketing
5. Financial planning
6. Medical record management
7. Auditability
8. Token efficiency

No change to this list was confirmed or observed in Stage 1 — the
live re-check failed, so "no change" here means "no new information",
not "verified unchanged".

## 2. Chosen theme: Agentic Support

**Project: RecallDesk — a support agent that remembers across agents
and sessions, through Meko shared memory.**

One-line pitch: *The next agent never asks the same question twice.*

### Why this one wins for a solo + AI entrant

Scored against the brief: real usable demo, judges like it, no
external real data needed, Meko is the core (not a garnish).

| Criterion | Agentic Support |
|---|---|
| Meko is the product (30% weight) | **Best.** Shared memory *is* the loop: Agent A learns, Agent B recalls via one `context_search`. No Meko, no product. Also directly targets the $1,000 "Best use of shared memory" prize. |
| Impact (25%) | **High and universal.** Every support team has the "start from zero" pain; a judge needs no domain background to feel it in 30 seconds. |
| Real usable demo | **Yes.** A two-agent, two-day ticket story plays live in <5 min: resolve → store → recall → answer without re-asking. Visible before/after (cold agent vs. Meko agent). |
| No external real data | **Yes.** All customers, tickets and resolutions are synthetic seed data in `app/seed_data.json`. No real tickets, no real PII, no API keys to third-party systems. |
| Solo-buildable | **Yes.** One web/CLI flow, one datapack, one MCP client, one demo script. No multi-system integration. |
| Innovation (15%) | Shared memory across *agents* (not per-agent RAG, not a single chatbot with history). Provenance + trace on every answer. |

### Why not the others

- **Fraud detection** — runner-up. Also a strong Meko story (patterns
  shared across cases) and synthetic data works. Loses to support on
  two points: a fraud demo needs a believable risk-scoring story to
  feel real, and judges must trust the synthetic "fraud" signals;
  support's before/after is instantly legible. Keep as backup if the
  support demo stalls.
- **Coding agents / ADLC** — strong Meko fit (shared decisions across
  agents), but the demo speaks mainly to developers, and the field is
  likely crowded with agent-coding entries. Harder to make the
  5-minute video land for generalist judges.
- **Auditability** — Meko traces are central, but the demo is
  abstract ("here is a trace") and the impact story is compliance-
  flavoured; hard to show a user-visible win in 5 minutes.
- **Token efficiency** — measurable (tokens saved by `context_search`
  vs. dumping full history), but narrow: it reads as an optimisation
  feature, not a product, and Impact (25%) is harder to argue.
- **Marketing / Financial planning** — need credible domain content
  and plausible data to feel real; financial advice also invites
  accuracy/compliance questions a solo entry doesn't need.
- **Medical record management** — explicitly avoided: sensitive data,
  compliance questions, and it leans on fan's work background, which
  fan has repeatedly said not to anchor on.

### Risks / open questions

- Final Demo Day: live online demo for finalists. Camera requirement
  **not stated** on the official page — confirm before the final.
- "Best use of shared memory" ($1,000) is a separate prize; the demo
  must make the *shared* part unmissable (two different agents, one
  datapack), not just "a chatbot with memory".
- Meko live behaviour (latency, extraction quality, exact tool
  surface) is **unverified** in Stage 1 — the demo runs on a local
  mock. Live verification is a Stage 2 task after fan creates a
  Meko Cloud account.
- Submission language: the official page is in English; the language
  of submission materials was **not stated** on the page as read.
  README/demo are drafted in English on that basis.

## 3. Skeleton completion (Stage 1)

Done and run locally (see §4):

- [x] Theme chosen: Agentic Support / RecallDesk
- [x] `README.md` — submission draft (English)
- [x] `STRUCTURE.md` — architecture + file map
- [x] `app/meko_client.py` — MCP client, mock transport default,
      live transport present but blocked without env vars
- [x] `app/mock_meko.py` — in-process mock of the Meko MCP tools
      used here (`memory_add`, `memory_search`, `context_search`,
      `conversation_create`)
- [x] `app/support_agent.py` — Agent A / Agent B ticket flow
- [x] `app/seed_data.json` — synthetic data only
- [x] `demo/run_demo.py` — one memory round-trip, with asserts
- [x] `tests/test_demo.py` — stdlib unittest
- [x] `.env.example`, `.gitignore`, `LICENSE` (MIT, to confirm)

Not done (deliberately, Stage 1 scope):

- [ ] Live Meko Cloud call — needs fan's Meko Cloud account + API key
- [ ] Real web UI (the demo is CLI for now; UI is Stage 2)
- [ ] Demo video (<5 min) — script outline only, in `STRUCTURE.md`
- [ ] HackerEarth registration
- [ ] GitHub repo creation / push

## 4. How to run locally

```bash
cd ~/workspace/hackathon-contextcon
python3 demo/run_demo.py        # memory round-trip, prints PASS/FAIL
python3 -m unittest discover -s tests -v
```

Python 3.11+ only, standard library only, no install, no network,
no account, no key.

## 5. What fan still needs to do (listed only — not done here)

1. **Re-check the official page** before registering:
   https://www.hackerearth.com/lp/challenges/contextcon —
   confirm deadline (2027-01-18 15:59 Beijing as carried over),
   themes, judging weights, submission rules, and whether the
   finalist live demo needs a camera.
2. **Register on HackerEarth** for ContextCon (name, email, company,
   LinkedIn profile, GitHub profile — per official page). Fan only.
3. **Create an empty public GitHub repo** for RecallDesk (name TBD
   by fan; suggested `recalldesk`). Fan only — no push was made.
4. **Create a Meko Cloud account** (free tier, per Meko docs) and
   create an API key for Stage 2 live verification. Fan only — do
   not send the key to Muse in chat; Stage 2 will use it via env
   vars only.
5. **Decide**: keep the Agentic Support theme, or switch to the
   backup (Fraud detection) — say the word and Stage 2 pivots.
