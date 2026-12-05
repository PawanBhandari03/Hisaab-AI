const main = renderShell("prices", {
  title: "Market prices",
  sub: "Today's Agmarknet prices (data.gov.in). The agent holds any sale far below or above these before it reaches a farmer.",
});
main.className = "page-body";
const CROPS = ["Onion", "Potato", "Tomato", "Garlic", "Soyabean"];
let crop = CROPS.includes(location.hash.slice(1)) ? location.hash.slice(1) : "Onion";
let view = "chart";
let rules = { low: 0.75, high: 1.4 };

function niceTicks(lo, hi, n = 6) {
  const step0 = (hi - lo) / n;
  const mag = 10 ** Math.floor(Math.log10(step0));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= step0);
  const start = Math.floor(lo / step) * step;
  const ticks = [];
  for (let v = start; v <= hi + step / 2; v += step) ticks.push(v);
  return ticks;
}

const suspect = (m, r) => m.modal < r.median_modal * 0.2;

function chart(r) {
  const ms = r.markets;
  const ticks = niceTicks(0, Math.max(...ms.map((m) => m.max)) * 1.02);
  const top = ticks[ticks.length - 1];
  const x = (v) => `${((v / top) * 100).toFixed(2)}%`;
  const med = r.median_modal;
  return `<div class="card card-pad">
    <div class="legend" style="margin-bottom:32px"><span><i class="lg-range"></i>Lowest to highest price in that market</span><span><i class="lg-dot"></i>Modal price (most trades)</span><span><i class="lg-med"></i>Median across markets: ${inr(med)}</span></div>
    <div class="chart-wrap" id="chart">
      ${ms.map((m, i) => `<div class="chart-row ${suspect(m, r) ? "suspect" : ""}" data-i="${i}">
        <div class="chart-label">${esc(m.market)} <span class="dist">· ${suspect(m, r) ? "likely a data-entry error" : esc(m.district)}</span></div>
        <div class="chart-track">
          ${i === 0 ? `<div class="chart-median" style="left:${x(med)};height:${ms.length * 34}px"><span class="chart-median-label">median ${inr(med)}</span></div>` : ""}
          <div class="chart-range" style="left:${x(m.min)};width:calc(${x(m.max)} - ${x(m.min)})"></div>
          <div class="chart-dot" style="left:${x(m.modal)}"></div>
        </div>
        <div class="chart-value">${inr(m.modal)}</div></div>`).join("")}
      <div class="chart-axis"><div class="muted" style="font-size:11.5px">₹ per quintal (100 kg)</div><div class="chart-ticks">${ticks.map((t) => `<span style="left:${x(t)}">${t >= 1000 ? (t / 1000).toLocaleString("en-IN") + "k" : t}</span>`).join("")}</div><div></div></div>
    </div></div>`;
}

function table(r) {
  return `<div class="card" style="overflow-x:auto"><table class="table"><tr><th>Market</th><th>District</th><th class="num">Min</th><th class="num">Modal</th><th class="num">Max</th><th class="num">vs median</th></tr>
    ${r.markets.map((m) => `<tr><td>${esc(m.market)}</td><td>${esc(m.district)}</td><td class="num">${inr(m.min)}</td><td class="num"><b>${inr(m.modal)}</b></td><td class="num">${inr(m.max)}</td>
      <td class="num">${((m.modal / r.median_modal - 1) * 100).toFixed(0)}%</td></tr>`).join("")}</table></div>`;
}

function wireTooltip(r) {
  const tip = document.createElement("div");
  tip.className = "tooltip hidden";
  document.body.append(tip);
  $$("#chart .chart-row").forEach((row) => {
    const m = r.markets[row.dataset.i];
    row.addEventListener("mousemove", (e) => {
      tip.innerHTML = `<div class="tt-t">${esc(m.market)}, ${esc(m.district)}</div>
        <div class="tt-r"><span>Lowest</span><b>${inr(m.min)}</b></div><div class="tt-r"><span>Modal</span><b>${inr(m.modal)}</b></div>
        <div class="tt-r"><span>Highest</span><b>${inr(m.max)}</b></div><div class="tt-r"><span>vs median</span><b>${((m.modal / r.median_modal - 1) * 100).toFixed(0)}%</b></div>`;
      tip.classList.remove("hidden");
      tip.style.left = `${Math.min(e.clientX + 14, innerWidth - 200)}px`;
      tip.style.top = `${e.clientY + 14}px`;
    });
    row.addEventListener("mouseleave", () => tip.classList.add("hidden"));
  });
  return tip;
}

let tip = null;
async function load() {
  tip?.remove(); tip = null;
  main.innerHTML = `<div class="seg">${CROPS.map((c) => `<button class="filter ${c === crop ? "active" : ""}" data-c="${c}">${c}</button>`).join("")}</div>
    <div class="card working"><div class="spinner"></div><div>Fetching ${crop} prices from Agmarknet…</div></div>`;
  wireCrops();
  let r;
  try { r = await api(`/api/prices/${crop}`); } catch (e) { r = { available: false, error: e.message }; }
  if (!r.available) {
    main.innerHTML = `<div class="seg">${CROPS.map((c) => `<button class="filter ${c === crop ? "active" : ""}" data-c="${c}">${c}</button>`).join("")}</div>
      <div class="card empty-state"><div class="big">${icon("trend")}</div><div>No ${crop} prices reported in Maharashtra today.</div></div>`;
    return wireCrops();
  }
  const low = r.median_modal * rules.low, high = r.median_modal * rules.high;
  main.innerHTML = `
    <div style="display:flex;justify-content:space-between;gap:16px;flex-wrap:wrap;align-items:center">
      <div class="seg">${CROPS.map((c) => `<button class="filter ${c === crop ? "active" : ""}" data-c="${c}">${c}</button>`).join("")}</div>
      <div class="tabs"><button class="tab ${view === "chart" ? "active" : ""}" data-v="chart">Chart</button><button class="tab ${view === "table" ? "active" : ""}" data-v="table">Table</button></div>
    </div>
    <div class="kpis">
      <div class="card kpi green"><div class="ki">${icon("trend")}</div><div class="k">Median modal price</div><div class="v">${inr(r.median_modal)}</div><div class="d">per quintal · ${esc(r.date)}</div></div>
      <div class="card kpi blue"><div class="ki">${icon("scale")}</div><div class="k">Typical range (10th–90th)</div><div class="v" style="font-size:22px">${inr(r.p10_modal)} – ${inr(r.p90_modal)}</div><div class="d">modal prices across markets</div></div>
      <div class="card kpi gold"><div class="ki">${icon("layers")}</div><div class="k">Markets reporting</div><div class="v">${r.markets.length}</div><div class="d">Pune, Ahmednagar, Nashik districts</div></div>
      <div class="card kpi rose"><div class="ki">${icon("hold")}</div><div class="k">Agent holds a sale if</div><div class="v" style="font-size:22px">&lt; ${inr(low)} or &gt; ${inr(high)}</div><div class="d">below 75% or above 140% of the median</div></div>
    </div>
    ${view === "chart" ? chart(r) : table(r)}
    <div class="note">Source: ${esc(r.source)}${r.fetched_at ? ` · fetched ${esc(new Date(r.fetched_at).toLocaleString("en-IN"))}` : ""}. Prices are cached for 3 hours; if the API is down the agent falls back to the last saved snapshot.</div>`;
  wireCrops();
  $$("[data-v]").forEach((b) => b.addEventListener("click", () => { view = b.dataset.v; load(); }));
  if (view === "chart") tip = wireTooltip(r);
}

function wireCrops() {
  $$("[data-c]").forEach((b) => b.addEventListener("click", () => { crop = b.dataset.c; history.replaceState(null, "", `#${crop}`); load(); }));
}

api("/api/state").then(updateShell);
load();
