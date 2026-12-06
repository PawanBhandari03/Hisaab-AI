const main = renderShell("workspace", {
  title: "Workspace",
  sub: "Every incoming message, read and settled by the agent, step by step.",
  actions: `<button class="btn btn-secondary" id="newBtn">${icon("plus")}New message</button><button class="btn btn-primary" id="runAllBtn">${icon("play")}Process inbox</button>`,
});
main.innerHTML = `<div class="workspace">
  <section class="card inbox">
    <div class="inbox-head"><h3>Inbox</h3><span class="muted" id="inboxCount"></span></div>
    <div class="filters" id="filters"></div>
    <div class="msgs" id="msgs"></div>
  </section>
  <section id="detail"></section>
</div>`;

let state = null;
let selected = location.hash.slice(1) || null;
let filter = "all";
const running = new Set();
const FILTERS = [["all", "All"], ["new", "New"], ["ready", "Ready"], ["question", "Questions"], ["hold", "Held"], ["approved", "Approved"]];

function statusOf(m) { return running.has(m.id) ? "running" : m.case_status; }

function previewOf(m) {
  if (m.channel === "voice") return "Voice note" + (m.text ? ` · ${m.text}` : "");
  if (m.channel === "photo") return "Photo" + (m.text ? ` · ${m.text}` : "");
  if (m.channel === "csv") return `Bank export · ${String(m.file).split(/[\\/]/).pop()}`;
  return m.text;
}

function renderInbox() {
  $("#inboxCount").textContent = `${state.messages.length} messages`;
  $("#filters").innerHTML = FILTERS.map(([k, label]) => {
    const n = k === "all" ? state.messages.length : state.messages.filter((m) => m.case_status === k).length;
    return `<button class="filter ${filter === k ? "active" : ""}" data-f="${k}">${label} · ${n}</button>`;
  }).join("");
  $$("#filters .filter").forEach((b) => b.addEventListener("click", () => { filter = b.dataset.f; renderInbox(); }));
  const list = state.messages.filter((m) => filter === "all" || m.case_status === filter);
  $("#msgs").innerHTML = list.map((m) => `
    <div class="msg ${selected === m.id ? "active" : ""}" data-id="${esc(m.id)}">
      <div class="msg-top"><span class="avatar c${tone(m.from_name)}">${initials(m.from_name)}<span class="ch">${CHANNEL_ICON[m.channel] || ""}</span></span>
        <div class="msg-who"><div class="msg-from">${esc(m.from_name)}</div><div class="msg-meta">${esc(m.id)} · ${CHANNEL[m.channel]} · ${timeOf(m.sent_at)}</div></div>
        ${statusOf(m) === "new" ? '<span class="dot-new" title="New"></span>' : ""}</div>
      <div class="msg-preview dev">${esc(previewOf(m))}</div>
      ${statusOf(m) === "new" ? "" : `<div class="msg-status">${badge(statusOf(m))}</div>`}
    </div>`).join("") || `<div class="empty-state"><div>No messages here.</div></div>`;
  $$("#msgs .msg").forEach((el) => el.addEventListener("click", () => select(el.dataset.id)));
}

function originalBlock(m) {
  const media = m.channel === "photo" && /\.pdf$/i.test(m.file) ? `<div class="chip">${icon("csv")}&nbsp;${esc(String(m.file).split(/[\\/]/).pop())} (PDF)</div>`
    : m.channel === "photo" ? `<img class="media" src="${mediaUrl(m.file)}" alt="attachment">`
    : m.channel === "voice" ? `<audio controls src="${mediaUrl(m.file)}"></audio>`
    : m.channel === "csv" ? `<div class="chip">${icon("csv")}&nbsp;${esc(String(m.file).split(/[\\/]/).pop())}</div>` : "";
  return `${m.text ? `<div class="bubble in dev">${esc(m.text)}</div>` : ""}${media}`;
}

function renderNew(m) {
  $("#detail").innerHTML = `<div class="case"><div class="card">
    <div class="case-top"><div><h2>${esc(m.from_name)}</h2><div class="meta">${CHANNEL_ICON[m.channel]} ${CHANNEL[m.channel]} · ${esc(m.id)} · received ${timeOf(m.sent_at)}</div></div>
      <div class="case-actions"><button class="btn btn-primary" id="processBtn">${icon("play")}Process with Hisaab AI</button></div></div>
    <div class="original">${originalBlock(m)}${m.note ? `<div class="note">What this demo case shows: ${esc(m.note)}</div>` : ""}</div>
  </div>
  <div class="card case-empty"><div class="big">${icon("inbox")}</div><h3>Not processed yet</h3>
    <p>The agent will read this ${CHANNEL[m.channel].toLowerCase()}, understand it, match it to the books, check the rules and draft a reply.<br>Nothing changes in the books until you approve it.</p></div></div>`;
  $("#processBtn").addEventListener("click", () => processMsg(m.id));
}

const AW = [["Read", "whisper · LightOnOCR"], ["Understand", "GLiNER2.5-Decide · gliner2"], ["Match to the books", "Qwen3-Reranker · bge-m3"],
  ["Check the rules", "plain Python"], ["Settle the payout", "deterministic code"], ["Reply and guard", "madlad400 · Qwen3Guard"]];
const MIN_WORK_MS = 3600;
let awTimer = null;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function renderWorking(m) {
  clearInterval(awTimer);
  $("#detail").innerHTML = `<div class="card agentwork">
    <div class="aw-head"><div class="spinner"></div><div><h3>Hisaab AI is working on ${esc(m.id)}</h3><p>${esc(m.from_name)} · idle SIE models can take up to a minute to start.</p></div></div>
    <div class="aw-steps">${AW.map(([t, mdl], i) => `<div class="aw-step"><span class="n">${i + 1}</span><b>${t}</b><span class="mdl">${mdl}</span></div>`).join("")}</div></div>`;
  let i = 0;
  const tick = () => {
    $$(".aw-step").forEach((el, k) => {
      el.classList.toggle("done", k < i); el.classList.toggle("active", k === i);
      if (k < i) el.querySelector(".n").innerHTML = icon("check");
    });
    if (i < AW.length - 1) i++;
  };
  tick(); awTimer = setInterval(tick, Math.round(MIN_WORK_MS / AW.length));
}

function tstep(n, title, right, body) {
  return `<div class="tstep"><div class="tdot">${n}</div><div class="card tcard">
    <div class="card-head"><h3>${title}</h3><div class="right">${right || ""}</div></div>
    <div class="card-body">${body}</div></div></div>`;
}

const DECISION_ICON = { ready: icon("check"), question: icon("question"), hold: icon("hold"), error: icon("alert"), info: icon("info") };

function farmerLabel(id) {
  const f = state.farmers[id];
  return f ? `${f.name} · ${f.name_local} · s/o ${f.father_name} · ${f.village}` : id;
}

function renderCase(c) {
  const m = state.messages.find((x) => x.id === c.message_id) || {};
  const d = c.decision;
  const done = c.approval.state !== "pending";
  const canApprove = !done && (d.status === "ready" || (d.status === "question" && c.reply && !c.changes.length));
  let actions = "";
  if (canApprove) {
    const label = d.status === "question" ? "Send the question" : d.action === "payout" ? "Approve payout & send" : "Approve";
    actions = `<button class="btn btn-primary" id="approveBtn">${icon("check")}${label}</button><button class="btn btn-danger" id="rejectBtn">Reject</button>`;
  }
  if (!done) actions += `<button class="btn btn-secondary" id="rerunBtn">${icon("rerun")}Re-run</button>`;
  else actions += badge(c.approval.state);

  const steps = [];
  let n = 0;
  steps.push(tstep(++n, "Read the message", `${modelTag(c.read.by)}<span>${esc(LANG[c.language] || c.language)} detected</span>`,
    `<div class="readtext dev">${esc(c.read.text || "(nothing could be read)")}</div>${c.read.caption ? `<div class="note">Caption: ${esc(c.read.caption)}</div>` : ""}`));

  const probs = Object.entries(c.intent.probabilities || {}).sort((a, b) => b[1] - a[1]);
  const fields = Object.entries(c.fields || {});
  steps.push(tstep(++n, "Understand it", `<span>intent by</span>${esc(c.intent.by || "").split(" → ").map(modelTag).join(" → ")}`, `
    <div><span class="chip">${esc(INTENT[c.intent.label] || c.intent.label)}</span></div>
    ${probs.length > 1 ? `<div style="display:grid;gap:8px">${probs.map(([k, v], i) => `<div class="prob ${i === 0 ? "top" : ""}"><span>${esc(INTENT[k] || k)}</span><div class="bar"><span style="width:${(v * 100).toFixed(0)}%"></span></div><span class="mono">${(v * 100).toFixed(0)}%</span></div>`).join("")}</div>` : ""}
    ${fields.length ? `<div class="card" style="overflow:hidden"><table class="table"><tr><th>Field</th><th>Value, as written</th><th>Read by</th></tr>${fields.map(([k, v]) => `<tr><td>${esc(k.replace(/_/g, " "))}</td><td class="dev"><b>${esc(v.value)}</b></td><td>${modelTag(v.by)}</td></tr>`).join("")}</table></div>` : ""}
    ${(c.dropped || []).length ? `<div class="note">Not trusted (not found in the message): ${c.dropped.map(esc).join(" · ")}</div>` : ""}`));

  const fm = c.matches.farmer;
  let mb = "";
  if (fm) {
    mb += `<div class="kv"><span class="k">Farmer</span><span class="v">${fm.farmer_id ? esc(farmerLabel(fm.farmer_id)) : "Not decided"}</span><span>${fm.status === "matched" ? '<span class="badge b-ready">Matched</span>' : `<span class="badge b-question">${esc(fm.status.replace("_", " "))}</span>`}</span></div><div class="note">${esc(fm.method)}</div>`;
    if ((fm.candidates || []).length) {
      mb += `<div class="cands">${fm.candidates.map((cd) => `<div class="cand ${cd.farmer_id === fm.farmer_id ? "win" : ""}">
        <div class="cand-top"><span class="dev">${esc(cd.label)}</span>${!done && fm.status === "question" ? `<button class="btn btn-sm btn-primary" data-choose="${esc(cd.farmer_id)}">This farmer</button>` : ""}</div>
        <div class="prob"><span class="mono">${esc(cd.farmer_id)} · reranker</span><div class="bar"><span style="width:${(cd.score * 100).toFixed(1)}%"></span></div><span class="mono">${cd.score.toFixed(3)}</span></div>
        <div class="ev">${cd.evidence.map((e) => `<span>${esc(e)}</span>`).join("")}</div></div>`).join("")}</div>`;
    }
  }
  for (const [label, key] of [["Buyer", "buyer"], ["Lot", "lot"], ["Crop", "commodity"]]) {
    const hit = c.matches[key];
    if (!hit) continue;
    const val = key === "buyer" ? (hit.buyer_id ? state.buyers[hit.buyer_id]?.name : "Not found") : key === "lot" ? hit.lot_id : (hit.code ? state.commodities?.[hit.code]?.name || hit.code : "Not found");
    mb += `<div class="kv"><span class="k">${label}</span><span class="v">${esc(val)}</span><span class="mono">${hit.confidence != null ? (hit.confidence * 100).toFixed(0) + "%" : ""}</span></div><div class="note">${esc(hit.method)}</div>`;
  }
  if (mb) steps.push(tstep(++n, "Match to the books", `${modelTag("Qwen3-Reranker-4B")}${modelTag("bge-m3")}`, mb));

  if (c.payments) {
    steps.push(tstep(++n, "Match bank credits to buyers and bills", modelTag("Qwen3-Reranker-4B"), `<div class="card" style="overflow:hidden"><table class="table">
      <tr><th>Narration</th><th class="num">Amount</th><th>Result</th></tr>
      ${c.payments.map((p) => `<tr><td class="mono">${esc(p.row.narration)}</td><td class="num">${inr(p.row.amount)}</td><td>${p.status === "matched" ? '<span class="badge b-ready">Matched</span>' : '<span class="badge b-question">Needs the agent</span>'} <span class="muted">${esc(p.detail)}</span></td></tr>`).join("")}</table></div>`));
  }

  if ((c.checks || []).length) {
    const ref = c.price_reference;
    steps.push(tstep(++n, "Check the rules", "<span>plain Python · no model decides money</span>", `
      <div class="checks">${c.checks.map((k) => `<div class="check ${k.passed ? "pass" : "fail"}"><span class="ic">${icon(k.passed ? "check" : "alert")}</span><div><div class="rule">${esc(k.rule)}</div><div class="detail">${esc(k.detail)}</div></div></div>`).join("")}</div>
      ${ref && ref.available ? `<div class="note">Live Agmarknet · ${esc(ref.commodity)} · ${esc(ref.date)} · ${esc(ref.source)} · <a href="/prices">see all markets →</a></div>
        <div class="price-chips">${ref.markets.slice(0, 8).map((x) => `<span>${esc(x.market)} <b>${inr(x.modal)}</b></span>`).join("")}</div>` : ""}`));
  }

  if (c.patti) {
    const p = c.patti;
    steps.push(tstep(++n, d.status === "hold" ? "Payout slip (preview only, held)" : "Farmer payout slip (patti)", `<span>${esc(p.lot_id)}</span>`, `
      <div class="slipcard"><div class="sl-top"><span>Patti · payout slip</span><span>${esc(p.lot_id)}</span></div>
        ${p.lines.map((l) => `<div class="sl-row ${l.amount < 0 ? "neg" : ""}"><span>${esc(l.label)}</span><span>${l.amount < 0 ? "− " : ""}${inr(Math.abs(l.amount))}</span></div>`).join("")}
        <div class="sl-net"><span>Net payable to ${esc(state.farmers[p.farmer_id]?.name || "")}</span><b>${inr(p.net_payable)}</b></div></div>
      ${p.advance_left ? `<div class="note">Advance still outstanding after this payout: ${inr(p.advance_left)}</div>` : ""}`));
  }

  if (c.reply) {
    const r = c.reply;
    const g = r.guard;
    steps.push(tstep(++n, `Reply in ${esc(r.language_name)}`, `<span>to ${esc(r.to)}</span>`, `
      <div class="reply dev" lang="${esc(r.language)}">${esc(r.text)}</div>
      ${r.language !== "en" ? `<div class="reply-en">English: ${esc(r.english)}</div>` : ""}
      <div class="check ${g.passed ? "pass" : "fail"}"><span class="ic">${icon(g.verdict === "Safe" ? "shield" : "alert")}</span><div><div class="rule">Guard verdict: ${esc(g.verdict)} ${modelTag(g.by)}</div>
        <div class="detail">${g.verdict === "Safe" ? "Checked before sending." : g.passed ? "Flagged for the approver to read carefully." : "Blocked: this reply will not be sent."}${r.money ? " It mentions money, so it is sent only after a person approves." : ""} Written by: ${esc(r.method)}.</div></div></div>
      ${(r.attempts || []).length ? `<details class="fold" ${r.attempts.some((a) => !a.accepted) ? "open" : ""}><summary>Translation attempts and the agent's own checks (${r.attempts.length})</summary><div class="attempts">
        ${r.attempts.map((a) => `<div class="attempt ${a.accepted ? "" : "rejected"}"><div>${modelTag(a.model)} ${a.accepted ? `<span class="ok">${icon("check")} accepted</span>` : `<span class="why">${icon("x")} rejected: ${esc(a.problems.join("; "))}</span>`}</div><div class="txt dev">${esc(a.text)}</div></div>`).join("")}</div></details>` : ""}`));
  }

  const trace = c.trace || [];
  const secs = trace.reduce((s, t) => s + (t.secs || 0), 0);
  const json = { case: c.id, message: c.message_id, decision: d, fields: Object.fromEntries(Object.entries(c.fields || {}).map(([k, v]) => [k, v.value])), matches: c.matches, checks: c.checks, patti: c.patti, ledger_changes: c.changes, reply: c.reply && { to: c.reply.to, language: c.reply.language, text: c.reply.text, guard: c.reply.guard.verdict }, approval: c.approval };

  $("#detail").innerHTML = `<div class="case">
    <div class="card"><div class="case-top"><div><h2>${esc(m.from_name || c.message_id)}</h2>
      <div class="meta">${CHANNEL_ICON[c.channel]} ${CHANNEL[c.channel]} · ${esc(c.id)} · processed in ${esc(c.secs)}s · ${trace.length} SIE calls</div></div>
      <div class="case-actions">${actions}</div></div>
      <div class="original">${originalBlock(m)}</div></div>
    <div class="decision ${esc(d.status)}"><div class="icon">${DECISION_ICON[d.status] || DECISION_ICON.info}</div><div>
      <div class="label">${esc(STATUS[d.status] || d.status)}</div><div class="summary">${esc(d.summary)}</div>
      ${d.reasons.length ? `<ul>${d.reasons.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}
      ${c.approval.done ? `<div class="note" style="margin-top:8px">Done: ${c.approval.done.map(esc).join(" · ")}</div>` : ""}</div></div>
    <div class="timeline">${steps.join("")}</div>
    <details class="fold"><summary>SIE model calls · ${trace.length} calls · ${secs.toFixed(1)}s of model time</summary><div class="trace">
      ${trace.map((t) => `<div class="trace-row"><span>${modelTag(t.model)} <span class="muted">${esc(t.purpose)}</span>${t.error ? ` <span class="why">${icon("alert")} ${esc(t.error)}</span>` : ""}</span><span class="mono">${t.cached ? "cached" : (t.secs ?? 0).toFixed(2) + "s"}</span></div>`).join("")}</div></details>
    <details class="fold"><summary>Structured JSON output</summary><pre>${esc(JSON.stringify(json, null, 2))}</pre></details>
  </div>`;
  $("#approveBtn")?.addEventListener("click", () => decide(c.id, "approve"));
  $("#rejectBtn")?.addEventListener("click", () => decide(c.id, "reject"));
  $("#rerunBtn")?.addEventListener("click", () => processMsg(c.message_id));
  $$("[data-choose]").forEach((b) => b.addEventListener("click", () => choose(c.id, b.dataset.choose)));
}

async function refresh() { state = await api("/api/state"); updateShell(state); renderInbox(); }

async function select(id) {
  clearInterval(awTimer);
  selected = id;
  history.replaceState(null, "", `#${id}`);
  renderInbox();
  const m = state.messages.find((x) => x.id === id);
  if (!m) return;
  if (running.has(id)) return renderWorking(m);
  if (m.case_id) {
    try { renderCase(await api(`/api/cases/${m.case_id}`)); }
    catch { await refresh(); renderNew(state.messages.find((x) => x.id === id) || m); } // the books were reset elsewhere
  } else renderNew(m);
}

async function processMsg(id) {
  running.add(id); renderInbox();
  if (selected === id) renderWorking(state.messages.find((x) => x.id === id));
  try {
    const [c] = await Promise.all([api(`/api/messages/${id}/process`, { method: "POST" }), selected === id ? sleep(MIN_WORK_MS) : null]);
    toast(`${id}: ${STATUS[c.decision.status]}`);
  } catch (e) { toast(`${id} failed: ${e.message}`, 5000); }
  running.delete(id);
  await refresh();
  if (selected === id) await select(id);
}

async function decide(caseId, what) {
  try {
    let note = "";
    if (what === "reject") { note = await askText("Reject this case", "Why are you rejecting it? (optional)", "Reason", "Reject"); if (note === null) return; }
    const body = what === "reject" ? form({ note }) : form({ by: "agent" });
    await api(`/api/cases/${caseId}/${what}`, { method: "POST", body });
    toast(what === "approve" ? "Approved: books updated and reply sent" : "Rejected");
  } catch (e) { toast(e.message, 5000); }
  await refresh(); await select(selected);
}

async function choose(caseId, farmerId) {
  const id = caseId.replace(/^C-/, "");
  running.add(id); renderInbox(); renderWorking(state.messages.find((x) => x.id === id));
  try { await api(`/api/cases/${caseId}/resolve`, { method: "POST", body: form({ farmer_id: farmerId }) }); toast("Re-run with the farmer you chose"); }
  catch (e) { toast(e.message, 5000); }
  running.delete(id); await refresh(); await select(id);
}

async function runAll() {
  const btn = $("#runAllBtn"); btn.disabled = true;
  for (const m of state.messages) {
    if (m.case_status !== "new") continue;
    await select(m.id);
    await processMsg(m.id);
  }
  btn.disabled = false;
  toast("Inbox processed. Review the Approvals page.");
}

async function openComposer() {
  await demoReady;
  const bg = document.createElement("div");
  bg.className = "modal-bg";
  bg.innerHTML = `<div class="modal"><div class="card-head"><h3>Try your own message</h3><button class="btn btn-ghost btn-sm" data-close>${icon("x")}</button></div>
    <form id="composer">
      <p class="muted" style="margin:0 0 14px;font-size:13.5px">Paste a WhatsApp message in Hindi, Marathi, Hinglish or English, or attach a voice note, a photo or PDF of a slip, or a bank CSV. Use the farmers already in the <a href="/ledger">Ledger</a>, or add your own there first.${DEMO_INFO.demo && DEMO_INFO.passcode ? ` <b>Judges: the demo passcode is <code>${esc(DEMO_INFO.passcode)}</code></b> (already applied for you).` : ""}</p>
      <div class="grid-2"><div class="field"><label>Sender name</label><input name="from_name" placeholder="e.g. Ganesh Pawar"></div>
      <div class="field"><label>Phone (optional)</label><input name="from_phone" placeholder="+91 …"></div></div>
      <div class="field"><label>Message</label><textarea name="text" rows="3" placeholder="Hindi, Marathi, Hinglish or English…"></textarea></div>
      <label class="drop"><input type="file" name="file" accept="audio/*,image/*,.csv,.pdf,application/pdf">${icon("clip")}<span id="dropLabel">Attach a voice note, a photo, a PDF or a bank CSV (optional)</span></label>
      <div class="modal-foot"><button type="button" class="btn btn-secondary" data-close>Cancel</button><button class="btn btn-primary" type="submit">Send to inbox</button></div>
    </form></div>`;
  document.body.append(bg);
  const close = () => bg.remove();
  $$("[data-close]", bg).forEach((b) => b.addEventListener("click", close));
  bg.addEventListener("click", (e) => { if (e.target === bg) close(); });
  $("input[type=file]", bg).addEventListener("change", (e) => { $("#dropLabel").textContent = e.target.files[0] ? e.target.files[0].name : "Attach a voice note, a photo, a PDF or a bank CSV (optional)"; });
  $("#composer").addEventListener("submit", async (e) => {
    e.preventDefault();
    const f = new FormData(e.target);
    if (!f.get("file")?.name) f.delete("file");
    try {
      const m = await api("/api/messages", { method: "POST", body: f });
      close(); await refresh(); await select(m.id); toast(`Received ${m.id}`);
    } catch (err) { toast(err.message, 5000); }
  });
}

$("#runAllBtn").addEventListener("click", runAll);
$("#newBtn").addEventListener("click", openComposer);
refresh().then(async () => {
  await select(selected && state.messages.some((m) => m.id === selected) ? selected : state.messages[0]?.id);
  // First visit with an untouched inbox: let the agent process two cases so the desk is never empty.
  if (!sessionStorage.getItem("hisaab_welcomed") && state.messages.every((m) => m.case_status === "new")) {
    sessionStorage.setItem("hisaab_welcomed", "1");
    for (const id of ["M-01", "M-03"]) {
      if (!state.messages.some((m) => m.id === id)) continue;
      await select(id); await processMsg(id);
    }
    if (selected === "M-03") await select("M-01");
  }
});
