const main = renderShell("approvals", {
  title: "Approvals",
  sub: "Nothing touches the books or reaches a farmer until a person approves it here.",
  actions: `<a class="btn btn-secondary" href="/app">Open workspace</a>`,
});
main.className = "page-body";

const ACTION = {
  payout: "Pay the farmer", record_weight: "Record the weight", record_sale: "Record the sale",
  register_arrival: "Register the arrival", apply_payments: "Apply buyer payments", reply_only: "Send the reply", ask_sender: "Ask the sender a question",
};

function amountOf(c) {
  if (c.patti) return [inr(c.patti.net_payable), c.decision.status === "hold" ? "would be payable · held" : "net payable"];
  const pay = (c.changes || []).filter((x) => x.op === "apply_payment").reduce((s, x) => s + x.amount, 0);
  if (pay) return [inr(pay), "to apply"];
  const sale = (c.changes || []).find((x) => x.op === "record_sale");
  if (sale) return [inr(sale.amount), "sale value"];
  const weight = (c.changes || []).find((x) => x.op === "record_weight");
  if (weight) return [`${num(weight.net_kg)} kg`, "net weight"];
  return null;
}

function qcard(c, m, { actions = true } = {}) {
  const amt = amountOf(c);
  const money = (c.reply && c.reply.money) || c.patti;
  return `<div class="card qcard">
    <div>
      <div class="qmeta">${badge(c.approval.state !== "pending" ? c.approval.state : c.decision.status)}<span class="chip">${CHANNEL_ICON[c.channel]} ${esc(m?.from_name || "")}</span><span class="mono muted">${esc(c.id)}</span>${money ? '<span class="money">₹ money</span>' : ""}</div>
      <h3 style="margin-top:12px">${esc(c.decision.status === "hold" ? "Held: a rule needs your decision" : ACTION[c.decision.action] || "Needs a look")}</h3>
      <div class="muted" style="margin-top:4px">${esc(c.decision.summary)}</div>
      ${c.decision.reasons.length ? `<ul style="margin:8px 0 0;padding-left:18px;color:var(--ink-2)">${c.decision.reasons.map((r) => `<li>${esc(r)}</li>`).join("")}</ul>` : ""}
      ${c.reply ? `<div class="qreply"><div class="dev" lang="${esc(c.reply.language)}">${esc(c.reply.text)}</div>${c.reply.language !== "en" ? `<div class="muted" style="margin-top:6px;font-size:12.5px">English: ${esc(c.reply.english)}</div>` : ""}</div>` : ""}
    </div>
    <div class="qamount">
      ${amt ? `<div class="v">${amt[0]}</div><div class="k">${amt[1]}</div>` : ""}
      <div class="qacts">${actions ? `<a class="btn btn-sm btn-ghost" href="/app#${esc(c.message_id)}">Details</a><button class="btn btn-sm btn-danger" data-reject="${esc(c.id)}">Reject</button><button class="btn btn-sm btn-primary" data-approve="${esc(c.id)}">${icon("check")}Approve</button>`
        : `<a class="btn btn-sm btn-secondary" href="/app#${esc(c.message_id)}">Open case</a>`}</div>
    </div></div>`;
}

async function load() {
  const state = await api("/api/state");
  updateShell(state);
  const withCase = state.messages.filter((m) => m.case_id);
  const cases = await Promise.all(withCase.map((m) => api(`/api/cases/${m.case_id}`)));
  const byMsg = Object.fromEntries(state.messages.map((m) => [m.id, m]));
  const pending = cases.filter((c) => c.approval.state === "pending" && c.decision.status === "ready");
  const attention = cases.filter((c) => c.approval.state === "pending" && ["question", "hold", "error"].includes(c.decision.status));
  const decided = cases.filter((c) => c.approval.state !== "pending");
  const payable = pending.reduce((s, c) => s + (c.patti?.net_payable || 0), 0);

  main.innerHTML = `
    <div class="kpis">
      <div class="card kpi green"><div class="ki">${icon("approve")}</div><div class="k">Waiting for approval</div><div class="v">${pending.length}</div><div class="d">ready, checked by the agent</div></div>
      <div class="card kpi gold"><div class="ki">${icon("rupee")}</div><div class="k">Farmer payouts waiting</div><div class="v">${inr(payable)}</div><div class="d">net, after deductions</div></div>
      <div class="card kpi rose"><div class="ki">${icon("question")}</div><div class="k">Need a person</div><div class="v">${attention.length}</div><div class="d">questions and held cases</div></div>
      <div class="card kpi blue"><div class="ki">${icon("clock")}</div><div class="k">Decided today</div><div class="v">${decided.length}</div><div class="d">approved or rejected</div></div>
    </div>
    <section class="queue">
      <h2 style="font-size:16px">Ready to approve</h2>
      ${pending.map((c) => qcard(c, byMsg[c.message_id])).join("") || `<div class="card empty-state"><div class="big">${icon("approve")}</div><div>Nothing waiting. Process messages in the <a href="/app">Workspace</a>.</div></div>`}
    </section>
    ${attention.length ? `<section class="queue"><h2 style="font-size:16px">Needs a person to look</h2>${attention.map((c) => qcard(c, byMsg[c.message_id], { actions: false })).join("")}</section>` : ""}
    ${decided.length ? `<section class="queue"><h2 style="font-size:16px">Decided</h2>${decided.map((c) => qcard(c, byMsg[c.message_id], { actions: false })).join("")}</section>` : ""}`;

  $$("[data-approve]").forEach((b) => b.addEventListener("click", async () => {
    b.disabled = true;
    try { await api(`/api/cases/${b.dataset.approve}/approve`, { method: "POST", body: form({ by: "agent" }) }); toast("Approved: books updated and reply sent"); }
    catch (e) { toast(e.message, 5000); }
    load();
  }));
  $$("[data-reject]").forEach((b) => b.addEventListener("click", async () => {
    const note = await askText("Reject this case", "Why are you rejecting it? (optional)", "Reason", "Reject");
    if (note === null) return;
    try { await api(`/api/cases/${b.dataset.reject}/reject`, { method: "POST", body: form({ note }) }); toast("Rejected"); }
    catch (e) { toast(e.message, 5000); }
    load();
  }));
}
load();
