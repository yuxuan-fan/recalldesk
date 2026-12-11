"""RecallDesk demo: Meko memory round-trips, end to end, for every
seed ticket.

For each ticket (all synthetic):
  Day 1 — Agent A resolves it and stores the durable fact in Meko.
  Day 2 — Agent B (different agent, new session) gets the same
  customer's follow-up, recalls the fact with ONE context_search,
  and answers without re-asking for the key facts.

Also shows the cold agent (no shared memory) for the same
follow-up, so the before/after is visible in the terminal.

Run:  python3 demo/run_demo.py   (from hackathon-contextcon/)
Stdlib only. Mock transport — no network, no account, no key.
Exit code 0 = all cases PASS, 1 = any case FAIL.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.meko_client import make_client
from app.support_agent import SupportAgent


def run_case(client, ticket: dict) -> bool:
    print(f"\n=== {ticket['id']} — {ticket['customer_name']} "
          f"({ticket['device']}) ===")
    started = time.perf_counter()
    agent_a = SupportAgent("agent-a", client)
    stored = agent_a.resolve_ticket(ticket, ticket["resolution"])
    print(f"[Agent A] Ticket {ticket['id']} resolved.")
    print(f"[Agent A] Stored memory {stored['memory']['id']}: "
          f"{stored['memory']['text']}")

    agent_b = SupportAgent("agent-b", client)
    result = agent_b.handle_followup(
        ticket["customer_name"], ticket["followup"],
        key_facts=ticket["key_facts"])
    used = result["memory_used"]
    print(f"[Agent B] context_search -> "
          f"{'HIT ' + used['id'] if used else 'MISS'}"
          + (f" (score {used.get('score')})" if used else "")
          + (f" match_quality {result.get('match_quality')}"
             if result.get("match_quality") else ""))
    print(f"[Agent B] Reply: {result['reply']}")
    print(f"[Agent B] Re-asked questions: {result['reasked'] or 'none'}")
    for step in result["trace"]:
        print(f"  trace: {step['tool']} -> {step['result']}")

    cold = agent_b.cold_followup(
        ticket["customer_name"], ticket["followup"],
        key_facts=ticket["key_facts"])
    print(f"[Cold agent] Re-asked questions: {cold['reasked']} "
          f"({len(cold['reasked'])} questions)")

    # A PASS means Agent B recalled this ticket's own fact — the
    # recalled text must name this ticket and this device, so a
    # top hit from another ticket counts as a failure, not a pass.
    correct = bool(used) and ticket["id"] in used["text"] \
        and ticket["device"] in used["text"]
    ok = correct and not result["reasked"]
    elapsed = time.perf_counter() - started
    print("PASS" if ok else "FAIL",
          f"— {ticket['id']} ({elapsed:.2f}s)")
    return ok


def main() -> int:
    seed = json.loads(
        (Path(__file__).resolve().parent.parent
         / "app" / "seed_data.json").read_text()
    )
    client = make_client()  # mock transport by default
    print(f"Datapack: {client.datapack_list()}")
    started = time.perf_counter()
    results = [run_case(client, t) for t in seed["tickets"]]
    print(f"\n{sum(results)}/{len(results)} cases PASS "
          f"({time.perf_counter() - started:.2f}s total)")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
