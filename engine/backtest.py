"""Tests every method on the full price history and writes docs/scores.json for the web page and the alerts.
  python -m engine.backtest          needs cache/NAS100.json and cache/XAUUSD.json (15-minute candles, see engine/history.py)"""
import json
import pathlib
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace

from .bars import H, L, T, ms, utc
from .methods import METHODS, candles, signals, trades
from .stats import COST, between, results, summary
from .trade import DAY, play

ROOT = pathlib.Path(__file__).resolve().parent.parent
MARKS = ["at least 100 trades", "at least +0.15R per trade", "profit factor at least 1.2", "still positive with double costs",
         "2025–2026 positive with profit factor at least 1.1", "still positive when entered one candle late",
         "still positive when every fill is judged strictly"]

NOTE = ("The marks, for 2019–2024 after costs: " + "; ".join(f"({i}) {m}" for i, m in enumerate(MARKS, 1)) + ". The first six were fixed before the test. "
        "The seventh came after the first results, as an extra safety check, and looks at 2019–2026. A version must pass all of them.")


def load(market):
    return [tuple(b) for b in json.loads((ROOT / "cache" / f"{market}.json").read_text())]


def strict(m, bars):
    """The unkind version of the same trades. An order or a target counts only when the price goes one full cost beyond it,
    a candle that touches both the cancel price and the entry counts as no trade, and every night costs 0.02% of the price."""
    if "walk" in m:
        return results(trades(m, bars, mode="strict"), m["market"])
    g, keep = COST[m["market"]], []
    for s in signals(m, bars):
        for b in bars[s.i + 1:] if s.kind == "limit" else ():
            fill = s.entry * (1 - s.side * g)
            hit = b[L] <= fill if s.side > 0 else b[H] >= fill
            gone = b[H] >= s.cancel if s.side > 0 else b[L] <= s.cancel
            if hit or gone or b[T] >= s.expires:
                if not (hit and gone and b[T] < s.expires):
                    keep.append(s)
                break
        else:
            keep.append(s)
    real, moved, out = {s.id: s for s in keep}, [], []
    for s in keep:
        moved.append(replace(s, entry=s.entry * (1 - s.side * g) if s.kind == "limit" else s.entry, tp1=s.tp1 + s.side * g * s.entry, tp2=s.tp2 + s.side * g * s.entry))
    for s, o in play(moved, bars, one_per_day=m.get("one_per_day", False)):
        if o["r"] is None or o["end"] is None:
            continue
        z = real[s.id]
        r1, r2, seen = abs(z.tp1 - z.entry) / z.risk, abs(z.tp2 - z.entry) / z.risk, o["r"] * s.risk / z.risk
        r = {"tp2": (r1 + r2) / 2, "tp1_be": r1 / 2, "tp1_stop": r1 / 2 - 0.5, "time": seen}.get(o["status"], min(-1.0, seen))
        nights = (o["end"] - 22 * 3_600_000) // DAY - (o["filled"] - 22 * 3_600_000) // DAY
        out.append(dict(t=s.t, side=s.side, status=o["status"], r=r - (g + nights * 0.0002) * z.entry / z.risk))
    return out


def curve(tr):
    """Running total in R, one point per month."""
    out, total, month = [[ms(2019, 1, 1), 0]], 0.0, None
    for x in sorted(between(tr, 2019, 2026), key=lambda x: x["t"]):
        d = utc(x["t"])
        total += x["r"]
        point = [ms(d.year + d.month // 12, d.month % 12 + 1, 1), round(total, 1)]
        if (d.year, d.month) == month:
            out[-1] = point
        else:
            out.append(point)
            month = (d.year, d.month)
    return out


def test(mid):
    m = next(x for x in METHODS if x["id"] == mid)
    bars = candles(load(m["market"]), m["tf"])
    tr = trades(m, bars)
    r1, r2, r3 = results(tr, m["market"]), results(tr, m["market"], 2.0), results(trades(m, bars, late=1), m["market"])
    main, fresh, twice, late = summary(between(r1, 2019, 2024)), summary(between(r1, 2025, 2026)), summary(between(r2, 2019, 2024)), summary(between(r3, 2019, 2024))
    r4 = strict(m, bars)
    hard = summary(between(r4, 2019, 2026))
    ok = [main["n"] >= 100, main["avg"] >= 0.15, main["pf"] >= 1.2, twice["avg"] > 0, fresh["avg"] > 0 and fresh["pf"] >= 1.1, late["avg"] > 0, hard["avg"] > 0]
    return dict(id=mid, market=m["market"], name=m["name"], main=main, fresh=fresh, twice=twice, late=late, strict=hard, all=summary(between(r1, 2019, 2026)), marks=ok, **{"pass": all(ok)}, curve=curve(r1), curve_strict=curve(r4),
                years={y: summary(between(r1, y, y)) for y in range(2019, 2027)})


def main():
    with ProcessPoolExecutor(5) as ex:
        out = list(ex.map(test, [m["id"] for m in METHODS]))
    good, near = [x for x in out if x["pass"]], max(out, key=lambda x: (sum(x["marks"]), x["main"]["avg"]))
    name = lambda x: f"{'Gold' if x['market'] == 'XAUUSD' else 'Nasdaq'}: {x['name']}"
    on = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))["alert_methods"]
    said = [f"{name(x)} ({sum(x['marks'])} of {len(MARKS)} marks)" for x in out if x["id"] in on]
    verdict = (f"{len(good)} of {len(out)} versions passed all marks: " + ", ".join(name(x) for x in good) + "." if good
               else f"Not yet. None of the {len(out)} versions passed all {len(MARKS)} marks, so nothing here is ready for real money. "
                    f"The closest is {name(near)}. It misses: {', '.join(k for k, v in zip(MARKS, near['marks']) if not v)}.")
    if said:
        verdict += f" Practice alerts for a demo account are on for {' and '.join(said)}."
    (ROOT / "docs" / "scores.json").write_text(json.dumps(dict(verdict=verdict, methods=out,
        marks_text=NOTE), separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(f"{'version':22}{'n':>6}{'win%':>6}{'avgR':>7}{'PF':>6}{'2xcost':>8}{'late':>7}{'2025-26':>9}{'(n)':>6}{'PF':>6}{'streak':>7}  marks")
    for x in out:
        a, b = x["main"], x["fresh"]
        print(f"{x['id']:22}{a['n']:6}{a['win']:6.1f}{a['avg']:+7.3f}{a['pf']:6.2f}{x['twice']['avg']:+8.3f}{x['late']['avg']:+7.3f}{b['avg']:+9.3f}{b['n']:6}{b['pf']:6.2f}{x['all']['streak']:7}  "
              + "".join("✓" if k else "✗" for k in x["marks"]) + ("  PASSED" if x["pass"] else ""))
    print(verdict)
    write_results(out, verdict)


def write_results(out, verdict):
    """RESULTS.md: the same numbers as the page, as a table that anybody can read on GitHub."""
    first, last, count = {}, {}, {}
    for k in ("NAS100", "XAUUSD"):
        b = load(k)
        first[k], last[k], count[k] = utc(b[0][0]).date(), utc(b[-1][0]).date(), len(b)
    f = lambda v: f"{v:+.2f}".replace("-", "−")
    label = lambda x: f"{'Gold' if x['market'] == 'XAUUSD' else 'Nasdaq'}: {x['name']}"
    t = ["# Test results", "", verdict, "", "All numbers are after costs (gold 0.015% of the price per trade, Nasdaq 0.01%). R = the money risked on one trade.",
         "If one candle touches the stop and a target, it counts as a loss.", "",
         NOTE, "",
         "| Method | Trades 2019–2024 | Wins | R per trade | Profit factor | Double costs | One candle late | Strict fills | Trades 2025–2026 | R per trade | Profit factor | Marks |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for x in out:
        a, b = x["main"], x["fresh"]
        t += [f"| {label(x)} | {a['n']} | {a['win']:.0f}% | {f(a['avg'])} | {a['pf']:.2f} | {f(x['twice']['avg'])} | {f(x['late']['avg'])} | {f(x['strict']['avg'])} | {b['n']} | {f(b['avg'])} | {b['pf']:.2f} | {''.join('✓' if k else '✗' for k in x['marks'])} |"]
    t += ["", "## R per trade, year by year", "", "| Method | " + " | ".join(str(y) for y in range(2019, 2027)) + " |", "|---|" + "---:|" * 8]
    for x in out:
        t += [f"| {label(x)} | " + " | ".join(f(x["years"][y]["avg"]) if x["years"][y]["n"] else "–" for y in range(2019, 2027)) + " |"]
    t += ["", "## How \"Gap, stricter\" was found", "",
          "After the posted Nasdaq method failed, I tried 44 versions to find something better: 40 for the Nasdaq gap (5 exits x 4 directions x 2 volatility settings; two of them are the posted method itself, with and without the key level) and 4 for gold on 4-hour candles.",
          "The best one was chosen with the years 2019–2022 only. The years 2023–2026 had no vote. With so many tries, a part of any good result is luck, so read its numbers with care.", "",
          "\"Strict fills\": an order or a target counts only when the price goes one full cost beyond it, a candle that touches both the cancel price and the entry counts as no trade, and every night costs 0.02% of the price."]
    t += ["", "## How the two methods with a moving stop were found", "",
          "On 25 December 2026 I tested 77 more versions, with fixed plans written before each result: ideas from published studies (London breakout, opening range, momentum of the day, slow trend) and popular 30-minute rules (key level retest, order blocks, gaps, sweeps, pin bars).",
          "In each family the winner was chosen with 2019–2022 only. \"Slow trend\" for gold and \"Momentum of the day\" for Nasdaq are two of these winners. Both miss one mark. The popular 30-minute rules lost money after costs in 27 of 28 versions.",
          "Together with the earlier 44 versions this is a lot of tries, so expect worse results in real life than in the table."]
    t += ["", "## Data", ""] + [f"- {'Gold' if k == 'XAUUSD' else 'Nasdaq 100'}: {count[k]:,} candles of 15 minutes, {first[k]} to {last[k]}, bid price.".replace(",", " ", 1) for k in first]
    t += ["- Overnight fees are only in the strict version. Worse prices in fast markets, beyond the cost above, are not included.", ""]
    (ROOT / "RESULTS.md").write_text("\n".join(t), encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
