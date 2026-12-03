/* Shared by every app page: helpers, the sidebar shell, the live price ticker and toasts. */
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const inr = (n) => (n == null || Number.isNaN(n) ? "—" : "₹" + Math.round(n).toLocaleString("en-IN"));
const num = (n) => (n == null ? "—" : Math.round(n).toLocaleString("en-IN"));
const short = (m) => String(m || "").split("/").pop();
const timeOf = (iso) => (iso ? new Date(iso).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" }) : "");
const mediaUrl = (file) => (file ? `/media/${encodeURIComponent(String(file).split(/[\\/]/).pop())}` : "");
const form = (obj) => { const f = new FormData(); Object.entries(obj).forEach(([k, v]) => f.append(k, v)); return f; };

const STATUS = {
  new: "New", ready: "Ready for approval", question: "Asks a question", hold: "Held by a rule", error: "Error",
  approved: "Approved", rejected: "Rejected", info: "Info", running: "Working…",
};
const CHANNEL = { text: "Text message", voice: "Voice note", photo: "Photo", csv: "Bank export" };
const CHANNEL_ICON = { text: "💬", voice: "🎙️", photo: "📷", csv: "📊" };
const INTENT = {
  payout_query: "Farmer asks about payment", price_query: "Farmer asks about price or sale", arrival: "Arrival notice",
  weighbridge_slip: "Weighbridge slip", sale_note: "Sale note", payment_export: "Buyer payments (bank export)", other: "Unclear",
};
const LANG = { mr: "Marathi", hi: "Hindi", hinglish: "Hinglish", en: "English" };

const badge = (status) => `<span class="badge b-${esc(status)}">${esc(STATUS[status] || status)}</span>`;
const modelTag = (m) => (m ? `<span class="model">${esc(short(m))}</span>` : "");

async function api(path, opts = {}) {
  const res = await fetch(path, opts);
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.detail || res.statusText);
  return body;
}

function toast(text, ms = 2800) {
  let t = $("#toast");
  if (!t) { t = document.createElement("div"); t.id = "toast"; t.className = "toast"; document.body.append(t); }
  t.textContent = text;
  t.classList.add("show");
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => t.classList.remove("show"), ms);
}

const NAV = [
  ["workspace", "/app", "📥", "Workspace"],
  ["approvals", "/approvals", "✅", "Approvals"],
  ["ledger", "/ledger", "📒", "Ledger"],
  ["prices", "/prices", "📈", "Market prices"],
  ["activity", "/activity", "🕘", "Activity"],
];

function renderShell(active, { title, sub, actions = "" }) {
  const shell = document.createElement("div");
  shell.className = "shell";
  shell.innerHTML = `
    <aside class="sidebar">
      <a class="logo-row" href="/"><span class="logo">हि</span><span><div class="logo-name">Hisaab AI</div><div class="logo-tag">Settled right.</div></span></a>
      <nav class="nav">
        <div class="nav-label">Agent desk</div>
        ${NAV.map(([key, href, ico, label]) => `<a href="${href}" class="${key === active ? "active" : ""}"><span class="ico">${ico}</span>${label}${key === "approvals" ? '<span class="count hidden" id="navCount"></span>' : ""}</a>`).join("")}
      </nav>
      <div class="side-foot">
        <div class="agent-card"><b id="agentName">Patil &amp; Sons</b><span id="agentMarket">APMC Shirur</span></div>
        <button class="btn btn-sm" id="warmBtn" title="Start idle SIE models before a demo">⚡ Warm up models</button>
        <button class="btn btn-sm" id="resetBtn">↺ Reset demo data</button>
      </div>
    </aside>
    <div class="page">
      <header class="page-head"><div><h1>${title}</h1><div class="sub">${sub}</div></div><div class="page-actions">${actions}</div></header>
      <div class="ticker" id="ticker"><span class="live">Live</span><span class="muted">Loading today's Agmarknet prices…</span></div>
      <main id="main"></main>
    </div>`;
  document.body.prepend(shell);
  $("#warmBtn").addEventListener("click", warmUp);
  $("#resetBtn").addEventListener("click", async () => {
    if (!confirm("Reset the demo ledger, inbox and cases to the starting state?")) return;
    await api("/api/reset", { method: "POST" });
    toast("Demo data reset");
    setTimeout(() => location.reload(), 500);
  });
  loadTicker();
  return $("#main");
}

function updateShell(state) {
  const n = state.queue.length;
  const c = $("#navCount");
  if (c) { c.textContent = n; c.classList.toggle("hidden", !n); }
  if (state.agent) { $("#agentName").textContent = state.agent.name; $("#agentMarket").textContent = `${state.agent.market}, ${state.agent.state}`; }
}

async function loadTicker() {
  const parts = [];
  for (const c of ["Onion", "Potato", "Tomato", "Garlic", "Soyabean"]) {
    try {
      const r = await api(`/api/prices/${c}`);
      if (r.available) parts.push(`<span>${c} <b>${inr(r.median_modal)}</b>/q</span>`);
    } catch { /* ticker is optional */ }
  }
  $("#ticker").innerHTML = `<span class="live">Live</span><span class="muted">Agmarknet · Maharashtra · median modal price</span>${parts.join("") || '<span class="muted">unavailable right now</span>'}`;
}

async function warmUp() {
  await api("/api/warmup", { method: "POST" });
  toast("Warming up SIE models in the background…");
  const poll = setInterval(async () => {
    const s = await api("/api/warmup");
    if (!s.running) { clearInterval(poll); toast(`Ready: ${s.done.map(short).join(", ")}`, 5000); }
  }, 3000);
}
