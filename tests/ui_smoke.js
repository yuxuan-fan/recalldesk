/* Node smoke test for web/app.js (no browser needed).
 * Run: node tests/ui_smoke.js   (from hackathon-contextcon/)
 * Exit 0 = UI logic OK. Checks the same round-trip the Python
 * demo checks, plus the cold-agent comparison and trace shape.
 */
"use strict";
const assert = require("node:assert");
const { SEED, MockMeko, SupportAgent } = require("../web/app.js");

for (const ticket of SEED.tickets) {
  const client = new MockMeko();
  const a = new SupportAgent("agent-a", client);
  const stored = a.resolveTicket(ticket, ticket.resolution);
  assert.ok(stored.memory.id.startsWith("mem-"), ticket.id + " memory id");
  assert.equal(stored.trace.length, 3, ticket.id + " resolve trace");
  assert.equal(stored.trace[0].tool, "memory_add");

  const b = new SupportAgent("agent-b", client);
  const result = b.handleFollowup(ticket.customer, ticket.followup, ticket.keyFacts);
  assert.ok(result.memoryUsed, ticket.id + " recall hit");
  assert.deepEqual(result.reasked, [], ticket.id + " no re-ask");
  assert.equal(result.trace[0].tool, "context_search");
  assert.ok(result.reply.includes(ticket.resolution.split(" + ")[0].split(" and ")[0]),
    ticket.id + " reply contains the fix");

  const cold = b.coldFollowup(ticket.customer, ticket.followup, ticket.keyFacts);
  assert.deepEqual(cold.reasked, ticket.keyFacts, ticket.id + " cold re-asks");
  assert.equal(cold.memoryUsed, null);
}
// No cross-ticket leak in the UI logic either.
const client = new MockMeko();
for (const t of SEED.tickets) new SupportAgent("agent-a", client).resolveTicket(t, t.resolution);
const hit = new SupportAgent("agent-b", client)
  .handleFollowup("Maya Chen", "printer dropped off Wi-Fi again",
    ["printer model", "firmware version", "workaround"]);
assert.ok(hit.memoryUsed.text.includes("PX-420"));
assert.ok(!hit.memoryUsed.text.includes("RT-300"));
console.log("UI logic OK: " + SEED.tickets.length + " tickets, recall + cold-agent + trace verified");
