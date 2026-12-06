const main = renderShell("prices", {
  title: "Market prices",
  sub: "Today's Agmarknet prices (data.gov.in). The agent holds any sale far below or above these before it reaches a farmer.",
});
main.className = "page-body";
const CROPS = ["Onion", "Potato", "Tomato", "Garlic", "Soyabean"];
let crop = CROPS.includes(location.hash.slice(1)) ? location.hash.slice(1) : "Onion";
let view = "chart";
const opt = { sort: "high", band: true, labels: true, errors: true };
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

const SORTS = { high: "Highest price first", low: "Lowest price first", spread: "Widest spread first", name: "Market name" };

function ordered(r) {
  const rows = r.markets.map((m, i) => ({ m, i })).filter(({ m }) => opt.errors || !suspect(m, r));
  const by = { high: (a, b) => b.m.modal - a.m.modal, low: (a, b) => a.m.modal - b.m.modal,
    spread: (a, b) => (b.m.max - b.m.min) - (a.m.max - a.m.min), name: (a, b) => a.m.market.localeCompare(b.m.market) };
  return rows.sort(by[opt.sort]);
}

function controls(r) {
  const sw = (k, label) => `<label class="sw"><input type="checkbox" data-opt="${k}" ${opt[k] ? "checked" : ""}><span>${label}</span></label>`;
  return `<div class="chart-ctl">
    <label class="sel">Sort <select data-sort>${Object.entries(SORTS).map(([k, v]) => `<option value="${k}" ${opt.sort === k ? "selected" : ""}>${v}</option>`).join("")}</select></label>
    ${sw("band", "Allowed band")}${sw("labels", "Low / high labels")}${sw("errors", "Likely data-entry errors")}
    <button class="btn btn-sm btn-ghost" data-csv>Download CSV</button></div>`;
}

function districts(r) {
  const by = {};
  r.markets.filter((m) => !suspect(m, r)).forEach((m) => { (by[m.district] ||= []).push(m.modal); });
  const rows = Object.entries(by).map(([d, v]) => [d, v.reduce((a, b) => a + b, 0) / v.length, v.length]).sort((a, b) => b[1] - a[1]);
  const best = rows[0], worst = rows[rows.length - 1];
  return `<div class="dist-strip">${rows.map(([d, avg, n]) => `<div class="dchip"><b>${esc(d)}</b><span>${inr(avg)} avg · ${n} ${n === 1 ? "entry" : "entries"}</span></div>`).join("")}
    ${best && worst && best !== worst ? `<div class="dchip hint">${esc(best[0])} pays ${(((best[1] / worst[1]) - 1) * 100).toFixed(0)}% more than ${esc(worst[0])} today</div>` : ""}</div>`;
}

function chart(r) {
  const list = ordered(r);
  const med = r.median_modal, low = med * rules.low, high = med * rules.high;
  const reach = Math.max(...list.map(({ m }) => m.max), high * (opt.band ? 1 : 0), med) * 1.04;
  const ticks = niceTicks(0, reach);
  const top = ticks[ticks.length - 1];
  const x = (v) => `${((v / top) * 100).toFixed(2)}%`;
  const bars = view === "bars";
  const grid = ticks.map((t) => `<i class="gl" style="left:${x(t)}"></i>`).join("");
  return `<div class="card card-pad chart-card">
    <div class="chart-top"><div class="legend">
      ${bars ? `<span><i class="lg-bar"></i>Modal price (most trades)</span>` : `<span><i class="lg-range"></i>Lowest to highest price</span><span><i class="lg-dot"></i>Modal price (most trades)</span>`}
      <span><i class="lg-med"></i>Median ${inr(med)}</span>${opt.band ? `<span><i class="lg-band"></i>Agent allows ${inr(low)} – ${inr(high)}</span>` : ""}</div></div>
    ${controls(r)}
    <div class="chart-wrap" id="chart">
      <div class="chart-row chart-head"><div></div><div class="chart-track"><span class="chart-median-label" style="left:${x(med)}">median ${inr(med)}</span></div><div></div></div>
      ${list.map(({ m, i }) => `<div class="chart-row ${suspect(m, r) ? "suspect" : ""}" data-i="${i}">
        <div class="chart-label"><b>${esc(m.market)}</b><span class="dist">${suspect(m, r) ? "likely a data-entry error" : esc(m.district)}</span></div>
        <div class="chart-track">${grid}
          ${opt.band ? `<div class="chart-band" style="left:${x(low)};width:calc(${x(high)} - ${x(low)})"></div>` : ""}
          <div class="chart-median" style="left:${x(med)}"></div>
          ${bars ? `<div class="chart-bar" style="width:${x(m.modal)}"></div>`
            : `<div class="chart-range" style="left:${x(m.min)};width:calc(${x(m.max)} - ${x(m.min)})"></div><div class="chart-dot" style="left:${x(m.modal)}"></div>
               ${opt.labels ? `<span class="rl" style="right:calc(100% - ${x(m.min)} + 8px)">${inr(m.min)}</span><span class="rl" style="left:calc(${x(m.max)} + 8px)">${inr(m.max)}</span>` : ""}`}
        </div>
        <div class="chart-value">${inr(m.modal)}<small class="${m.modal >= med ? "up" : "dn"}">${m.modal >= med ? "+" : ""}${((m.modal / med - 1) * 100).toFixed(0)}%</small></div></div>`).join("")}
      <div class="chart-axis"><div class="muted" style="font-size:11.5px">₹ per quintal (100 kg)</div><div class="chart-ticks">${ticks.map((t) => `<span style="left:${x(t)}">${t >= 1000 ? (t / 1000).toLocaleString("en-IN") + "k" : t}</span>`).join("")}</div><div></div></div>
    </div>
    ${districts(r)}</div>`;
}

function csv(r) {
  const rows = [["Market", "District", "Min", "Modal", "Max"], ...r.markets.map((m) => [m.market, m.district, m.min, m.modal, m.max])];
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([rows.map((x) => x.map((c) => `"${c}"`).join(",")).join("\n")], { type: "text/csv" }));
  a.download = `${crop.toLowerCase()}-prices.csv`; a.click();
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
  $$("#chart .chart-row[data-i]").forEach((row) => {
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
      <div class="tabs"><button class="tab ${view === "chart" ? "active" : ""}" data-v="chart">Range</button><button class="tab ${view === "bars" ? "active" : ""}" data-v="bars">Bars</button><button class="tab ${view === "table" ? "active" : ""}" data-v="table">Table</button></div>
    </div>
    <div class="kpis">
      <div class="card kpi green"><div class="ki">${icon("trend")}</div><div class="k">Median modal price</div><div class="v">${inr(r.median_modal)}</div><div class="d">per quintal · ${esc(r.date)}</div></div>
      <div class="card kpi blue"><div class="ki">${icon("scale")}</div><div class="k">Typical range (10th–90th)</div><div class="v" style="font-size:22px">${inr(r.p10_modal)} – ${inr(r.p90_modal)}</div><div class="d">modal prices across markets</div></div>
      <div class="card kpi gold"><div class="ki">${icon("layers")}</div><div class="k">Markets reporting</div><div class="v">${r.markets.length}</div><div class="d">Pune, Ahmednagar, Nashik districts</div></div>
      <div class="card kpi rose"><div class="ki">${icon("hold")}</div><div class="k">Agent holds a sale if</div><div class="v" style="font-size:22px">&lt; ${inr(low)} or &gt; ${inr(high)}</div><div class="d">below 75% or above 140% of the median</div></div>
    </div>
    ${view === "table" ? table(r) : chart(r)}
    <div class="note">Source: ${esc(r.source)}${r.fetched_at ? ` · fetched ${esc(new Date(r.fetched_at).toLocaleString("en-IN"))}` : ""}. Prices are cached for 3 hours; if the API is down the agent falls back to the last saved snapshot.</div>`;
  wireCrops();
  $$("[data-v]").forEach((b) => b.addEventListener("click", () => { view = b.dataset.v; load(); }));
  if (view !== "table") tip = wireTooltip(r);
  $$("[data-opt]").forEach((c) => c.addEventListener("change", () => { opt[c.dataset.opt] = c.checked; load(); }));
  $$("[data-sort]").forEach((s) => s.addEventListener("change", () => { opt.sort = s.value; load(); }));
  $$("[data-csv]").forEach((b) => b.addEventListener("click", () => csv(r)));
}

function wireCrops() {
  $$("[data-c]").forEach((b) => b.addEventListener("click", () => { crop = b.dataset.c; history.replaceState(null, "", `#${crop}`); load(); }));
}

api("/api/state").then(updateShell);
load();
