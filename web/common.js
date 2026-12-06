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

/* One consistent line-icon set (Lucide-style, 24px grid, 1.75 stroke). */
const ICONS = {
  user: '<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
  inbox: '<polyline points="22 12 16 12 14 15 10 15 8 12 2 12"/><path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/>',
  approve: '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/>',
  book: '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/>',
  trend: '<polyline points="22 7 13.5 15.5 8.5 10.5 2 17"/><polyline points="16 7 22 7 22 13"/>',
  clock: '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
  zap: '<polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>',
  reset: '<polyline points="1 4 1 10 7 10"/><path d="M3.51 15a9 9 0 1 0 2.13-9.36L1 10"/>',
  rerun: '<polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/>',
  plus: '<line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>',
  play: '<polygon points="6 4 19 12 6 20 6 4"/>',
  text: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
  voice: '<path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" y1="19" x2="12" y2="22"/>',
  photo: '<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.09-3.09a2 2 0 0 0-2.82 0L6 21"/>',
  csv: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="8" y1="13" x2="16" y2="13"/><line x1="8" y1="17" x2="16" y2="17"/>',
  check: '<polyline points="20 6 9 17 4 12"/>',
  x: '<line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>',
  question: '<circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/><line x1="12" y1="17" x2="12.01" y2="17"/>',
  hold: '<polygon points="7.86 2 16.14 2 22 7.86 22 16.14 16.14 22 7.86 22 2 16.14 2 7.86 7.86 2"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/>',
  alert: '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>',
  info: '<circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/>',
  shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/>',
  arrow: '<line x1="5" y1="12" x2="19" y2="12"/><polyline points="12 5 19 12 12 19"/>',
  users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
  usercheck: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><polyline points="16 11 18 13 22 9"/>',
  language: '<path d="m5 8 6 6"/><path d="m4 14 6-6 2-3"/><path d="M2 5h12"/><path d="M7 2h1"/><path d="m22 22-5-10-5 10"/><path d="M14 18h6"/>',
  rupee: '<path d="M6 3h12"/><path d="M6 8h12"/><path d="m6 13 8.5 8"/><path d="M6 13h3"/><path d="M9 13c6.667 0 6.667-10 0-10"/>',
  lock: '<rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
  send: '<line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/>',
  clip: '<path d="m21.44 11.05-9.19 9.19a6 6 0 0 1-8.49-8.49l8.57-8.57A4 4 0 1 1 18 8.84l-8.59 8.57a2 2 0 0 1-2.83-2.83l8.49-8.48"/>',
  scale: '<path d="m16 16 3-8 3 8c-.87.65-1.92 1-3 1s-2.13-.35-3-1Z"/><path d="m2 16 3-8 3 8c-.87.65-1.92 1-3 1s-2.13-.35-3-1Z"/><path d="M7 21h10"/><path d="M12 3v18"/><path d="M3 7h2c2 0 5-1 7-2 2 1 5 2 7 2h2"/>',
  layers: '<polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/>',
  search: '<circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>',
  file: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/>',
  calc: '<rect x="4" y="2" width="16" height="20" rx="2"/><line x1="8" y1="6" x2="16" y2="6"/><line x1="16" y1="14" x2="16" y2="18"/><path d="M16 10h.01M12 10h.01M8 10h.01M12 14h.01M8 14h.01M12 18h.01M8 18h.01"/>',
  link: '<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>',
  empty: '<path d="M3 3h18v18H3z" opacity=".0"/><path d="M8 12h8"/><circle cx="12" cy="12" r="10"/>',
};
const icon = (name, cls = "") => `<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[name] || ICONS.info}</svg>`;
function hydrateIcons(root = document) { $$("[data-icon]", root).forEach((el) => { el.outerHTML = icon(el.dataset.icon, el.className); }); }
const tone = (s) => [...String(s || "")].reduce((a, c) => a + c.charCodeAt(0), 0) % 5;
const initials = (name) => /^\+?[\d\s-]+$/.test(String(name || "").trim()) ? icon("user") : String(name || "?").split(/\s+/).filter((w) => /^[\p{L}]/u.test(w)).slice(0, 2).map((w) => w[0]).join("").toUpperCase();

const STATUS = {
  new: "New", ready: "Ready for approval", question: "Asks a question", hold: "Held by a rule", error: "Error",
  approved: "Approved", rejected: "Rejected", info: "Info", running: "Working…",
};
const CHANNEL = { text: "Text message", voice: "Voice note", photo: "Photo", csv: "Bank export" };
const CHANNEL_ICON = { text: icon("text"), voice: icon("voice"), photo: icon("photo"), csv: icon("csv") };
const INTENT = {
  payout_query: "Farmer asks about payment", price_query: "Farmer asks about price or sale", arrival: "Arrival notice",
  weighbridge_slip: "Weighbridge slip", sale_note: "Sale note", payment_export: "Buyer payments (bank export)", other: "Unclear",
};
const LANG = { mr: "Marathi", hi: "Hindi", hinglish: "Hinglish", en: "English" };

const badge = (status) => `<span class="badge b-${esc(status)}">${esc(STATUS[status] || status)}</span>`;
const modelTag = (m) => (m ? `<span class="model">${esc(short(m))}</span>` : "");

// In-page text box (the browser's own prompt() can be blocked, which made Reject and the passcode do nothing).
function askText(title, message, placeholder = "", okLabel = "OK") {
  return new Promise((resolve) => {
    const back = document.createElement("div");
    back.className = "dlg-back";
    back.innerHTML = `<form class="dlg"><h3></h3><p></p><input autocomplete="off"><div class="row"><button type="button" class="btn btn-ghost" data-x>Cancel</button><button class="btn btn-primary"></button></div></form>`;
    back.querySelector("h3").textContent = title;
    back.querySelector("p").textContent = message;
    back.querySelector("input").placeholder = placeholder;
    back.querySelector(".btn-primary").textContent = okLabel;
    const done = (v) => { back.remove(); resolve(v); };
    back.querySelector("form").addEventListener("submit", (e) => { e.preventDefault(); done(back.querySelector("input").value); });
    back.querySelector("[data-x]").addEventListener("click", () => done(null));
    back.addEventListener("mousedown", (e) => { if (e.target === back) done(null); });
    document.body.append(back);
    back.querySelector("input").focus();
  });
}

// Public demo: fetch the judge passcode (shown on purpose) and apply it, so uploads and typed messages just work.
let DEMO_INFO = { demo: false };
const demoReady = fetch("/api/demo").then((r) => r.json()).then((d) => {
  DEMO_INFO = d;
  if (d.demo && d.passcode && !document.cookie.includes("hisaab_pass=")) {
    document.cookie = `hisaab_pass=${encodeURIComponent(d.passcode)}; Path=/; Max-Age=86400; SameSite=Lax`;
  }
}).catch(() => {});

// A small in-page form: fields = [{name, label, type?, placeholder?, required?, options?, value?, hint?}]. Resolves with an object, or null.
function formDialog(title, fields, okLabel = "Save", intro = "") {
  return new Promise((resolve) => {
    const back = document.createElement("div");
    back.className = "dlg-back";
    const input = (f) => f.options
      ? `<select name="${f.name}">${f.options.map(([v, l]) => `<option value="${esc(v)}" ${f.value === v ? "selected" : ""}>${esc(l)}</option>`).join("")}</select>`
      : `<input name="${f.name}" type="${f.type || "text"}" placeholder="${esc(f.placeholder || "")}" value="${esc(f.value ?? "")}" ${f.required ? "required" : ""} ${f.type === "number" ? 'step="any" min="0"' : ""} autocomplete="off">`;
    back.innerHTML = `<form class="dlg wide"><h3>${esc(title)}</h3>${intro ? `<p>${esc(intro)}</p>` : ""}
      <div class="fgrid">${fields.map((f) => `<label class="ff"><span>${esc(f.label)}${f.required ? " *" : ""}</span>${input(f)}${f.hint ? `<small>${esc(f.hint)}</small>` : ""}</label>`).join("")}</div>
      <div class="row"><button type="button" class="btn btn-ghost" data-x>Cancel</button><button class="btn btn-primary">${esc(okLabel)}</button></div></form>`;
    const done = (v) => { back.remove(); resolve(v); };
    back.querySelector("form").addEventListener("submit", (e) => { e.preventDefault(); done(Object.fromEntries(new FormData(e.target))); });
    back.querySelector("[data-x]").addEventListener("click", () => done(null));
    back.addEventListener("mousedown", (e) => { if (e.target === back) done(null); });
    document.body.append(back);
    back.querySelector("input,select")?.focus();
  });
}

async function api(path, opts = {}, retried = false) {
  const res = await fetch(path, opts);
  const body = await res.json().catch(() => ({}));
  if (res.status === 401 && String(body.detail).startsWith("passcode") && !retried) {
    // Public demo: saved results are free; live models need the passcode the team shares with judges.
    const code = await askText("Demo passcode", String(body.detail).replace(/^passcode:\s*/, ""), "Passcode", "Continue");
    if (code) {
      document.cookie = `hisaab_pass=${encodeURIComponent(code)}; Path=/; Max-Age=86400; SameSite=Lax`;
      return api(path, opts, true);
    }
  }
  if (!res.ok) throw new Error(String(body.detail || res.statusText).replace(/^passcode:\s*/, ""));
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
  ["workspace", "/app", "inbox", "Workspace"],
  ["approvals", "/approvals", "approve", "Approvals"],
  ["ledger", "/ledger", "book", "Ledger"],
  ["prices", "/prices", "trend", "Market prices"],
  ["activity", "/activity", "clock", "Activity"],
];

function renderShell(active, { title, sub, actions = "" }) {
  const shell = document.createElement("div");
  shell.className = "shell";
  shell.innerHTML = `
    <aside class="sidebar">
      <a class="logo-row" href="/"><img class="logo" src="/static/logo.svg" alt="" width="42" height="42"><span><div class="logo-name">Hisaab<span class="ai">-AI</span></div><div class="logo-tag">Mandi back office</div></span></a>
      <div class="agent-card"><span class="agent-mark" id="agentMark">PS</span><span><b id="agentName">Patil &amp; Sons</b><span id="agentMarket">APMC Shirur</span></span></div>
      <nav class="nav">
        <div class="nav-label">Agent desk</div>
        ${NAV.map(([key, href, ico, label]) => `<a href="${href}" class="${key === active ? "active" : ""}">${icon(ico)}<span>${label}</span>${key === "approvals" ? '<span class="count hidden" id="navCount"></span>' : ""}</a>`).join("")}
      </nav>
      <div class="side-foot">
        <div class="mode-note hidden" id="modeNote">${icon("lock")}<span>Public demo · saved model results</span></div>
        <button class="side-btn" id="warmBtn" title="Start idle SIE models before a live demo">${icon("zap")}Warm up models</button>
        <button class="side-btn" id="resetBtn">${icon("reset")}Reset demo data</button>
      </div>
    </aside>
    <div class="page">
      <header class="page-head"><div><h1>${title}</h1><div class="sub">${sub}</div></div><div class="page-actions">${actions}</div></header>
      <div class="ticker" id="ticker"><span class="live">Live prices</span><span class="muted">Loading today's Agmarknet prices…</span></div>
      <main id="main"></main>
    </div>`;
  document.body.prepend(shell);
  $("#warmBtn").addEventListener("click", warmUp);
  $("#resetBtn").addEventListener("click", async () => {
    const ok = await formDialog("Reset demo data", [], "Reset", "This puts the ledger, inbox and cases back to the starting state. Records you added are cleared.");
    if (ok === null) return;
    await api("/api/reset", { method: "POST" });
    sessionStorage.setItem("hisaab_welcomed", "");  // so the first-visit run plays again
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
  if (state.agent) {
    $("#agentName").textContent = state.agent.name;
    $("#agentMarket").textContent = state.agent.market;
    $("#agentMark").textContent = initials(state.agent.name);
  }
  if (state.mode) $("#modeNote").classList.toggle("hidden", !state.mode.demo || state.mode.live);
}

async function loadTicker() {
  const parts = [];
  for (const c of ["Onion", "Potato", "Tomato", "Garlic", "Soyabean"]) {
    try {
      const r = await api(`/api/prices/${c}`);
      if (r.available) parts.push(`<span>${c} <b>${inr(r.median_modal)}</b></span>`);
    } catch { /* ticker is optional */ }
  }
  $("#ticker").innerHTML = `<span class="live">Live prices</span><span class="muted">Agmarknet · Maharashtra · median modal, ₹/quintal</span>${parts.join("") || '<span class="muted">unavailable right now</span>'}`;
}

// Start idle models quietly once per tab, so the first case is not slow. Ignored if a passcode is needed.
if (!sessionStorage.hisaab_warmed) {
  sessionStorage.hisaab_warmed = "1";
  demoReady.then(() => fetch("/api/warmup", { method: "POST" })).catch(() => {});
}

async function warmUp() {
  await api("/api/warmup", { method: "POST" });
  toast("Warming up SIE models in the background…");
  const poll = setInterval(async () => {
    const s = await api("/api/warmup");
    if (!s.running) { clearInterval(poll); toast(`Ready: ${s.done.map(short).join(", ")}`, 5000); }
  }, 3000);
}
