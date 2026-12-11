"use strict";
/* RecallDesk web UI — vanilla JS, zero dependencies, works from file://
 * The seed data below is the same synthetic data as app/seed_data.json,
 * embedded here so the page needs no fetch() and no server.
 * The in-page MockMeko mirrors app/mock_meko.py (keyword-overlap
 * ranking). It is NOT Meko Cloud — live Meko needs a key (see
 * MEKO_LIVE.md) and is not wired into this page.
 */

var SEED = {
  datapack: "recalldesk-support",
  tickets: [
    {
      id: "T-1042", customer: "Maya Chen", device: "PX-420",
      firmware: "2.3.1", channel: "chat",
      issue: "firmware 2.3.1 breaks Wi-Fi after update",
      summary: "Printer dropped off Wi-Fi after firmware update.",
      resolution: "USB cable + roll back to 2.3.0",
      keyFacts: ["printer model", "firmware version", "workaround"],
      followup: "printer dropped off Wi-Fi again"
    },
    {
      id: "T-1057", customer: "Sam Ortiz", device: "RT-300",
      firmware: "4.1.0", channel: "chat",
      issue: "firmware 4.1.0 drops the VPN tunnel after every reboot",
      summary: "VPN tunnel drops after every router reboot.",
      resolution: "turn off fast roaming and set a static Wi-Fi channel 6",
      keyFacts: ["router model", "firmware version", "fix"],
      followup: "VPN dropped again after reboot"
    },
    {
      id: "T-1061", customer: "Priya Nair", device: "HS-90",
      firmware: "1.4.2", channel: "chat",
      issue: "firmware 1.4.2 cuts out the microphone on calls",
      summary: "Headset microphone cuts out during calls.",
      resolution: "reset the headset and turn off noise-cancellation boost",
      keyFacts: ["headset model", "firmware version", "fix"],
      followup: "my mic keeps cutting out on calls"
    },
    {
      id: "T-1068", customer: "Tom Becker", device: "SC-55",
      firmware: "3.0.2", channel: "email",
      issue: "driver 3.0.2 scans blank pages",
      summary: "Scanner produces blank pages.",
      resolution: "reinstall driver 3.0.1 and clean the feeder roller",
      keyFacts: ["scanner model", "driver version", "fix"],
      followup: "my scans are coming out blank again"
    }
  ]
};

function tokens(text) {
  var m = String(text).toLowerCase().match(/[a-z0-9]+/g);
  return new Set(m || []);
}

function searchMemories(memories, query) {
  var q = tokens(query);
  var scored = [];
  memories.forEach(function (item) {
    var overlap = 0;
    tokens(item.text).forEach(function (t) { if (q.has(t)) overlap++; });
    if (overlap > 0) {
      var hit = Object.assign({}, item);
      hit.score = overlap;
      scored.push([overlap, hit]);
    }
  });
  scored.sort(function (a, b) { return b[0] - a[0]; });
  return scored.map(function (pair) { return pair[1]; });
}

/* -- Mock Meko (mirrors app/mock_meko.py) ----------------------- */
var _uid = 0;
function nextId(prefix) { _uid += 1; return prefix + "-" + String(_uid).padStart(4, "0"); }

function MockMeko(datapack) {
  this.datapack = datapack || SEED.datapack;
  this.memories = [];
  this.conversations = [];
}
MockMeko.prototype.memoryAdd = function (text, source, agentId) {
  var item = { id: nextId("mem"), text: text, source: source || "", agent_id: agentId || "" };
  this.memories.push(item);
  return { ok: true, memory: item };
};
MockMeko.prototype.memorySearch = function (query, limit) {
  return searchMemories(this.memories, query).slice(0, limit || 10);
};
MockMeko.prototype.contextSearch = function (query, limit) {
  var hits = this.memorySearch(query, limit);
  var convHits = [];
  var self = this;
  this.conversations.forEach(function (conv) {
    conv.messages.forEach(function (msg) {
      var text = (msg.input || "") + " " + (msg.output || "");
      var overlap = 0;
      tokens(text).forEach(function (t) { if (tokens(query).has(t)) overlap++; });
      if (overlap > 0) {
        convHits.push({ id: conv.id, text: text, source: conv.title || "", agent_id: conv.agent_id || "", score: overlap });
      }
    });
  });
  return { memory: hits, knowledge_base: [], conversation: convHits };
};
MockMeko.prototype.conversationCreate = function (title, sessionId, agentId) {
  var conv = { id: nextId("conv"), session_id: sessionId || "", title: title || "", agent_id: agentId || "", messages: [] };
  this.conversations.push(conv);
  return { ok: true, conversation: conv };
};
MockMeko.prototype.conversationAddMessage = function (convId, input, output, agentId) {
  for (var i = 0; i < this.conversations.length; i++) {
    if (this.conversations[i].id === convId) {
      this.conversations[i].messages.push({ input: input, output: output, agent_id: agentId || "" });
      return { ok: true, conversation: this.conversations[i] };
    }
  }
  return { ok: false, error: "conversation not found" };
};

/* -- Support agents (mirrors app/support_agent.py) -------------- */
function buildFact(ticket, resolution, agentId) {
  return ticket.customer + " — " + ticket.device + " — " + ticket.issue +
    "; fix: " + resolution + ". Source: " + ticket.id + ", " + agentId + ".";
}

function SupportAgent(agentId, client) {
  this.agentId = agentId;
  this.client = client;
  this.trace = [];
}
SupportAgent.prototype.resolveTicket = function (ticket, resolution) {
  this.trace = [];
  var fact = buildFact(ticket, resolution, this.agentId);
  var stored = this.client.memoryAdd(fact, ticket.id, this.agentId);
  this.trace.push({ tool: "memory_add", args: "source: " + ticket.id, result: "stored " + stored.memory.id });
  var created = this.client.conversationCreate(
    "Ticket " + ticket.id + ": " + ticket.summary, "ticket-" + ticket.id, this.agentId);
  var convId = created.conversation.id;
  this.trace.push({ tool: "conversation_create", args: "session_id: ticket-" + ticket.id, result: "created " + convId });
  this.client.conversationAddMessage(convId, ticket.summary, "Resolved: " + resolution, this.agentId);
  this.trace.push({ tool: "conversation_add_message", args: "conversation_id: " + convId, result: "saved 1 turn (user issue + resolution)" });
  return { memory: stored.memory, conversationId: convId, trace: this.trace.slice() };
};
SupportAgent.prototype.handleFollowup = function (customer, message, keyFacts) {
  this.trace = [];
  var query = customer + " " + message;
  var result = this.client.contextSearch(query);
  var hits = result.memory || [];
  this.trace.push({
    tool: "context_search", args: "query: " + query,
    result: hits.length + " memory hit(s)" +
      (hits.length ? ", top " + hits[0].id + " (score " + hits[0].score + ")" : "") +
      "; knowledge_base 0, conversation " + (result.conversation || []).length
  });
  if (!hits.length) {
    var facts = keyFacts || ["device model", "firmware version", "fix"];
    return { reply: "Thanks " + customer + " — could you tell me your " + facts.join(" and ") + " so I can help?",
      memoryUsed: null, reasked: facts, trace: this.trace.slice() };
  }
  var fact = hits[0].text;
  return {
    reply: "Hi " + customer + " — I can see from your earlier ticket that this is the known issue with your " +
      fact.split(" — ")[1] + ". From what we learned: " + fact + " Please try that again and let me know if it holds.",
    memoryUsed: hits[0], reasked: [], trace: this.trace.slice()
  };
};
SupportAgent.prototype.coldFollowup = function (customer, message, keyFacts) {
  var facts = keyFacts || ["device model", "firmware version", "fix"];
  this.trace = [{ tool: "(no memory call)", args: "reason: cold agent has no datapack", result: "must ask the customer" }];
  return {
    reply: "Hi " + customer + " — I don't have any record of a previous ticket. Could you tell me " +
      facts.map(function (f) { return "what is the " + f + "?"; }).join(" "),
    memoryUsed: null, reasked: facts, trace: this.trace.slice()
  };
};

/* -- Page state + rendering (browser only) ----------------------- */
if (typeof document !== "undefined") {
  var state = {
    client: new MockMeko(),
    selected: SEED.tickets[0],
    resolved: {},   /* ticket id -> stored memory */
    messages: [],   /* {who, text, memory?} */
    trace: [],
    coldAsked: null,
    recallAsked: null
  };

  function el(id) { return document.getElementById(id); }
  function esc(s) {
    return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  function renderTickets() {
    el("ticket-list").innerHTML = SEED.tickets.map(function (t) {
      var done = !!state.resolved[t.id];
      var sel = state.selected.id === t.id ? " selected" : "";
      return '<button class="ticket' + sel + '" data-id="' + t.id + '">' +
        '<span class="ticket-id">' + esc(t.id) + " · " + esc(t.channel) + '</span>' +
        '<span class="ticket-customer">' + esc(t.customer) + " — " + esc(t.device) + '</span>' +
        '<span class="ticket-summary">' + esc(t.summary) + '</span>' +
        '<span class="ticket-status ' + (done ? "done" : "open") + '">' + (done ? "✓ resolved · memory stored" : "○ not resolved yet") + '</span>' +
        "</button>";
    }).join("");
    Array.prototype.forEach.call(document.querySelectorAll(".ticket"), function (btn) {
      btn.addEventListener("click", function () {
        state.selected = SEED.tickets.filter(function (t) { return t.id === btn.getAttribute("data-id"); })[0];
        renderAll();
      });
    });
  }

  function renderChat() {
    var t = state.selected;
    var html = '<div class="msg customer"><span class="who">Customer · Day 1</span>' + esc(t.customer) + ': ' + esc(t.summary) + "</div>";
    state.messages.forEach(function (m) {
      html += '<div class="msg ' + m.who + '"><span class="who">' + esc(m.label) + "</span>" + esc(m.text) +
        (m.memory ? '<span class="provenance">↳ source memory ' + esc(m.memory.id) + " · " + esc(m.memory.source) + " · score " + esc(m.memory.score) + "</span>" : "") +
        "</div>";
    });
    el("chat").innerHTML = html;
    el("chat").scrollTop = el("chat").scrollHeight;
  }

  function renderTrace() {
    el("trace").innerHTML = state.trace.length ? state.trace.map(function (s) {
      return '<div class="trace-step"><code>' + esc(s.tool) + "</code>" +
        '<span class="trace-args">' + esc(s.args) + '</span>' +
        '<span class="trace-result">' + esc(s.result) + "</span></div>";
    }).join("") : '<p class="muted">No MCP calls yet. Run Agent A or Agent B to see the trace.</p>';
  }

  function renderMemory() {
    var mems = state.client.memories;
    el("memory-list").innerHTML = mems.length ? mems.map(function (m) {
      return '<div class="memory"><code>' + esc(m.id) + "</code>" +
        '<span class="memory-text">' + esc(m.text) + "</span>" +
        '<span class="memory-meta">source ' + esc(m.source) + " · stored by " + esc(m.agent_id) + "</span></div>";
    }).join("") : '<p class="muted">Datapack is empty. Resolve a ticket to store its first memory.</p>';
    el("datapack-count").textContent = mems.length + " memor" + (mems.length === 1 ? "y" : "ies");
  }

  function renderCompare() {
    var cold = state.coldAsked, recall = state.recallAsked;
    el("compare-cold").innerHTML = cold === null
      ? '<p class="muted">Press “Show cold agent” to see what happens with no shared memory.</p>'
      : "<p><strong>" + cold.length + " repeated question(s)</strong></p><p>" + esc(cold.join(" · ")) + "</p>";
    el("compare-recall").innerHTML = recall === null
      ? '<p class="muted">Press “Run Agent B” to see the recall answer.</p>'
      : "<p><strong>" + recall.length + " repeated question(s)</strong></p><p>" +
        (recall.length ? esc(recall.join(" · ")) : "Zero — answered from the shared memory.") + "</p>";
  }

  function renderAll() {
    renderTickets();
    renderChat();
    renderTrace();
    renderMemory();
    renderCompare();
    el("selected-title").textContent = state.selected.id + " — " + state.selected.customer + " · " + state.selected.device + " " + state.selected.firmware;
  }

  function runAgentA() {
    var t = state.selected;
    var agentA = new SupportAgent("agent-a", state.client);
    var stored = agentA.resolveTicket(t, t.resolution);
    state.resolved[t.id] = stored.memory;
    state.trace = stored.trace;
    state.messages.push({ who: "agent", label: "Agent A · Day 1 — resolved", text: "Resolved: " + t.resolution + ". The durable fact is now in the shared datapack." });
    renderAll();
  }

  function runAgentB() {
    var t = state.selected;
    if (!state.resolved[t.id]) { runAgentA(); }
    var agentB = new SupportAgent("agent-b", state.client);
    state.messages.push({ who: "customer", label: "Customer · Day 2 — follow-up", text: t.followup });
    var result = agentB.handleFollowup(t.customer, t.followup, t.keyFacts);
    state.trace = result.trace;
    state.recallAsked = result.reasked;
    state.messages.push({ who: "agent", label: "Agent B · Day 2 — recalled, new session", text: result.reply, memory: result.memoryUsed });
    renderAll();
  }

  function showCold() {
    var t = state.selected;
    var agent = new SupportAgent("agent-b", state.client);
    var cold = agent.coldFollowup(t.customer, t.followup, t.keyFacts);
    state.coldAsked = cold.reasked;
    state.messages.push({ who: "cold", label: "Cold agent · no shared memory", text: cold.reply });
    renderAll();
  }

  function runFullStory() {
    resetAll();
    runAgentA();
    runAgentB();
  }

  function resetAll() {
    state.client = new MockMeko();
    state.resolved = {};
    state.messages = [];
    state.trace = [];
    state.coldAsked = null;
    state.recallAsked = null;
    renderAll();
  }

  document.addEventListener("DOMContentLoaded", function () {
    el("btn-a").addEventListener("click", runAgentA);
    el("btn-b").addEventListener("click", runAgentB);
    el("btn-full").addEventListener("click", runFullStory);
    el("btn-cold").addEventListener("click", showCold);
    el("btn-reset").addEventListener("click", resetAll);
    renderAll();
  });
}

/* Node smoke-test entry point (tests/ui_smoke.js requires this file). */
if (typeof module !== "undefined" && module.exports) {
  module.exports = { SEED: SEED, MockMeko: MockMeko, SupportAgent: SupportAgent, tokens: tokens, searchMemories: searchMemories, buildFact: buildFact };
}
