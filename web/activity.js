const main = renderShell("activity", {
  title: "Activity",
  sub: "What was sent to farmers and buyers, and a full audit trail of who did what.",
});
main.className = "page-body";

function day(iso) { return iso ? new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "short" }) : ""; }

async function load() {
  const s = await api("/api/state");
  updateShell(s);
  main.innerHTML = `<div class="cols-2">
    <section class="card"><div class="card-head"><h3>Sent on WhatsApp</h3><span class="muted">${s.outbox.length} replies</span></div>
      ${s.outbox.map((o) => `<div class="outmsg">
        <div style="display:flex;justify-content:space-between;gap:12px"><b>To ${esc(o.to)}</b><span class="muted mono">${day(o.at)} ${timeOf(o.at)} · ${esc(o.case)}</span></div>
        <div class="bubble dev" lang="${esc(o.language)}">${esc(o.text)}</div></div>`).join("")
        || `<div class="empty-state"><div class="big">${icon("send")}</div><div>Nothing sent yet. Replies go out only after you approve a case.</div></div>`}
    </section>
    <section class="card"><div class="card-head"><h3>Audit log</h3><span class="muted">${s.audit.length} events</span></div>
      <div class="log">${s.audit.map((a) => `<div class="logline"><span class="when">${timeOf(a.at)}</span>
        <div><span class="who actor-${esc(a.actor)}">${esc(a.actor)}</span> · ${esc(a.action)}${a.case ? ` <a class="mono" href="/app#${esc(a.case.replace(/^C-/, ""))}">${esc(a.case)}</a>` : ""}
        <div class="muted">${esc(a.detail)}</div></div></div>`).join("")
        || `<div class="empty-state"><div class="big">${icon("clock")}</div><div>No activity yet.</div></div>`}</div>
    </section></div>`;
}
load();
