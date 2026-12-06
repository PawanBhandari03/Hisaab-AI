const main = renderShell("ledger", {
  title: "Ledger",
  sub: "The agent's books: every lot, every farmer's advance and every buyer's credit. Updated only by approved cases.",
});
main.className = "page-body";
let tab = location.hash.slice(1) || "lots";

function lotsTable(s) {
  const rows = Object.values(s.lots).sort((a, b) => b.lot_id.localeCompare(a.lot_id));
  return `<table class="table"><tr><th>Lot</th><th>Farmer</th><th>Crop</th><th class="num">Bags</th><th>Vehicle</th><th class="num">Net weight</th><th>Buyer</th><th class="num">Rate / quintal</th><th class="num">Sale value</th><th>Status</th></tr>
    ${rows.map((l) => {
      const f = s.farmers[l.farmer_id];
      const value = l.net_kg && l.rate_per_quintal ? (l.net_kg / 100) * l.rate_per_quintal : null;
      return `<tr><td class="mono">${esc(l.lot_id)}</td><td>${esc(f?.name || l.farmer_id)}<div class="muted" style="font-size:12px">${esc(f?.village || "")}</div></td>
        <td>${esc(s.commodities[l.commodity]?.name || l.commodity)}</td><td class="num">${num(l.bags)}</td><td class="mono">${esc(l.vehicle || "—")}</td>
        <td class="num">${l.net_kg ? num(l.net_kg) + " kg" : "—"}</td><td>${esc(s.buyers[l.buyer_id]?.name || "—")}</td>
        <td class="num">${l.rate_per_quintal ? inr(l.rate_per_quintal) : "—"}</td><td class="num">${inr(value)}</td>
        <td><span class="status-dot st-${esc(l.status)}">${esc(l.status)}</span></td></tr>`;
    }).join("")}</table>`;
}

function farmersTable(s) {
  return `<table class="table"><tr><th>ID</th><th>Name</th><th>Father</th><th>Village</th><th>Also called</th><th>Language</th><th>Phone</th><th class="num">Advance outstanding</th></tr>
    ${Object.values(s.farmers).map((f) => `<tr><td class="mono">${esc(f.farmer_id)}</td><td><b>${esc(f.name)}</b> <span class="dev muted">${esc(f.name_local)}</span></td>
      <td>${esc(f.father_name)}</td><td>${esc(f.village)}</td><td>${f.nicknames.map((n) => `<span class="chip">${esc(n)}</span>`).join(" ") || '<span class="muted">—</span>'}</td>
      <td>${esc(LANG[f.language] || f.language)}</td><td class="mono">${esc(f.phone)}</td><td class="num">${f.advance_outstanding ? inr(f.advance_outstanding) : '<span class="muted">—</span>'}</td></tr>`).join("")}</table>
    <div class="card-body note" style="border-top:1px solid var(--line)">Two farmers are both called <b>Ramesh Patil</b> of Shirur. Only the father's name tells them apart, which is why the agent asks instead of guessing.</div>`;
}

function buyersTable(s) {
  return `<table class="table"><tr><th>ID</th><th>Buyer</th><th>City</th><th>Bank names seen</th><th class="num">Outstanding</th><th class="num">Credit limit</th><th style="width:220px">Credit used</th></tr>
    ${Object.values(s.buyers).map((b) => {
      const pct = Math.min(100, (b.outstanding / b.credit_limit) * 100);
      const color = pct >= 90 ? "var(--bad)" : pct >= 70 ? "var(--accent)" : "var(--brand)";
      return `<tr><td class="mono">${esc(b.buyer_id)}</td><td><b>${esc(b.name)}</b></td><td>${esc(b.city)}</td>
        <td>${b.aliases.map((a) => `<span class="chip mono">${esc(a)}</span>`).join(" ")}</td>
        <td class="num">${inr(b.outstanding)}</td><td class="num">${inr(b.credit_limit)}</td>
        <td><div class="util"><div class="bar"><span style="width:${pct.toFixed(1)}%;background:${color}"></span></div><span class="mono">${pct.toFixed(0)}%</span></div></td></tr>`;
    }).join("")}</table>`;
}

const LANGS = [["hi", "Hindi"], ["mr", "Marathi"], ["hinglish", "Hinglish"], ["en", "English"]];

async function addRecord(kind, s) {
  const forms = {
    farmers: ["Add a farmer", "farmer", [
      { name: "name", label: "Name", required: true, placeholder: "Anil Deshmukh" },
      { name: "father_name", label: "Father's name", placeholder: "Bhaskar", hint: "Tells two farmers with the same name apart" },
      { name: "village", label: "Village", required: true, placeholder: "Rahuri" },
      { name: "phone", label: "Phone", placeholder: "+91 98765 43210" },
      { name: "language", label: "Replies in", options: LANGS, value: "hi" },
      { name: "nicknames", label: "Also called", placeholder: "Anil bhau, Deshmukh", hint: "Comma separated" },
      { name: "advance", label: "Advance outstanding (₹)", type: "number", value: "0" },
      { name: "name_local", label: "Name in Devanagari (optional)", placeholder: "अनिल देशमुख", hint: "Helps with voice notes" },
      { name: "village_local", label: "Village in Devanagari (optional)", placeholder: "राहुरी" }]],
    buyers: ["Add a buyer", "buyer", [
      { name: "name", label: "Buyer / firm", required: true, placeholder: "Om Traders" },
      { name: "city", label: "City", placeholder: "Pune" },
      { name: "aliases", label: "Names on bank statements", placeholder: "OM TRD, Om Traders", hint: "Comma separated; used to match payments" },
      { name: "phone", label: "Phone", placeholder: "+91 …" },
      { name: "credit_limit", label: "Credit limit (₹)", type: "number", value: "200000" },
      { name: "outstanding", label: "Owes now (₹)", type: "number", value: "0" }]],
    lots: ["Add a lot", "lot", [
      { name: "farmer_id", label: "Farmer", required: true, options: Object.values(s.farmers).map((f) => [f.farmer_id, `${f.name} · ${f.village}`]) },
      { name: "commodity", label: "Crop", required: true, options: Object.values(s.commodities).map((c) => [c.code, c.name]) },
      { name: "bags", label: "Bags", type: "number", required: true, value: "40" },
      { name: "vehicle", label: "Vehicle number", placeholder: "MH12 AB 1234" },
      { name: "net_kg", label: "Net weight (kg), if weighed", type: "number", value: "0" },
      { name: "buyer_id", label: "Buyer, if sold", options: [["", "— not sold yet —"], ...Object.values(s.buyers).map((b) => [b.buyer_id, b.name])] },
      { name: "rate_per_quintal", label: "Rate ₹/quintal, if sold", type: "number", value: "0" }]],
  };
  const [title, path, fields] = forms[kind];
  const v = await formDialog(title, fields, "Add");
  if (!v) return;
  try { await api(`/api/books/${path}`, { method: "POST", body: form(v) }); toast("Added"); load(); }
  catch (e) { toast(e.message, 5000); }
}

async function load() {
  const s = await api("/api/state");
  updateShell(s);
  const lots = Object.values(s.lots);
  const advances = Object.values(s.farmers).reduce((t, f) => t + f.advance_outstanding, 0);
  const owed = Object.values(s.buyers).reduce((t, b) => t + b.outstanding, 0);
  const paid = s.outbox.length;
  const tabs = { lots: ["Lots", lots.length, lotsTable], farmers: ["Farmers", Object.keys(s.farmers).length, farmersTable], buyers: ["Buyers", Object.keys(s.buyers).length, buyersTable] };
  if (!tabs[tab]) tab = "lots";
  main.innerHTML = `
    <div class="kpis">
      <div class="card kpi green"><div class="ki">${icon("layers")}</div><div class="k">Lots in the yard</div><div class="v">${lots.length}</div><div class="d">${lots.filter((l) => l.status !== "paid").length} not yet paid</div></div>
      <div class="card kpi gold"><div class="ki">${icon("rupee")}</div><div class="k">Advances given to farmers</div><div class="v">${inr(advances)}</div><div class="d">recovered from payouts, max 50% each</div></div>
      <div class="card kpi blue"><div class="ki">${icon("users")}</div><div class="k">Buyers owe</div><div class="v">${inr(owed)}</div><div class="d">across ${Object.keys(s.buyers).length} buyers</div></div>
      <div class="card kpi rose"><div class="ki">${icon("send")}</div><div class="k">Replies sent</div><div class="v">${paid}</div><div class="d">after approval</div></div>
    </div>
    <div class="tabs">${Object.entries(tabs).map(([k, [label, n]]) => `<button class="tab ${k === tab ? "active" : ""}" data-tab="${k}">${label} · ${n}</button>`).join("")}</div>
    <div class="ledger-bar"><span class="muted">Add your own records. The agent uses them straight away, and only you see them.</span>
      <button class="btn btn-primary btn-sm" data-add="${tab}">＋ Add ${{ lots: "lot", farmers: "farmer", buyers: "buyer" }[tab]}</button></div>
    <div class="card" style="overflow-x:auto">${tabs[tab][2](s)}</div>`;
  $$("[data-add]").forEach((b) => b.addEventListener("click", () => addRecord(b.dataset.add, s)));
  $$("[data-tab]").forEach((b) => b.addEventListener("click", () => { tab = b.dataset.tab; history.replaceState(null, "", `#${tab}`); load(); }));
}
load();
