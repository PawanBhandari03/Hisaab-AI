const $ = (s, el = document) => el.querySelector(s);
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const inr = (n) => (n == null ? "—" : "₹" + Math.round(n).toLocaleString("en-IN"));
const short = (m) => String(m || "").split("/").pop();

let state = null;
let selected = null;
let currentCase = null;
let tab = "queue";
const running = new Set();

const STATUS_LABEL = {
  new: "New", ready: "Ready for approval", question: "Asks a question", hold: "Held by a rule",
  error: "Error", approved: "Approved", rejected: "Rejected", info: "Info", running: "Working…",
};
const CHANNEL = { text: "💬 Text", voice: "🎙️ Voice note", photo: "📷 Photo", csv: "📊 Bank export" };
const INTENT = {
  payout_query: "Farmer asks about payment", price_query: "Farmer asks about price / sale",
  arrival: "Arrival notice", weighbridge_slip: "Weighbridge slip", sale_note: "Sale note",
  payment_export: "Buyer payments (bank export)", other: "Unclear",
};
const LANG = { mr: "Marathi", hi: "Hindi", hinglish: "Hinglish", en: "English" };

function toast(text, ms = 2600) {
  const t = $("#toast");
  t.textContent = text;
  t.classList.add("show");
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => t.classList.remove("show"), ms);
}

async function api(path, opts = {}) {
  const res = await fetch(path, opts);
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.detail || res.statusText);
  return body;
}
const form = (obj) => { const f = new FormData(); Object.entries(obj).forEach(([k, v]) => f.append(k, v)); return f; };

function badge(status) {
  const s = running.has(status) ? "running" : status;
  return `<span class="badge b-${esc(s)}">${s === "running" ? '<span class="spinner"></span>' : ""}${esc(STATUS_LABEL[s] || s)}</span>`;
}

function timeOf(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  return d.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });
}

function mediaUrl(file) { return file ? `/media/${encodeURIComponent(file.split(/[\\/]/).pop())}` : ""; }

/* ---------- inbox ---------- */
function renderInbox() {
  const box = $("#messages");
  box.innerHTML = state.messages.map((m) => {
    const st = running.has(m.id) ? "running" : m.case_status;
    let body = "";
    if (m.text) body += `<div class="bubble dev">${esc(m.text)}</div>`;
    if (m.channel === "photo") body += `<img class="msg-thumb" src="${mediaUrl(m.file)}" alt="photo">`;
    if (m.channel === "voice") body += `<audio controls preload="none" src="${mediaUrl(m.file)}" style="width:100%;margin-top:6px"></audio>`;
    if (m.channel === "csv") body += `<div class="bubble">📊 ${esc(m.file.split(/[\\/]/).pop())}</div>`;
    return `<div class="msg ${selected === m.id ? "active" : ""}" data-id="${esc(m.id)}">
      <div class="msg-top"><span class="msg-from">${esc(m.from_name)}</span><span class="msg-time">${timeOf(m.sent_at)}</span></div>
      <div class="msg-body">${body}</div>
      <div class="msg-foot"><span class="chan">${CHANNEL[m.channel] || esc(m.channel)} · ${esc(m.id)}</span>${badge(st)}</div>
    </div>`;
  }).join("");
  box.querySelectorAll(".msg").forEach((el) => el.addEventListener("click", () => select(el.dataset.id)));
}

/* ---------- case view ---------- */
function step(n, title, sub, body) {
  return `<div class="step"><div class="step-head"><span class="step-num">${n}</span><span class="step-title">${title}</span><span class="step-sub">${sub || ""}</span></div><div class="step-body">${body}</div></div>`;
}

function modelTag(m) { return m ? `<span class="model">${esc(short(m))}</span>` : ""; }

function renderEmptyCase(m) {
  const media = m.channel === "photo" ? `<img class="media" src="${mediaUrl(m.file)}">`
    : m.channel === "voice" ? `<audio controls src="${mediaUrl(m.file)}"></audio>` : "";
  $("#case").innerHTML = `
    <div class="case-head"><div><h2>${esc(m.from_name)}</h2><div class="meta">${CHANNEL[m.channel]} · ${esc(m.id)} · ${timeOf(m.sent_at)}</div></div>
      <div class="case-actions"><button class="btn green" id="processBtn">▶ Process with Hisaab AI</button></div></div>
    <div class="case-body">
      ${m.text ? `<div class="reply-box dev" style="background:#fff;border:1px solid var(--line)">${esc(m.text)}</div>` : ""}
      ${media}
      ${m.note ? `<div class="reply-en">Demo note: ${esc(m.note)}</div>` : ""}
    </div>`;
  $("#processBtn").addEventListener("click", () => processMsg(m.id));
}

function renderWorking(m) {
  $("#case").innerHTML = `<div class="working"><span class="spinner"></span>
    <div><b>Working on ${esc(m.id)}…</b></div>
    <div>Reading → understanding → matching → checking rules → drafting the reply.<br>
    A model that has been idle can take up to a minute to start on SIE Serverless.</div></div>`;
}

function renderCase(c) {
  currentCase = c;
  const m = state.messages.find((x) => x.id === c.message_id) || {};
  const d = c.decision;
  const approved = c.approval.state !== "pending";
  const canApprove = !approved && (d.status === "ready" || (d.status === "question" && c.reply && !c.changes.length));
  const fm = c.matches.farmer;

  let actions = "";
  if (canApprove) {
    const label = d.status === "question" ? "Send the question" : c.decision.action === "payout" ? "Approve payout & send" : "Approve";
    actions += `<button class="btn green" id="approveBtn">✓ ${label}</button><button class="btn light" id="rejectBtn">Reject</button>`;
  }
  if (!approved) actions += `<button class="btn light" id="reprocessBtn">↻ Re-run</button>`;
  if (approved) actions += `<span class="badge b-${esc(c.approval.state)}">${esc(STATUS_LABEL[c.approval.state])} · ${timeOf(c.approval.at)}</span>`;

  /* 1 read */
  const media = c.channel === "photo" ? `<img class="media" src="${mediaUrl(m.file)}">`
    : c.channel === "voice" ? `<audio controls src="${mediaUrl(m.file)}"></audio>` : "";
  const read = step(1, "Read", `${modelTag(c.read.by)} · ${esc(LANG[c.language] || c.language)} detected`, `
    ${media}
    <div class="readtext dev">${esc(c.read.text || "(nothing read)")}</div>
    ${c.read.caption ? `<div class="reply-en">Caption: ${esc(c.read.caption)}</div>` : ""}`);

  /* 2 understand */
  const probs = Object.entries(c.intent.probabilities || {}).sort((a, b) => b[1] - a[1]);
  const fields = Object.entries(c.fields || {});
  const understand = step(2, "Understand", `intent by ${esc(c.intent.by || "")}`, `
    <div><b>${esc(INTENT[c.intent.label] || c.intent.label)}</b></div>
    ${probs.length > 1 ? probs.map(([k, v], i) => `<div class="prob ${i === 0 ? "top" : ""}"><span>${esc(INTENT[k] || k)}</span><div class="bar"><span style="width:${(v * 100).toFixed(0)}%"></span></div><span class="mono">${(v * 100).toFixed(0)}%</span></div>`).join("") : ""}
    ${fields.length ? `<table><tr><th>Field</th><th>Value (as written)</th><th>Read by</th></tr>${fields.map(([k, v]) => `<tr><td>${esc(k.replace(/_/g, " "))}</td><td class="dev"><b>${esc(v.value)}</b></td><td>${modelTag(v.by)}</td></tr>`).join("")}</table>` : ""}
    ${(c.dropped || []).length ? `<div class="reply-en">Dropped (not found in the message, so not trusted):<br>${c.dropped.map(esc).join("<br>")}</div>` : ""}`);

  /* 3 match */
  let matchBody = "";
  if (fm) {
    const cands = fm.candidates || [];
    matchBody += `<div class="kv"><span class="k">Farmer</span><span class="v">${fm.farmer_id ? esc(farmerName(fm.farmer_id)) : "—"}</span><span>${badge(fm.status === "matched" ? "ready" : "question").replace(/Ready for approval|Asks a question/, fm.status === "matched" ? "matched" : esc(fm.status))}</span></div>
      <div class="reply-en">${esc(fm.method)}</div>`;
    if (cands.length) {
      matchBody += cands.map((cd) => `<div class="cand ${cd.farmer_id === fm.farmer_id ? "win" : ""}">
        <div class="cand-top"><span class="dev">${esc(cd.label)}</span>
        ${!approved && fm.status === "question" ? `<button class="btn small green" data-choose="${esc(cd.farmer_id)}">This one</button>` : ""}</div>
        <div class="prob"><span class="mono">${esc(cd.farmer_id)}</span><div class="bar"><span style="width:${(cd.score * 100).toFixed(1)}%"></span></div><span class="mono">${cd.score.toFixed(3)}</span></div>
        <div class="ev">${cd.evidence.map((e) => `<span>${esc(e)}</span>`).join("")}</div></div>`).join("");
    }
  }
  for (const [label, key] of [["Buyer", "buyer"], ["Lot", "lot"], ["Crop", "commodity"]]) {
    const hit = c.matches[key];
    if (!hit) continue;
    const val = key === "buyer" ? (hit.buyer_id ? state.buyers[hit.buyer_id]?.name : "—") : key === "lot" ? hit.lot_id : (hit.code || "—");
    matchBody += `<div class="kv"><span class="k">${label}</span><span class="v">${esc(val)}</span><span class="mono">${hit.confidence != null ? (hit.confidence * 100).toFixed(0) + "%" : ""}</span></div><div class="reply-en">${esc(hit.method)}</div>`;
  }
  const match = matchBody ? step(3, "Match to the books", `${modelTag("Qwen3-Reranker-4B")} ${modelTag("bge-m3")}`, matchBody) : "";

  /* 4 checks */
  let checks = "";
  if ((c.checks || []).length || c.price_reference) {
    const ref = c.price_reference;
    const priceStrip = ref && ref.available ? `<div class="reply-en">Live Agmarknet · ${esc(ref.commodity)} · ${esc(ref.date)} · ${esc(ref.source)}${ref.fetched_at ? " · fetched " + esc(timeOf(ref.fetched_at)) : ""}</div>
      <div class="price-strip">${ref.markets.slice(0, 8).map((x) => `<span class="price-chip">${esc(x.market)} <b>${inr(x.modal)}</b></span>`).join("")}</div>` : "";
    checks = step(4, "Check the rules", "plain Python · no model decides money", `
      ${(c.checks || []).map((k) => `<div class="check ${k.passed ? "pass" : "fail"}"><span class="icon">${k.passed ? "✅" : "⛔"}</span><div><div class="rule">${esc(k.rule)}</div><div class="detail">${esc(k.detail)}</div></div></div>`).join("")}
      ${priceStrip}`);
  }

  /* payments */
  let payments = "";
  if (c.payments) {
    payments = step(4, "Match bank credits to buyers and bills", `${modelTag("Qwen3-Reranker-4B")}`, `<table>
      <tr><th>Narration</th><th class="num">Amount</th><th>Result</th></tr>
      ${c.payments.map((p) => `<tr><td class="mono">${esc(p.row.narration)}</td><td class="num">${inr(p.row.amount)}</td><td>${p.status === "matched" ? "✅" : "❓"} ${esc(p.detail)}</td></tr>`).join("")}</table>`);
  }

  /* 5 patti */
  let patti = "";
  if (c.patti) {
    const p = c.patti;
    patti = step(5, d.status === "hold" ? "Payout slip (preview, not payable while held)" : "Farmer payout slip (patti)", `${esc(p.lot_id)} · ${esc(farmerName(p.farmer_id))}`, `
      <table>${p.lines.map((l) => `<tr><td>${esc(l.label)}</td><td class="num">${l.amount < 0 ? "−" : ""}${inr(Math.abs(l.amount))}</td></tr>`).join("")}
      <tr class="total"><td>Net payable to farmer</td><td class="num">${inr(p.net_payable)}</td></tr></table>
      ${p.advance_left ? `<div class="reply-en">Advance still outstanding after this: ${inr(p.advance_left)}</div>` : ""}`);
  }

  /* 6 reply */
  let reply = "";
  if (c.reply) {
    const r = c.reply;
    const g = r.guard;
    reply = step(6, `Reply in ${esc(r.language_name)}`, `to ${esc(r.to)} · ${esc(r.method)}`, `
      <div class="reply-box dev" lang="${esc(r.language)}">${esc(r.text)}</div>
      ${r.language !== "en" ? `<div class="reply-en">English: ${esc(r.english)}</div>` : ""}
      <div class="check ${g.passed ? "pass" : "fail"}"><span class="icon">${g.verdict === "Safe" ? "🛡️" : "⚠️"}</span><div><div class="rule">Guard: ${esc(g.verdict)} ${modelTag(g.by)}</div><div class="detail">${g.verdict === "Safe" ? "Checked before sending." : g.passed ? "Flagged for the approver to read carefully." : "Blocked: this reply will not be sent."}${r.money ? " Mentions money, so it is only sent after approval." : ""}</div></div></div>
      ${(r.attempts || []).length ? `<details ${r.attempts.some((a) => !a.accepted) ? "open" : ""}><summary>Translation attempts and checks (${r.attempts.length})</summary><div style="padding:8px;display:grid;gap:6px">
        ${r.attempts.map((a) => `<div class="attempt ${a.accepted ? "" : "rejected"}"><div>${modelTag(a.model)} ${a.accepted ? '<span class="ok">✓ accepted</span>' : `<span class="why">✗ ${esc(a.problems.join("; "))}</span>`}</div><div class="txt dev">${esc(a.text)}</div></div>`).join("")}
      </div></details>` : ""}`);
  }

  /* trace + json */
  const trace = (c.trace || []);
  const secs = trace.reduce((s, t) => s + (t.secs || 0), 0);
  const traceBlock = `<details><summary>SIE model calls (${trace.length}) · ${secs.toFixed(1)}s of model time</summary><div style="padding:8px 12px" class="trace">
    ${trace.map((t) => `<div class="trace-row"><span>${modelTag(t.model)} ${esc(t.purpose)}</span><span class="mono">${t.cached ? "cached" : (t.secs ?? 0).toFixed(2) + "s"}</span><span class="mono">${t.error ? "⚠️ " + esc(t.error) : ""}</span></div>`).join("")}</div></details>`;
  const json = { case: c.id, message: c.message_id, decision: c.decision, fields: Object.fromEntries(Object.entries(c.fields || {}).map(([k, v]) => [k, v.value])), matches: c.matches, checks: c.checks, patti: c.patti, ledger_changes: c.changes, reply: c.reply && { to: c.reply.to, language: c.reply.language, text: c.reply.text, guard: c.reply.guard.verdict }, approval: c.approval };
  const jsonBlock = `<details><summary>Structured JSON output</summary><pre>${esc(JSON.stringify(json, null, 2))}</pre></details>`;

  const done = c.approval.done ? `<div class="reply-en">Done: ${c.approval.done.map(esc).join(" · ")}</div>` : "";
  $("#case").innerHTML = `
    <div class="case-head"><div><h2>${esc(m.from_name || c.message_id)}</h2>
      <div class="meta">${CHANNEL[c.channel]} · ${esc(c.id)} · processed in ${esc(c.secs)}s</div></div>
      <div class="case-actions">${actions}</div></div>
    <div class="case-body">
      <div class="decision ${esc(d.status)}"><span class="label">${esc(STATUS_LABEL[d.status] || d.status)}</span>
        <span class="summary">${esc(d.summary)}</span>
        ${d.reasons.length ? `<ul>${d.reasons.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}${done}</div>
      <div class="steps">${read}${understand}${match}${checks}${payments}${patti}${reply}</div>
      ${traceBlock}${jsonBlock}
    </div>`;
  $("#approveBtn")?.addEventListener("click", () => decide(c.id, "approve"));
  $("#rejectBtn")?.addEventListener("click", () => decide(c.id, "reject"));
  $("#reprocessBtn")?.addEventListener("click", () => processMsg(c.message_id));
  document.querySelectorAll("[data-choose]").forEach((b) => b.addEventListener("click", () => choose(c.id, b.dataset.choose)));
}

function farmerName(id) {
  const f = state.farmers[id];
  return f ? `${f.name} (${f.name_local}), s/o ${f.father_name}, ${f.village}` : id;
}

/* ---------- side panel ---------- */
function renderSide() {
  $("#queueCount").textContent = state.queue.length;
  const body = $("#tabBody");
  if (tab === "queue") {
    body.innerHTML = state.queue.length ? state.queue.map((q) => `<div class="card"><div class="t">${esc(q.summary)}</div>
      <div class="s">${esc(q.id)} · ${esc(q.action.replace(/_/g, " "))} ${q.money ? '<span class="money-flag">· moves money</span>' : ""}</div>
      <div class="acts"><button class="btn small green" data-approve="${esc(q.id)}">Approve</button><button class="btn small light" data-open="${esc(q.id)}">Open</button></div></div>`).join("")
      : `<div class="card"><div class="s">Nothing waiting. Process a message from the inbox: anything that moves money or changes the books lands here for a person to approve.</div></div>`;
  } else if (tab === "lots") {
    body.innerHTML = `<table><tr><th>Lot</th><th>Farmer</th><th>Crop</th><th class="num">kg</th><th class="num">₹/q</th><th>Status</th></tr>
      ${Object.values(state.lots).map((l) => `<tr><td class="mono">${esc(l.lot_id)}</td><td>${esc(state.farmers[l.farmer_id]?.name)}</td><td>${esc(l.commodity.toLowerCase())} · ${l.bags}b</td><td class="num">${l.net_kg ? Math.round(l.net_kg).toLocaleString("en-IN") : "—"}</td><td class="num">${l.rate_per_quintal ? Math.round(l.rate_per_quintal).toLocaleString("en-IN") : "—"}</td><td>${esc(l.status)}</td></tr>`).join("")}</table>`;
  } else if (tab === "parties") {
    body.innerHTML = `<div class="s" style="font-weight:700">Farmers</div><table><tr><th>ID</th><th>Name</th><th>Village</th><th class="num">Advance</th></tr>
      ${Object.values(state.farmers).map((f) => `<tr><td class="mono">${esc(f.farmer_id)}</td><td class="dev">${esc(f.name)}<br><span class="s">${esc(f.name_local)} · s/o ${esc(f.father_name)}</span></td><td>${esc(f.village)}</td><td class="num">${inr(f.advance_outstanding)}</td></tr>`).join("")}</table>
      <div class="s" style="font-weight:700;margin-top:8px">Buyers</div><table><tr><th>Buyer</th><th class="num">Owes</th><th class="num">Limit</th></tr>
      ${Object.values(state.buyers).map((b) => `<tr><td>${esc(b.name)}</td><td class="num">${inr(b.outstanding)}</td><td class="num">${inr(b.credit_limit)}</td></tr>`).join("")}</table>`;
  } else if (tab === "outbox") {
    body.innerHTML = state.outbox.length ? state.outbox.map((o) => `<div class="card"><div class="s">To ${esc(o.to)} · ${esc(LANG[o.language] || o.language)} · ${timeOf(o.at)}</div><div class="reply-box dev" style="font-size:13.5px">${esc(o.text)}</div></div>`).join("")
      : `<div class="card"><div class="s">No messages sent yet. Replies are only sent when a person approves the case.</div></div>`;
  } else {
    body.innerHTML = state.audit.map((a) => `<div class="logline"><span class="who">${esc(a.actor)}</span> ${esc(a.action)} <span class="when">${timeOf(a.at)}</span><div>${esc(a.detail)}</div></div>`).join("") || `<div class="s">Empty.</div>`;
  }
  body.querySelectorAll("[data-approve]").forEach((b) => b.addEventListener("click", () => decide(b.dataset.approve, "approve")));
  body.querySelectorAll("[data-open]").forEach((b) => b.addEventListener("click", () => select(b.dataset.open.replace(/^C-/, ""))));
}

function renderStats() {
  const cases = state.messages.filter((m) => m.case_status !== "new");
  const count = (s) => state.messages.filter((m) => m.case_status === s).length;
  $("#stats").innerHTML = [
    [state.messages.length, "messages in the inbox"],
    [cases.length, "processed by the agent"],
    [count("approved"), "approved by a person"],
    [count("question"), "questions instead of guesses"],
    [count("hold"), "held by a rule"],
    [state.outbox.length, "replies sent"],
  ].map(([v, k]) => `<div class="stat"><div class="v">${v}</div><div class="k">${k}</div></div>`).join("");
  $("#agent").textContent = `${state.agent.name} · ${state.agent.market}`;
}

function renderAll() { renderInbox(); renderSide(); renderStats(); }

/* ---------- actions ---------- */
async function refresh() { state = await api("/api/state"); renderAll(); }

async function select(id) {
  selected = id;
  renderInbox();
  const m = state.messages.find((x) => x.id === id);
  if (!m) return;
  if (running.has(id)) return renderWorking(m);
  if (m.case_id) renderCase(await api(`/api/cases/${m.case_id}`));
  else renderEmptyCase(m);
}

async function processMsg(id) {
  running.add(id);
  renderInbox();
  if (selected === id) renderWorking(state.messages.find((x) => x.id === id));
  try {
    const c = await api(`/api/messages/${id}/process`, { method: "POST" });
    toast(`${id}: ${STATUS_LABEL[c.decision.status]}`);
  } catch (e) { toast(`${id} failed: ${e.message}`, 5000); }
  running.delete(id);
  await refresh();
  if (selected === id) await select(id);
}

async function decide(caseId, what) {
  try {
    const body = what === "reject" ? form({ note: prompt("Why reject? (optional)") || "" }) : form({ by: "agent" });
    await api(`/api/cases/${caseId}/${what}`, { method: "POST", body });
    toast(what === "approve" ? "Approved: books updated, reply sent" : "Rejected");
  } catch (e) { toast(e.message, 5000); }
  await refresh();
  if (selected) await select(selected);
}

async function choose(caseId, farmerId) {
  const id = caseId.replace(/^C-/, "");
  running.add(id); renderInbox(); renderWorking(state.messages.find((x) => x.id === id));
  try { await api(`/api/cases/${caseId}/resolve`, { method: "POST", body: form({ farmer_id: farmerId }) }); }
  catch (e) { toast(e.message, 5000); }
  running.delete(id);
  await refresh(); await select(id);
}

async function runAll() {
  const btn = $("#runAllBtn"); btn.disabled = true;
  for (const m of state.messages) {
    if (m.case_status !== "new") continue;
    selected = m.id;
    await processMsg(m.id);
  }
  btn.disabled = false;
  toast("Inbox processed. Review the approvals queue.");
}

async function loadTicker() {
  const parts = [];
  for (const c of ["Onion", "Potato", "Tomato"]) {
    try {
      const r = await api(`/api/prices/${c}`);
      if (r.available) parts.push(`${c} <b>${inr(r.median_modal)}/q</b> median of ${r.markets.length} markets`);
    } catch { /* ticker is optional */ }
  }
  $("#ticker").innerHTML = parts.length ? `📈 Live Agmarknet, Maharashtra · ${parts.join(" · ")}` : "Live prices unavailable right now";
}

$("#runAllBtn").addEventListener("click", runAll);
$("#resetBtn").addEventListener("click", async () => {
  if (!confirm("Reset the demo books and inbox?")) return;
  state = await api("/api/reset", { method: "POST" }); selected = null;
  $("#case").innerHTML = `<div class="empty"><div class="empty-icon">📥</div><h3>Demo reset</h3><p>Pick a message from the inbox.</p></div>`;
  await refresh(); toast("Demo reset");
});
$("#warmBtn").addEventListener("click", async () => {
  await api("/api/warmup", { method: "POST" });
  toast("Warming up SIE models in the background…");
  const poll = setInterval(async () => {
    const s = await api("/api/warmup");
    if (!s.running) { clearInterval(poll); toast(`Warm: ${s.done.map(short).join(", ")}`, 5000); }
  }, 3000);
});
$("#heroClose").addEventListener("click", () => $("#hero").classList.add("hidden"));
document.querySelectorAll(".tab").forEach((t) => t.addEventListener("click", () => {
  document.querySelectorAll(".tab").forEach((x) => x.classList.toggle("active", x === t));
  tab = t.dataset.tab; renderSide();
}));
$("#composer input[type=file]").addEventListener("change", (e) => {
  $("#fileName").textContent = e.target.files[0] ? `📎 ${e.target.files[0].name}` : "📎 Attach voice / photo / CSV";
});
$("#composer").addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = new FormData(e.target);
  if (!f.get("file")?.name) f.delete("file");
  try {
    const m = await api("/api/messages", { method: "POST", body: f });
    e.target.reset(); $("#fileName").textContent = "📎 Attach voice / photo / CSV";
    await refresh(); await select(m.id); toast(`Received ${m.id}`);
  } catch (err) { toast(err.message, 5000); }
});

refresh().then(() => { if (state.messages[0]) select(state.messages[0].id); });
loadTicker();
