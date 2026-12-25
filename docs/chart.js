// A small candle chart on a canvas. Drag to move, wheel or pinch to zoom, tap a candle for its numbers.
// Candle = [time ms UTC, open, high, low, close]. Up candles are hollow, down candles are filled,
// so the direction never depends on colour alone.
const MIN = 60000, AXIS_W = 74, AXIS_H = 26;
const ZONE = "Europe/Warsaw";
const fmtHM = new Intl.DateTimeFormat("en-GB", { timeZone: ZONE, hour: "2-digit", minute: "2-digit" });
const fmtDay = new Intl.DateTimeFormat("en-GB", { timeZone: ZONE, weekday: "short", day: "numeric", month: "short" });
const fmtBoth = new Intl.DateTimeFormat("en-GB", { timeZone: ZONE, weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

export function group(bars, tf) {
  if (tf === 15) return bars;
  const step = tf * MIN, out = [];
  for (const b of bars) {
    const k = b[0] - (b[0] % step), p = out[out.length - 1];
    if (p && p[0] === k) { p[2] = Math.max(p[2], b[2]); p[3] = Math.min(p[3], b[3]); p[4] = b[4]; }
    else out.push([k, b[1], b[2], b[3], b[4]]);
  }
  return out;
}

export class Chart {
  constructor(canvas, { digits = 2, onPick = () => {} } = {}) {
    this.cv = canvas; this.g = canvas.getContext("2d");
    this.digits = digits; this.onPick = onPick;
    this.bars = []; this.days = []; this.marks = []; this.trade = null; this.cross = null;
    this.span = 96; this.right = 0; this.ptr = new Map();
    new ResizeObserver(() => this.draw()).observe(canvas);
    matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => this.draw());
    this._input();
  }

  setData({ raw, tf, days, marks, digits, keepView }) {
    const at = keepView && this.bars.length ? this.bars[Math.max(0, Math.min(this.bars.length - 1, Math.round(this.right) - 1))][0] : null;
    this.tf = tf; this.bars = group(raw, tf); this.days = days; this.marks = marks; this.digits = digits;
    this.cross = null;
    if (at === null) this.latest(false);
    else this.right = this.index(at) + 1;
    this.draw();
  }

  latest(draw = true) { this.right = this.bars.length + Math.max(3, this.span * 0.08); if (draw) this.draw(); }

  select(trade, move = true) {
    this.trade = trade; this.cross = null;
    if (trade && move) {
      const a = this.index(trade.t - this.tf * MIN), b = trade.end ? this.index(trade.end) : this.bars.length;
      this.span = Math.max(48, Math.min(this.bars.length, (b - a) * 1.9 + 24));
      this.right = Math.min(this.bars.length + this.span * 0.12, b + this.span * 0.28);
    }
    this.draw();
  }

  index(t) { // candle that contains moment t
    let lo = 0, hi = this.bars.length - 1;
    while (lo < hi) { const m = (lo + hi + 1) >> 1; if (this.bars[m][0] <= t) lo = m; else hi = m - 1; }
    return lo;
  }

  num(v) { return v.toLocaleString("en-US", { minimumFractionDigits: this.digits, maximumFractionDigits: this.digits }).replace(/,/g, "\u202f"); }

  _input() {
    const c = this.cv, P = this.ptr;
    const at = (e) => { const r = c.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; };
    c.addEventListener("pointerdown", (e) => { c.setPointerCapture(e.pointerId); P.set(e.pointerId, at(e)); this.down = { ...at(e), moved: false, t: Date.now() }; this.pinch = null; });
    c.addEventListener("pointermove", (e) => {
      const p = at(e), old = P.get(e.pointerId);
      if (!old) { if (e.pointerType === "mouse") { this.cross = p; this.draw(); } return; }
      P.set(e.pointerId, p);
      if (P.size === 2) {
        const [a, b] = [...P.values()], d = Math.max(20, Math.abs(a.x - b.x));
        if (!this.pinch) this.pinch = { d, span: this.span };
        this.zoomTo(this.pinch.span * this.pinch.d / d, (a.x + b.x) / 2);
        this.down.moved = true;
      } else {
        if (Math.abs(p.x - this.down.x) > 5) this.down.moved = true;
        if (this.down.moved) { this.right -= (p.x - old.x) / this.bw; this.cross = null; this.clamp(); this.draw(); }
      }
    });
    const up = (e) => {
      const p = P.get(e.pointerId); P.delete(e.pointerId); this.pinch = null;
      if (p && this.down && !this.down.moved && e.type === "pointerup") {
        const hit = this.hits?.find((h) => Math.hypot(h.x - p.x, h.y - p.y) < 16);
        if (hit) this.onPick(hit.mark);
        else { this.cross = this.cross && e.pointerType !== "mouse" ? null : p; this.draw(); }
      }
    };
    c.addEventListener("pointerup", up); c.addEventListener("pointercancel", up);
    c.addEventListener("pointerleave", (e) => { if (e.pointerType === "mouse" && !P.size) { this.cross = null; this.draw(); } });
    c.addEventListener("wheel", (e) => { e.preventDefault(); if (Math.abs(e.deltaX) > Math.abs(e.deltaY)) { this.right += e.deltaX / this.bw; this.clamp(); this.draw(); } else this.zoomTo(this.span * Math.exp(e.deltaY * 0.0014), at(e).x); }, { passive: false });
    c.addEventListener("keydown", (e) => {
      const k = { ArrowLeft: () => (this.right -= this.span * 0.1), ArrowRight: () => (this.right += this.span * 0.1), "+": () => this.zoomTo(this.span * 0.8), "-": () => this.zoomTo(this.span * 1.25), End: () => this.latest(false) }[e.key];
      if (k) { e.preventDefault(); k(); this.clamp(); this.draw(); }
    });
  }

  zoomTo(span, x = this.w) {
    const s = Math.max(16, Math.min(Math.max(60, this.bars.length), span)), keep = this.right - (this.w - x) / this.bw;
    this.right = keep + (this.w - x) / (this.w / s); this.span = s; this.clamp(); this.draw();
  }

  clamp() { this.right = Math.max(Math.min(12, this.span * 0.5), Math.min(this.bars.length + this.span * 0.6, this.right)); }

  draw() { if (!this.raf) this.raf = requestAnimationFrame(() => { this.raf = 0; this._draw(); }); }

  _draw() {
    const { cv, g } = this, box = cv.getBoundingClientRect(), dpr = Math.min(3, devicePixelRatio || 1);
    if (!box.width || !this.bars.length) return;
    const W = Math.round(box.width * dpr), Ht = Math.round(box.height * dpr);
    if (cv.width !== W || cv.height !== Ht) { cv.width = W; cv.height = Ht; }
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    const css = getComputedStyle(cv), col = (n) => css.getPropertyValue(n).trim();
    const C = { bg: col("--panel"), ink: col("--ink"), soft: col("--soft"), grid: col("--grid"), up: col("--up"), dn: col("--down"), key: col("--key"), line: col("--rule") };
    const font = css.fontFamily, w = (this.w = box.width - AXIS_W), h = (this.h = box.height - AXIS_H);
    const bw = (this.bw = w / this.span), left = this.right - this.span, X = (i) => (i - left) * bw;
    const i0 = Math.max(0, Math.floor(left)), i1 = Math.min(this.bars.length - 1, Math.ceil(this.right));
    g.fillStyle = C.bg; g.fillRect(0, 0, box.width, box.height);

    // price range: what is visible, plus the levels of the chosen trade
    let lo = Infinity, hi = -Infinity;
    for (let i = i0; i <= i1; i++) { lo = Math.min(lo, this.bars[i][3]); hi = Math.max(hi, this.bars[i][2]); }
    const T = this.trade;
    let ta = 0, tb = 0;
    if (T) {
      ta = this.index(T.t - 1) + 1; tb = T.end ? this.index(T.end) + 1 : this.bars.length + 2;
      if (X(tb) > 0 && X(ta) < w) { const last = T.trail ? T.stop : T.tp2; lo = Math.min(lo, T.sl, last); hi = Math.max(hi, T.sl, last); }
    }
    if (!(hi > lo)) { hi = lo + 1; }
    const pad = (hi - lo) * 0.07; lo -= pad; hi += pad;
    const Y = (p) => (hi - p) / (hi - lo) * h;

    // grid and price axis
    g.font = `12px ${font}`; g.textBaseline = "middle"; g.lineWidth = 1;
    const raw = (hi - lo) / Math.max(3, h / 62), mag = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 2.5, 5, 10].map((k) => k * mag).find((k) => k >= raw);
    const yNow = Y(this.bars[this.bars.length - 1][4]);
    g.strokeStyle = C.grid; g.fillStyle = C.soft; g.textAlign = "left";
    for (let p = Math.ceil(lo / step) * step; p < hi; p += step) {
      const y = Math.round(Y(p)) + 0.5; if (y < 8 || y > h - 6) continue;
      g.beginPath(); g.moveTo(0, y); g.lineTo(w, y); g.stroke();
      if (Math.abs(y - yNow) > 17) g.fillText(this.num(p), w + 8, y);
    }

    // time axis: day names at midnight, hours where there is room
    const stepMin = [60, 120, 180, 240, 360, 720, 1440, 2880].find((m) => (m / this.tf) * bw >= 64) || 2880;
    g.textAlign = "center"; let lastX = -1e9, day = "";
    for (let i = i0; i <= i1; i++) {
      const t = this.bars[i][0], d = fmtDay.format(t), newDay = day && d !== day; day = d;
      const hm = fmtHM.format(t), mins = +hm.slice(0, 2) * 60 + +hm.slice(3);
      if (!newDay && (stepMin >= 1440 || mins % stepMin)) continue;
      const x = X(i + 0.5);
      if (newDay) { g.strokeStyle = C.grid; g.beginPath(); g.moveTo(Math.round(X(i)) + 0.5, 0); g.lineTo(Math.round(X(i)) + 0.5, h); g.stroke(); }
      const label = newDay ? d.replace(",", "") : hm, half = g.measureText(label).width / 2;
      if (x - half < lastX + 12 || x + half > w || x - half < 0) continue;
      g.fillStyle = newDay ? C.ink : C.soft; g.fillText(label, x, h + 14); lastX = x + half;
    }

    g.save(); g.beginPath(); g.rect(0, 0, w, h); g.clip();
    // daily key level: one step per day
    g.strokeStyle = C.key; g.lineWidth = 1.5;
    let keyLabel = null;
    this.days.forEach((d, n) => {
      const a = this.bars.findIndex((b) => b[0] >= d[0]), nx = this.days[n + 1], b = nx ? this.bars.findIndex((q) => q[0] >= nx[0]) : this.bars.length + this.span;
      if (a < 0 || X(b) < 0 || X(a) > w) return;
      const y = Y(d[1]); g.beginPath(); g.moveTo(X(a), y); g.lineTo(X(b), y); g.stroke();
      if (y > 0 && y < h) keyLabel = { x: Math.max(6, X(a) + 4), y, end: X(b) };
    });

    // chosen trade
    if (T) {
      const xa = X(ta), xb = Math.max(X(tb), xa + 24), rect = (p, q, c, al) => { g.globalAlpha = al; g.fillStyle = c; g.fillRect(xa, Math.min(Y(p), Y(q)), xb - xa, Math.abs(Y(p) - Y(q))); g.globalAlpha = 1; };
      rect(T.e, T.sl, C.dn, 0.13); if (!T.trail) { rect(T.e, T.tp2, C.up, 0.1); rect(T.e, T.tp1, C.up, 0.1); }
      if (T.trail) { // the stop as steps
        g.strokeStyle = C.dn; g.lineWidth = 2; g.beginPath(); g.moveTo(xa, Y(T.sl)); let y = Y(T.sl);
        for (const [t, v] of T.moves) { const x = X(this.index(t - 1) + 1); g.lineTo(x, y); y = Y(v); g.lineTo(x, y); }
        g.lineTo(xb, y); g.stroke();
      }
      if (T.info?.near) { const xc = X(ta - 2); g.globalAlpha = 0.28; g.fillStyle = C.key; g.fillRect(xc, Math.min(Y(T.info.near), Y(T.info.far)), xb - xc, Math.max(1.5, Math.abs(Y(T.info.near) - Y(T.info.far)))); g.globalAlpha = 1; }
      if (T.info?.crh) { const xc = X(ta - 2); g.strokeStyle = C.key; g.lineWidth = 1.5; g.strokeRect(xc, Y(T.info.crh), xb - xc, Y(T.info.crl) - Y(T.info.crh)); }
      if (T.info?.level) { g.strokeStyle = C.key; g.lineWidth = 1.5; g.beginPath(); g.moveTo(X(this.index(T.info.since)), Y(T.info.level)); g.lineTo(xa, Y(T.info.level)); g.stroke(); }
      for (const [p, c] of (T.trail ? [[T.e, C.ink]] : [[T.sl, C.dn], [T.e, C.ink], [T.tp1, C.up], [T.tp2, C.up]])) { g.strokeStyle = c; g.lineWidth = 1.25; g.beginPath(); g.moveTo(xa, Y(p)); g.lineTo(xb, Y(p)); g.stroke(); }
    }

    // candles
    const body = Math.max(1, Math.min(bw * 0.68, 22));
    for (let i = i0; i <= i1; i++) {
      const [, o, hh, ll, c] = this.bars[i], x = X(i + 0.5), upC = c >= o, y1 = Y(Math.max(o, c)), y2 = Y(Math.min(o, c));
      g.strokeStyle = g.fillStyle = upC ? C.up : C.dn; g.lineWidth = bw > 5 ? 1.25 : 1;
      g.beginPath(); g.moveTo(x, Y(hh)); g.lineTo(x, y1); g.moveTo(x, y2); g.lineTo(x, Y(ll)); g.stroke();
      if (upC && body >= 4) { g.fillStyle = C.bg; g.fillRect(x - body / 2, y1, body, Math.max(1, y2 - y1)); g.strokeRect(x - body / 2, y1, body, Math.max(0.5, y2 - y1)); }
      else g.fillRect(x - body / 2, y1, body, Math.max(1, y2 - y1));
    }

    // signal marks: triangles above (sell) or below (buy) the candle
    this.hits = [];
    for (const m of this.marks) {
      const i = this.index(m.t - 1); if (i < i0 || i > i1) continue;
      const b = this.bars[i], x = X(i + 0.5), buy = m.side > 0, y = buy ? Y(b[3]) + 11 : Y(b[2]) - 11, on = T && T.id === m.id, s = on ? 8 : 6;
      g.globalAlpha = m.quiet && !on ? 0.55 : 1; g.fillStyle = buy ? C.up : C.dn; g.beginPath();
      g.moveTo(x, y + (buy ? -s : s)); g.lineTo(x - s, y + (buy ? s * 0.7 : -s * 0.7)); g.lineTo(x + s, y + (buy ? s * 0.7 : -s * 0.7)); g.closePath(); g.fill();
      if (on) { g.strokeStyle = C.ink; g.lineWidth = 1.5; g.stroke(); }
      g.globalAlpha = 1; this.hits.push({ x, y, mark: m });
    }
    const tag = (s, x, y, c, align = "left") => { g.textAlign = align; const tw = g.measureText(s).width, x0 = align === "left" ? x : x - tw; g.globalAlpha = 0.86; g.fillStyle = C.bg; g.fillRect(x0 - 4, y - 8, tw + 8, 16); g.globalAlpha = 1; g.fillStyle = c; g.fillText(s, x, y); };
    if (keyLabel) tag("Daily key level", Math.min(keyLabel.x, w - 90), keyLabel.y - 11, C.key);
    if (T) {
      const xb = Math.max(X(tb), X(ta) + 24), xl = Math.min(w - 6, xb + 6), out = xb + 150 < w; let used = [];
      for (const [s, p] of [["Entry", T.e], ["Stop", T.trail ? T.stop : T.sl], ...(T.trail ? [] : T.tp1 === T.tp2 ? [["Target", T.tp2]] : [["Target 1", T.tp1], ["Target 2", T.tp2]])]) {
        let y = Math.max(9, Math.min(h - 9, Y(p))); while (used.some((u) => Math.abs(u - y) < 16)) y += p >= T.e ? -16 : 16; used.push(y);
        tag(`${s} ${this.num(p)}`, out ? xb + 8 : xl, y, C.ink, out ? "left" : "right");
      }
    }
    g.restore();

    // last price
    const last = this.bars[this.bars.length - 1], yl = Y(last[4]);
    if (yl > 0 && yl < h) {
      g.strokeStyle = C.soft; g.setLineDash([2, 3]); g.lineWidth = 1; g.beginPath(); g.moveTo(0, yl); g.lineTo(w, yl); g.stroke(); g.setLineDash([]);
      g.fillStyle = C.ink; g.fillRect(w + 2, yl - 10, AXIS_W - 4, 20); g.fillStyle = C.bg; g.textAlign = "left"; g.fillText(this.num(last[4]), w + 8, yl);
    }

    // crosshair and the numbers of one candle
    if (this.cross && this.cross.x < w && this.cross.y < h) {
      const i = Math.max(i0, Math.min(i1, Math.floor(left + this.cross.x / bw))), b = this.bars[i], x = Math.round(X(i + 0.5)) + 0.5;
      g.strokeStyle = C.soft; g.lineWidth = 1; g.beginPath(); g.moveTo(x, 0); g.lineTo(x, h); g.moveTo(0, this.cross.y); g.lineTo(w, this.cross.y); g.stroke();
      const p = hi - (this.cross.y / h) * (hi - lo); g.fillStyle = C.soft; g.fillRect(w + 2, this.cross.y - 10, AXIS_W - 4, 20); g.fillStyle = C.bg; g.textAlign = "left"; g.fillText(this.num(p), w + 8, this.cross.y);
      this.say?.(`${fmtBoth.format(b[0]).replace(",", "")}  ·  open ${this.num(b[1])}  high ${this.num(b[2])}  low ${this.num(b[3])}  close ${this.num(b[4])}`);
    } else this.say?.("");
  }
}
