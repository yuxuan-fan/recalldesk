# RecallDesk — demo video script (< 5 minutes)

Format: screen recording + voiceover only. **No on-camera appearance.**
Target length: **4:30**. Record the web UI at `web/index.html` (mock
transport) for the visual story; the narration states once, at the
start, that the recording runs on the local mock and that the same
calls go to live Meko with a key (see `MEKO_LIVE.md`) — do not
present mock results as live Meko results.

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

### 3:50–4:30 — How it works + close (40s)
**Screen:** memory inspector + trace visible. Overlay the repo URL
and setup command on screen for the last 10 seconds.
**Voiceover:**
> "Underneath, it is one Meko datapack behind a single MCP
> endpoint. Agents call `memory_add` to store what they learn and
> `context_search` to recall it — the same calls work against live
> Meko Cloud with an API key. One datapack, every agent, no one
> starts from zero. RecallDesk — code and setup instructions are
> in the repo linked below."

## Recording checklist

- [ ] Web UI open at `web/index.html`, datapack empty (press Reset first).
- [ ] Screen 1920×1080, browser zoom 100%, no other windows/notifications.
- [ ] Record in one take per section; cut between sections, not mid-click.
- [ ] Voiceover recorded separately in a quiet room; no camera, no face.
- [ ] Final export < 5 minutes; check the file plays back with audio.
- [ ] On-screen text at the end: repo URL + `python3 demo/run_demo.py`.
- [ ] Do NOT claim the recording shows live Meko: the first 10 seconds
      of narration + the video description must say it runs on the
      local mock and the same MCP calls target live Meko (MEKO_LIVE.md).
