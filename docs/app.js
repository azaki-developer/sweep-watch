import { Chart } from "./chart.js?v=3";

const LOCAL = ["localhost", "127.0.0.1"].includes(location.hostname);
const DATA = LOCAL ? "_dev_data.json" : "https://raw.githubusercontent.com/azaki-developer/sweep-watch/data/data.json";
const $ = (id) => document.getElementById(id);
const NAMES = { XAUUSD: "Gold", NAS100: "Nasdaq" }, DIGITS = { XAUUSD: 2, NAS100: 1 };
const ZONE = "Europe/Warsaw", MIN = 60000;
const f = (o) => new Intl.DateTimeFormat("en-GB", { timeZone: ZONE, ...o });
const HM = f({ hour: "2-digit", minute: "2-digit" }), DAY = f({ weekday: "long", day: "numeric", month: "long" }), DHM = f({ weekday: "short", hour: "2-digit", minute: "2-digit" });
const COLORS = ["--s1", "--s2", "--s3", "--s4", "--s5"];
const SAY = { waiting: "order is waiting", open: "trade is open", cancelled: "order deleted: price ran away first", expired: "order deleted: time was up", replaced: "order replaced by a newer gap",
  stop: "stop hit", tp1_be: "target 1, then back to entry", tp1_stop: "target 1, then stop", tp2: "both targets reached", trail: "closed at the moved stop", day: "closed at the end of the session", time: "closed: open too long" };

const st = { market: localStorage.getItem("market") || "NAS100", tf: 15, method: {}, kl: false, pick: null, data: null, scores: null };
const chart = new Chart($("chart"), { onPick: (m) => pick(m.id, false) });
const HINT = $("read").textContent;
chart.say = (t) => { $("read").textContent = t || HINT; };

const num = (v, m = st.market) => v.toLocaleString("en-US", { minimumFractionDigits: DIGITS[m], maximumFractionDigits: DIGITS[m] }).replace(/,/g, "\u202f");
const R = (r) => `${r > 0 ? "+" : r < 0 ? "\u2212" : ""}${Math.abs(r).toFixed(1)}R`;
const R2 = (r) => `${r > 0 ? "+" : r < 0 ? "\u2212" : ""}${Math.abs(r).toFixed(2)}`;
const score = (id) => st.scores?.methods.find((x) => x.id === id);
const baseMethods = () => (st.scores?.methods || []).filter((x) => x.market === st.market && !x.id.endsWith("-kl"));
const kl = (id) => (st.kl && score(id + "-kl") ? id + "-kl" : id); // the version that follows the key level, if there is one
const current = () => kl(st.method[st.market] || baseMethods()[0]?.id || "");
const say = (s) => (s.status === "tp2" && s.tp1 === s.tp2 ? "target reached" : SAY[s.status]);
const marks = (m) => (`${m.pass ? "✓ passed" : `${m.marks.filter(Boolean).length} of ${m.marks.length} marks`}, ${st.data?.alerts?.includes(m.id) ? (m.pass ? "alerts on" : "practice alerts on") : "no alerts"}`);

function shiftOf(m) { // difference between your broker and Dukascopy, saved in this browser only
  const s = JSON.parse(localStorage.getItem("shift-" + m) || "null");
  return s && Date.now() - s.at < 5 * 864e5 ? s.by : 0;
}
function market() { // the numbers of this market, moved to your broker's price
  const d = st.data?.markets[st.market]; if (!d) return null;
  const k = shiftOf(st.market); if (!k) return d;
  const mv = (o, keys) => { const c = { ...o }; for (const q of keys) if (c[q]) c[q] += k; return c; };
  const tr = (s) => (s.trail ? { stop: s.stop + k, moves: s.moves.map((q) => [q[0], q[1] + k]) } : {});
  return { bars: d.bars.map((b) => [b[0], b[1] + k, b[2] + k, b[3] + k, b[4] + k]), days: d.days.map((x) => [x[0], x[1] + k, x[2] + k, x[3] + k]),
    signals: d.signals.map((s) => ({ ...mv(s, ["e", "sl", "tp1", "tp2", "cancel"]), ...tr(s), info: mv(s.info || {}, ["near", "far", "crh", "crl", "poke", "level", "confirm"]) })) };
}

function draw(keepView = false) {
  for (const b of document.querySelectorAll("[data-market]")) b.setAttribute("aria-selected", b.dataset.market === st.market);
  for (const b of document.querySelectorAll("[data-tf]")) b.setAttribute("aria-pressed", +b.dataset.tf === st.tf);
  $("kl").checked = st.kl;
  drawMethods(); drawTest();
  const d = market();
  if (!d) return;
  const last = d.bars[d.bars.length - 1], day = d.days[d.days.length - 1], closed = last[0] + 15 * MIN, above = last[4] > day[1];
  $("price").textContent = num(last[4]);
  $("price-note").textContent = `${NAMES[st.market]}, close of the ${HM.format(closed)} candle on ${DAY.format(last[0])}`;
  $("bias").textContent = `Price is ${above ? "above" : "below"} the daily key level ${num(day[1])}. By this rule, look for ${above ? "buys" : "sells"} only.`;
  const mins = Math.round((Date.now() - st.data.made) / MIN), shut = st.data.made - closed > 50 * MIN;
  $("fresh").textContent = `Checked ${mins < 1 ? "just now" : mins < 90 ? `${mins} min ago` : DHM.format(st.data.made)}${shut ? ". The market is closed now." : ""}`;
  const k = shiftOf(st.market); $("shift-out").textContent = k ? `Page shifted by ${k > 0 ? "+" : "\u2212"}${num(Math.abs(k))}` : "";
  const id = current(), sig = d.signals.filter((s) => s.m === id);
  chart.setData({ raw: d.bars, tf: st.tf, days: d.days, marks: sig.map((s) => ({ ...s, quiet: ["cancelled", "expired", "replaced"].includes(s.status) })), digits: DIGITS[st.market], keepView });
  chart.select(sig.find((s) => s.id === st.pick) || null, false);
  drawLog(sig);
}

function drawMethods() {
  const box = $("methods"); box.replaceChildren();
  for (const m of baseMethods()) {
    const v = score(kl(m.id)), b = document.createElement("button");
    b.setAttribute("role", "radio"); b.setAttribute("aria-checked", current() === v.id);
    b.append(m.name); const s = document.createElement("small"); s.textContent = marks(v); b.append(s);
    b.onclick = () => { st.method[st.market] = m.id; st.pick = null; draw(true); };
    box.append(b);
    if (current() === v.id && box.scrollWidth > box.clientWidth) box.scrollLeft = b.offsetLeft - box.offsetLeft - 12;
  }
}

function drawLog(sig) {
  const ol = $("log"); ol.replaceChildren(); let day = "";
  if (!sig.length) { const li = document.createElement("li"); li.className = "empty"; li.textContent = "No signal from this method in the last 12 days."; ol.append(li); }
  for (const s of [...sig].reverse()) {
    const d = DAY.format(s.t);
    if (d !== day) { day = d; const li = document.createElement("li"); li.className = "day"; li.textContent = d; ol.append(li); }
    const li = document.createElement("li"), b = document.createElement("button"), on = s.id === st.pick;
    b.setAttribute("aria-current", on); b.dataset.id = s.id;
    const t = document.createElement("time"); t.textContent = HM.format(s.t); t.dateTime = new Date(s.t).toISOString();
    const w = document.createElement("span"), bb = document.createElement("b"); bb.textContent = s.side > 0 ? "▲ Buy" : "▼ Sell"; w.append(bb, ` ${s.kind === "limit" ? "limit " : ""}at ${num(s.e)}`);
    const r = document.createElement("span"); r.className = "res"; r.textContent = s.r !== null && s.end ? R(s.r) : s.status === "waiting" || s.status === "open" ? "now" : "–";
    const sub = document.createElement("span"); sub.className = "sub"; sub.textContent = say(s);
    b.append(t, w, r, sub);
    if (on) {
      const dl = document.createElement("dl");
      const rows = [[s.trail ? "First stop" : "Stop", `${num(s.sl)}  (${num(Math.abs(s.e - s.sl))} away)`], ...(s.trail ? [[s.end ? "Last stop" : "Stop now", num(s.stop)], ["Target", "none, the stop follows"]] : s.tp1 === s.tp2 ? [["Target", num(s.tp2)]] : [["Target 1", num(s.tp1)], ["Target 2", num(s.tp2)]])];
      if (s.kind === "limit") rows.push(["Delete order", `at ${HM.format(s.expires)} or at ${num(s.cancel)}`]);
      rows.push(["Key level", s.bias ? "same direction" : "against it"]);
      for (const [a, c] of rows) { const dt = document.createElement("dt"), dd = document.createElement("dd"); dt.textContent = a; dd.textContent = c; dl.append(dt, dd); }
      b.append(dl);
    }
    b.onclick = () => pick(on ? null : s.id, true);
    li.append(b); ol.append(li);
  }
}

function pick(id, move) {
  st.pick = id; const d = market(), sig = d.signals.filter((s) => s.m === current());
  chart.select(sig.find((s) => s.id === id) || null, move); drawLog(sig);
  const b = id && document.querySelector(`#log [data-id="${CSS.escape(id)}"]`);
  if (b) { const box = $("log"); box.scrollTop = b.offsetTop - box.offsetTop - 60; }
}

function drawTest() {
  const S = st.scores; if (!S) return;
  $("verdict").textContent = S.verdict; $("marks").textContent = S.marks_text;
  const t = $("table"); t.innerHTML = "<thead><tr><th>Method</th><th>Trades 2019–2024</th><th>Wins</th><th>R per trade 2019–2024</th><th>Profit factor</th><th>With double costs</th><th>One candle late</th><th>Strict fills</th><th>R per trade 2025–2026</th><th>Longest losing run</th><th>Verdict</th></tr></thead><tbody></tbody>";
  for (const m of S.methods) {
    const tr = document.createElement("tr");
    for (const v of [`${NAMES[m.market]}: ${m.name}`, m.main.n.toLocaleString("en-US").replace(",", "\u202f"), `${m.main.win.toFixed(0)}%`, R2(m.main.avg), m.main.pf.toFixed(2), R2(m.twice.avg), R2(m.late.avg), R2(m.strict.avg), R2(m.fresh.avg), m.all.streak, m.pass ? "✓ passed" : `${m.marks.filter(Boolean).length} of ${m.marks.length} marks`]) { const td = document.createElement("td"); td.textContent = v; tr.append(td); }
    t.tBodies[0].append(tr);
  }
  drawCurve(S);
}

function drawCurve(S) {
  const box = $("curve"), W = Math.max(320, box.clientWidth), small = W < 620, H = small ? 260 : 320, L = 44, RR = small ? 104 : 170, T = 14, B = 26;
  $("curve-title").textContent = `${NAMES[st.market]}: every trade added up, after costs, in R (1 R = the money risked on one trade)`;
  const list = baseMethods().map((m, i) => ({ ...score(kl(m.id)), color: `var(${COLORS[i]})` }));
  const mine = list.find((m) => m.id === current()), tail = "strict fills";
  if (mine) list.push({ ...mine, name: tail, curve: mine.curve_strict, dash: true }); // the unkind version of the chosen method
  const t0 = Date.UTC(2019, 0, 1), t1 = Date.UTC(2027, 0, 1), all = list.flatMap((m) => m.curve.map((p) => p[1]));
  let lo = Math.min(0, ...all), hi = Math.max(0, ...all); const step = [10, 20, 50, 100, 200, 250, 500, 1000].find((s) => (hi - lo) / s <= 6) || 1000;
  lo = Math.floor(lo / step) * step; hi = Math.ceil(hi / step) * step;
  const X = (t) => L + (t - t0) / (t1 - t0) * (W - L - RR), Y = (v) => T + (hi - v) / (hi - lo) * (H - T - B), sv = [];
  for (let v = lo; v <= hi; v += step) sv.push(`<line x1="${L}" x2="${W - RR}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(${v === 0 ? "--soft" : "--grid"})"/><text x="${L - 8}" y="${Y(v) + 4}" text-anchor="end">${v < 0 ? "\u2212" : ""}${Math.abs(v)}</text>`);
  for (let y = 2019; y <= 2026; y += small ? 2 : 1) sv.push(`<text x="${X(Date.UTC(y, 6, 1))}" y="${H - 6}" text-anchor="middle">${y}</text>`);
  const xf = X(Date.UTC(2025, 0, 1)); sv.push(`<line x1="${xf}" x2="${xf}" y1="${T}" y2="${H - B}" stroke="var(--rule)"/><text x="${xf + 5}" y="${T + 9}">${small ? "new" : "new data"}</text>`);
  const ends = list.map((m) => ({ m, y: Y(m.curve[m.curve.length - 1][1]) })).sort((a, b) => a.y - b.y); ends.forEach((e, i) => { if (i && e.y < ends[i - 1].y + 17) e.y = ends[i - 1].y + 17; });
  const over = ends.length ? ends[ends.length - 1].y - (H - B) : 0; if (over > 0) ends.forEach((e) => (e.y -= over));
  for (const m of list) sv.push(`<path d="M${m.curve.map((p) => `${X(p[0]).toFixed(1)} ${Y(p[1]).toFixed(1)}`).join("L")}" fill="none" stroke="${m.color}" stroke-width="2" stroke-linejoin="round"${m.dash ? ' stroke-dasharray="2 4" stroke-linecap="round"' : ""}/>`);
  for (const e of ends) sv.push(`<circle cx="${W - RR + 9}" cy="${e.y}" r="${e.m.dash ? 3 : 4}" fill="${e.m.dash ? "none" : e.m.color}" stroke="${e.m.color}" stroke-width="${e.m.dash ? 1.5 : 0}"/><text class="name" x="${W - RR + 18}" y="${e.y + 4.5}">${small ? e.m.name.replace(" + key level", "").replace("Gap with the trend", "Gap") : e.m.name.replace(" + key level", "")}</text>`);
  box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Lines: total result per method since 2019. The table below has the numbers.">${sv.join("")}<line id="hair" y1="${T}" y2="${H - B}" stroke="var(--soft)" visibility="hidden"/></svg>`;
  const svg = box.firstChild; let tip = document.querySelector(".tip"); tip?.remove();
  svg.onpointermove = (e) => {
    const r = svg.getBoundingClientRect(), x = (e.clientX - r.left) * W / r.width; if (x < L || x > W - RR) return svg.onpointerleave();
    const t = t0 + (x - L) / (W - L - RR) * (t1 - t0), h = svg.querySelector("#hair"); h.setAttribute("x1", x); h.setAttribute("x2", x); h.setAttribute("visibility", "visible");
    tip = document.querySelector(".tip") || Object.assign(document.createElement("div"), { className: "tip" });
    tip.replaceChildren(f({ month: "long", year: "numeric" }).format(t), ...list.flatMap((m) => { let v = 0; for (const p of m.curve) if (p[0] <= t) v = p[1]; else break; return [document.createElement("br"), `${m.name.replace(" + key level", "")}: ${v < 0 ? "\u2212" : "+"}${Math.abs(v).toFixed(0)}R`]; }));
    box.parentNode.append(tip); const pr = box.parentNode.getBoundingClientRect(), px = e.clientX - pr.left; tip.style.left = `${Math.min(pr.width - tip.offsetWidth - 8, Math.max(8, px + 14))}px`; tip.style.top = `${e.clientY - pr.top + 14}px`;
  };
  svg.onpointerleave = () => { document.querySelector(".tip")?.remove(); svg.querySelector("#hair").setAttribute("visibility", "hidden"); };
}

async function load(first) {
  try {
    const [d, s] = await Promise.all([fetch(`${DATA}?t=${Math.floor(Date.now() / MIN)}`).then((r) => { if (!r.ok) throw r.status; return r.json(); }), st.scores || fetch("scores.json", { cache: "no-cache" }).then((r) => r.json())]);
    const same = st.data?.made === d.made; st.data = d; st.scores = s;
    if (first && !localStorage.getItem("market") && !d.alerts?.length) { const p = s.methods.find((m) => m.pass); if (p) st.market = p.market; if (p?.id.endsWith("-kl")) st.kl = true; }
    if (first || !same) draw(!first); else draw(true);
  } catch (e) {
    $("fresh").textContent = st.data ? $("fresh").textContent : "The prices did not load. Try again in a minute.";
  }
}

for (const b of document.querySelectorAll("[data-market]")) b.onclick = () => { st.market = b.dataset.market; localStorage.setItem("market", st.market); st.pick = null; $("broker").value = ""; draw(); };
for (const b of document.querySelectorAll("[data-tf]")) b.onclick = () => { st.tf = +b.dataset.tf; draw(true); };
$("latest").onclick = () => chart.latest();
$("kl").onchange = (e) => { st.kl = e.target.checked; st.pick = null; draw(true); };
$("shift").onsubmit = (e) => { e.preventDefault(); $("broker").blur(); };
$("broker").onchange = (e) => {
  const v = parseFloat(e.target.value.replace(/[\s\u202f]/g, "").replace(",", ".")), d = st.data?.markets[st.market]; if (!d) return;
  const last = d.bars[d.bars.length - 1][4];
  if (!e.target.value.trim()) localStorage.removeItem("shift-" + st.market);
  else if (!(Math.abs(v / last - 1) < 0.02)) { $("shift-out").textContent = "That is too far from the price here. Check the candle."; return; }
  else localStorage.setItem("shift-" + st.market, JSON.stringify({ by: v - last, at: Date.now() }));
  draw(true);
};
let rz; addEventListener("resize", () => { clearTimeout(rz); rz = setTimeout(drawTest, 150); });
load(true); setInterval(() => { if (!document.hidden) load(false); }, MIN);
document.addEventListener("visibilitychange", () => { if (!document.hidden) load(false); });
