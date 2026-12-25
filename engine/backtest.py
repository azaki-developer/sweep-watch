"""Tests every method on the full price history and writes docs/scores.json for the web page and the alerts.
  python -m engine.backtest          needs cache/NAS100.json and cache/XAUUSD.json (15-minute candles, see engine/history.py)"""
import json
import pathlib
import sys
from concurrent.futures import ProcessPoolExecutor

from .bars import ms, utc
from .methods import METHODS, candles, trades
from .stats import between, results, summary

ROOT = pathlib.Path(__file__).resolve().parent.parent
MARKS = ["at least 100 trades", "at least +0.15R per trade", "profit factor at least 1.2", "still positive with double costs",
         "2025–2026 positive with profit factor at least 1.1", "still positive when entered one candle late"]


def load(market):
    return [tuple(b) for b in json.loads((ROOT / "cache" / f"{market}.json").read_text())]


def test(mid):
    m = next(x for x in METHODS if x["id"] == mid)
    bars = candles(load(m["market"]), m["tf"])
    tr = trades(m, bars)
    r1, r2, r3 = results(tr, m["market"]), results(tr, m["market"], 2.0), results(trades(m, bars, late=1), m["market"])
    main, fresh, twice, late = summary(between(r1, 2019, 2024)), summary(between(r1, 2025, 2026)), summary(between(r2, 2019, 2024)), summary(between(r3, 2019, 2024))
    ok = [main["n"] >= 100, main["avg"] >= 0.15, main["pf"] >= 1.2, twice["avg"] > 0, fresh["avg"] > 0 and fresh["pf"] >= 1.1, late["avg"] > 0]
    curve, total, month = [[ms(2019, 1, 1), 0]], 0.0, None
    for x in between(r1, 2019, 2026):
        d = utc(x["t"])
        total += x["r"]
        point = [ms(d.year + d.month // 12, d.month % 12 + 1, 1), round(total, 1)]
        if (d.year, d.month) == month:
            curve[-1] = point
        else:
            curve.append(point)
            month = (d.year, d.month)
    return dict(id=mid, market=m["market"], name=m["name"], main=main, fresh=fresh, twice=twice, late=late, all=summary(between(r1, 2019, 2026)), marks=ok, **{"pass": all(ok)}, curve=curve,
                years={y: summary(between(r1, y, y)) for y in range(2019, 2027)})


def main():
    with ProcessPoolExecutor(5) as ex:
        out = list(ex.map(test, [m["id"] for m in METHODS]))
    good = [x for x in out if x["pass"]]
    name = lambda x: f"{'Gold' if x['market'] == 'XAUUSD' else 'Nasdaq'}: {x['name']}"
    verdict = (f"{len(good)} of {len(out)} versions passed all six marks: " + ", ".join(name(x) for x in good) + ". Only these may send alerts." if good
               else f"No. None of the {len(out)} versions passed all six marks, so none of them sends alerts. They stay here for practice.")
    (ROOT / "docs" / "scores.json").write_text(json.dumps(dict(verdict=verdict, methods=out,
        marks_text="Marks fixed before the test, for 2019–2024 after costs: " + "; ".join(MARKS) + ". A version must pass all six."), separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(f"{'version':22}{'n':>6}{'win%':>6}{'avgR':>7}{'PF':>6}{'2xcost':>8}{'late':>7}{'2025-26':>9}{'(n)':>6}{'PF':>6}{'streak':>7}  marks")
    for x in out:
        a, b = x["main"], x["fresh"]
        print(f"{x['id']:22}{a['n']:6}{a['win']:6.1f}{a['avg']:+7.3f}{a['pf']:6.2f}{x['twice']['avg']:+8.3f}{x['late']['avg']:+7.3f}{b['avg']:+9.3f}{b['n']:6}{b['pf']:6.2f}{x['all']['streak']:7}  "
              + "".join("✓" if k else "✗" for k in x["marks"]) + ("  PASSED" if x["pass"] else ""))
    print(verdict)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
