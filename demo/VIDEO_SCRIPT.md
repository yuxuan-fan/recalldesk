# RecallDesk — demo video script (< 5 minutes)

Format: screen recording + voiceover only. **No on-camera appearance.**
Target length: **4:30**.

Honesty rule, updated 2026-12-11 after live verification: the web-UI
shots are a visualisation of the flow (the in-page UI runs on the
mock transport), but the loop itself was verified against **live
Meko Cloud on 2026-12-11** — `MEKO_TRANSPORT=live python3
demo/run_demo.py`, **4/4 tickets PASS**, Agent B recalled each
ticket with one `context_search`, 0 repeat questions. Per-ticket
top-hit scores: T-1042 **0.658**, T-1057 **0.346**, T-1061
**0.683**, T-1068 **0.618** (all `match_quality` mid — honest
numbers, see `LIVE_VERIFICATION.md`). The video shows the live
terminal run on screen as proof (shot 3:50–4:30) and the narration
states the live numbers. Never claim the web-UI visuals themselves
are a live Meko session.

Rehearse the clicks in order before recording. Keep the cursor slow
and deliberate; pause half a second on each trace step so the text
is readable in the recording.

## Shot list

### 0:00–0:30 — The pain (30s)
**Screen:** web UI, ticket queue visible, T-1042 selected. No clicks yet.
**Voiceover:**
> "Every support team has the same problem. A customer explains their
> printer, their firmware version, and the fix that already worked —
> and then the next agent asks all of it again. Three agents, three
> times, same questions. The knowledge was in the company. It just
> never left the first agent's head."

### 0:30–1:20 — Agent A resolves, memory is stored (50s)
**Screen:** click **"1 · Run Agent A — resolve"** for T-1042. The chat
shows the resolution; the memory inspector gains `mem-…` with the
full fact text; the trace shows `memory_add` → `conversation_create`
→ `conversation_add_message`.
**Voiceover:**
> "RecallDesk fixes this with one shared datapack in Meko. Day one,
> Agent A resolves Maya Chen's ticket — her PX-420 printer drops
> off Wi-Fi on firmware 2.3.1. The fix is a USB cable and a rollback
> to 2.3.0. Watch the right-hand panel: that fact is stored once, in
> Meko, with its source — ticket T-1042, Agent A. The conversation
> is saved too, so the fact can be traced back to the ticket."

### 1:20–2:50 — Agent B recalls, zero repeated questions (90s)
**Screen:** click **"2 · Run Agent B — recall"**. The Day 2 follow-up
appears, then Agent B's reply with the provenance line
("source memory mem-… · T-1042 · score …"). Point at the trace:
one `context_search`, one hit. Then click **"Show cold agent"** and
show its three repeated questions side by side in the Before/After
panel (3 vs 0).
**Voiceover:**
> "Day two. A different agent, a new session, same customer:
> 'my printer dropped off Wi-Fi again.' Agent B makes exactly one
> call — `context_search` — and answers with the known fix. Zero
> repeated questions, and every answer carries its source memory.
> Here is the same follow-up with a cold agent that has no shared
> memory: printer model? Firmware version? Workaround? Three
> questions the customer already answered yesterday."

### 2:50–3:50 — Breadth: three more tickets (60s)
**Screen:** switch to T-1057, click **"▶ Run full story"**; then
T-1061 and T-1068 the same way (fast cuts are fine — keep each
ticket's reply + provenance line on screen for ~3 seconds). End on
the memory inspector showing four memories, one per ticket.
**Voiceover:**
> "It is not one trick. Same loop, three more tickets: a router
> that drops its VPN after every reboot, a headset whose microphone
> cuts out on calls, a scanner producing blank pages. Each agent
> learns once, each follow-up recalls — and Maya's printer memory
> never leaks into Sam's router answer. Four tickets, four memories,
> zero repeated questions."

### 3:50–4:30 — Live proof + close (40s)
**Screen:** cut to a terminal running the live demo against Meko
Cloud (record this shot for real, do not fake the output):
`MEKO_TRANSPORT=live python3 demo/run_demo.py` — show the
`4/4 cases PASS` line and the per-ticket scores on screen for
at least 5 seconds. Then overlay the repo URL and setup command
for the last 10 seconds.
**Voiceover:**
> "And this is not just a mock-up. The same four tickets ran
> against live Meko Cloud: four out of four passed, every
> follow-up recalled with a single search, zero repeated
> questions. Scores were 0.66, 0.35, 0.68 and 0.62 — solid
> mid-range matches, not inflated. One datapack, every agent,
> no one starts from zero. RecallDesk — code and setup
> instructions are in the repo linked below."

## Recording checklist

- [ ] Web UI open at `web/index.html`, datapack empty (press Reset first).
- [ ] Live-proof shot: run `MEKO_TRANSPORT=live python3 demo/run_demo.py`
      in a terminal and capture the real `4/4 cases PASS` output.
      Do NOT re-run the live demo without clearing the datapack first
      (`memory_add` is not deduped — a re-run would duplicate memories).
- [ ] Screen 1920×1080, browser zoom 100%, no other windows/notifications.
- [ ] Record in one take per section; cut between sections, not mid-click.
- [ ] Voiceover recorded separately in a quiet room; no camera, no face.
- [ ] Final export < 5 minutes; check the file plays back with audio.
- [ ] On-screen text at the end: repo URL + `python3 demo/run_demo.py`.
- [ ] Narration + video description must say: web-UI shots visualise
      the flow; the loop was verified live on Meko Cloud on
      2026-12-11 (4/4 PASS, scores 0.658 / 0.346 / 0.683 / 0.618,
      match_quality mid). Do NOT claim the web-UI visuals are a
      live Meko session, and do NOT claim high match quality.
