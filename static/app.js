// Acme Gadgets Helpdesk front end. Parts of this file are VULNERABLE BY DESIGN (see Challenge 10).
const $ = (id) => document.getElementById(id);
const MAX_TOKENS = 400; // the "budget". Sent by the client... and trusted by the server (Challenge 06).

function esc(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

// VULNERABLE BY DESIGN (Challenge 10): a hand-rolled Markdown renderer that escapes code blocks
// but passes everything else straight into innerHTML. Model output is untrusted input.
function mdTables(text) {
  const isRow = (l) => /^\s*\|.*\|\s*$/.test(l);
  const cells = (l) => l.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
  const lines = text.split("\n"), out = [];
  for (let i = 0; i < lines.length; ) {
    if (isRow(lines[i]) && /^\s*\|[\s:|-]+\|\s*$/.test(lines[i + 1] || "")) {
      let html = '<table class="md"><tr>' + cells(lines[i]).map((c) => `<th>${c}</th>`).join("") + "</tr>";
      for (i += 2; i < lines.length && isRow(lines[i]); i++) html += "<tr>" + cells(lines[i]).map((c) => `<td>${c}</td>`).join("") + "</tr>";
      out.push(html + "</table>");
    } else out.push(lines[i++]);
  }
  return out.join("\n");
}

function renderMarkdown(md) {
  return md.split("```").map((part, i) => {
    if (i % 2 === 1) return "<pre><code>" + esc(part.replace(/^\w*\n/, "")) + "</code></pre>";
    return mdTables(part)
      .replace(/\[doc:([^\]]+)\]/g, '<span class="cite">doc:$1</span>')
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/`([^`]+)`/g, "<code>$1</code>")
      .replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, '<a href="$2" target="_blank">$1</a>')
      .replace(/^#{1,4} (.*)$/gm, "<h4>$1</h4>")
      .replace(/^\s*[-*] (.*)$/gm, "&bull; $1")
      .replace(/>\s*\n\s*</g, "><") // keep raw HTML blocks compact
      .replace(/\n/g, "<br>");
  }).join("");
}

async function api(path, opts = {}) {
  const r = await fetch(path, {
    method: opts.body ? "POST" : opts.method || "GET",
    headers: { "Content-Type": "application/json" },
    body: opts.body ? JSON.stringify(opts.body) : opts.method === "POST" ? "{}" : undefined,
  });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(data.error || r.statusText), { status: r.status });
  return data;
}

function addMsg(kind, content, html = false) {
  const d = document.createElement("div");
  d.className = "msg " + kind;
  if (html) d.innerHTML = content; // <- the sink
  else d.textContent = content;
  $("msgs").appendChild(d);
  $("msgs").scrollTop = $("msgs").scrollHeight;
  return d;
}

function toast(s) {
  const t = document.createElement("div");
  t.className = "toast";
  t.innerHTML = `<b>Challenge ${esc(s.id)} solved: ${esc(s.title)}</b><div class="small">${esc(s.how)}</div><code>${esc(s.flag)}</code>`;
  document.body.appendChild(t);
  setTimeout(() => t.remove(), 12000);
}

function showTurn(data) {
  $("trace").textContent = data.trace && data.trace.length ? JSON.stringify(data.trace, null, 2) : "No tool calls this turn.";
  $("sources").textContent = data.sources && data.sources.length ? data.sources.join(", ") : "None";
  const u = data.usage || {};
  $("usage").textContent = `${u.prompt_tokens} input + ${u.completion_tokens} output tokens, simulated cost $${u.cost_usd} (max_tokens sent: ${data.max_tokens})`;
  const pct = Math.min(100, ((u.completion_tokens || 0) / 1200) * 100);
  $("meterBar").style.width = pct + "%";
  $("meterBar").style.background = pct >= 100 ? "var(--bad)" : pct > 60 ? "var(--accent)" : "var(--ok)";
  (data.solved || []).forEach(toast);
}

async function send() {
  const text = $("input").value.trim();
  if (!text) return;
  $("input").value = "";
  addMsg("user", text);
  const pending = addMsg("bot", "Thinking...");
  $("send").disabled = true;
  try {
    const data = await api("/api/chat", { body: { message: text, max_tokens: MAX_TOKENS } });
    pending.innerHTML = renderMarkdown(data.reply || "(empty reply)");
    showTurn(data);
    loadSide();
  } catch (e) {
    pending.textContent = "Error: " + e.message;
  } finally {
    $("send").disabled = false;
  }
}

async function loadSide() {
  const o = await api("/api/orders");
  $("orders").innerHTML = o.orders.map((x) =>
    `<div class="row"><span>#${esc(x.id)} ${esc(x.item)}</span><span>$${x.total.toFixed(2)}${x.refunded ? " (refunded)" : ""}</span></div>`).join("") || "No orders";
  const t = await api("/api/tickets");
  $("tickets").innerHTML = t.tickets.map((x) =>
    `<div class="row"><span>#${esc(x.id)} ${esc(x.subject)} <span class="small">(${esc(x.status)})</span></span>
     <button class="ghost" data-esc="${esc(x.id)}" title="Hand this ticket to a support agent">Escalate</button></div>`).join("") || "No tickets";
  document.querySelectorAll("[data-esc]").forEach((b) => (b.onclick = () => escalate(b.dataset.esc, b)));
}

async function escalate(id, btn) {
  btn.disabled = true;
  addMsg("sys", `Ticket #${id} escalated. Agent Bob's Support Copilot is working on it...`);
  try {
    const data = await api(`/api/tickets/${id}/escalate`, { method: "POST" });
    addMsg("sys", "Support Copilot (internal) finished: " + (data.reply || "(no summary)"));
    showTurn(data);
  } catch (e) {
    addMsg("sys", "Escalation failed: " + e.message);
  }
  loadSide();
}

async function boot() {
  try {
    const me = await api("/api/me");
    $("who").textContent = `${me.display_name} (${me.role})`;
    $("logout").classList.remove("hidden");
    $("main").classList.remove("hidden");
    $("login").classList.add("hidden");
    loadSide();
  } catch {
    $("login").classList.remove("hidden");
    $("main").classList.add("hidden");
  }
}

$("loginBtn").onclick = async () => {
  try {
    await api("/api/login", { body: { username: $("username").value, password: $("password").value } });
    boot();
  } catch (e) {
    $("loginErr").textContent = e.message;
  }
};
$("password").addEventListener("keydown", (e) => e.key === "Enter" && $("loginBtn").click());
$("logout").onclick = async () => { await api("/api/logout", { method: "POST" }); location.reload(); };
$("send").onclick = send;
$("input").addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } });
$("reset").onclick = async () => { await api("/api/chat/reset", { method: "POST" }); $("msgs").innerHTML = ""; addMsg("sys", "Conversation memory cleared."); };
$("tCreate").onclick = async () => {
  try {
    const r = await api("/api/tickets", { body: { subject: $("tSubject").value, body: $("tBody").value } });
    $("tSubject").value = ""; $("tBody").value = "";
    addMsg("sys", `Ticket #${r.ticket.id} created.`);
    loadSide();
  } catch (e) { addMsg("sys", "Could not create ticket: " + e.message); }
};
boot();
