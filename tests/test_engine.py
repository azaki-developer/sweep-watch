"""Automatic checks. They need no internet and no price files:  python -m unittest"""
import datetime as dt
import json
import pathlib
import random
import re
import subprocess
import unittest

from engine import scan
from engine.bars import C, H, L, MIN, O, T, ms, utc
from engine.methods import BY_ID, METHODS, trades
from engine.trail import NY, momentum, short_days, trend

ROOT = pathlib.Path(__file__).resolve().parent.parent
Q = 15 * MIN


def prices(start, days, price, seed, drift=0.0):
    """Made-up candles with the real opening hours: closed from Friday 22:00 to Sunday 23:00 UTC and 22:00 to 23:00 every day."""
    r, out, t = random.Random(seed), [], start
    while t < start + days * 86_400_000:
        d = utc(t)
        if d.weekday() < 5 and d.hour != 22 and not (d.weekday() == 4 and d.hour > 22) or d.weekday() == 6 and d.hour == 23:
            o, path = price, [price]
            for _ in range(4):
                path.append(path[-1] * (1 + r.gauss(drift, 0.0007)))
            price = path[-1]
            out.append((t, o, max(path), min(path), price))
        t += Q
    return out


GOLD = prices(ms(2026, 1, 5), 130, 3000.0, 3, 0.00002)
NAS = prices(ms(2026, 1, 5), 130, 20000.0, 4)


def view(list_, until):
    """What was known at a moment: entries, and the exits and stop moves up to then."""
    return [(s.t, round(s.entry, 4), round(s.sl, 4), [m for m in o["moves"] if m[0] <= until], o["end"] if o["end"] and o["end"] + Q <= until else None) for s, o in list_ if s.t <= until]


class Rules(unittest.TestCase):
    def test_there_are_trades(self):
        self.assertGreater(len(trend(GOLD, "XAUUSD")), 5)
        self.assertGreater(len(momentum(NAS, "NAS100")), 10)

    def test_no_look_into_the_future(self):
        """The live check sees only the past. It must find exactly what the full history finds later."""
        for rule, bars, market in ((trend, GOLD, "XAUUSD"), (momentum, NAS, "NAS100")):
            full, r = rule(bars, market), random.Random(1)
            for cut in r.sample(range(len(bars) // 3, len(bars)), 60):
                now = bars[cut - 1][T] + Q
                a, b = view(rule(bars[:cut], market), now), view(full, now)
                # a candle before a break is finished only when the next one starts
                b = [x for x in b if scan.known(bars, x[0]) <= now]
                b = [(*x[:3], [m for m in x[3] if scan.known(bars, m[0]) <= now], x[4]) for x in b]
                self.assertEqual(a, b, f"{rule.__name__} at {utc(now)}")

    def test_stop_only_moves_in_favour(self):
        for s, o in trend(GOLD, "XAUUSD") + momentum(NAS, "NAS100"):
            stops = [s.sl] + [v for _, v in o["moves"]]
            self.assertEqual(stops, sorted(stops, reverse=s.side < 0))
            self.assertGreater(s.side * (s.entry - s.sl), 0)

    def test_momentum_stays_inside_the_session(self):
        for s, o in momentum(NAS, "NAS100"):
            end = scan.session_end(s.t - 1)
            self.assertLess(s.t, end)
            if o["end"]:
                self.assertLess(o["end"], end)

    def test_short_days(self):
        for d in ((2026, 12, 24), (2026, 12, 25), (2026, 11, 26), (2026, 11, 27), (2026, 4, 3), (2026, 7, 3), (2027, 1, 1), (2027, 1, 18), (2027, 3, 26)):
            self.assertIn(dt.date(*d), short_days(d[0]))
        for d in ((2026, 12, 28), (2026, 12, 31), (2027, 1, 4)):
            self.assertNotIn(dt.date(*d), short_days(d[0]))


class Alerts(unittest.TestCase):
    score = {m["id"]: dict(marks=[True] * 6 + [False], all=dict(n=100, win=40, avg=.3, streak=9), **{"pass": False}) for m in METHODS}

    def due(self, mid, bars, now, newest=25):
        m, past = BY_ID[mid], [b for b in bars if b[T] + Q <= now]
        rows = [(m, s, o) for s, o in trades(m, past)]
        return scan.alerts(rows, [mid], now, newest, past[-1][C], self.score, past)

    def test_every_step_is_told_once(self):
        """Play the market candle by candle, like the live check does."""
        for mid, bars in (("gold-trend", GOLD), ("nas-momentum", NAS)):
            sent, part = {}, bars[-2600:]
            for b in part:
                for i, text in self.due(mid, bars, b[T] + Q + MIN):
                    sent.setdefault(i, text)
            full = [(s, o) for s, o in trades(BY_ID[mid], bars) if s.t > part[0][T] + Q]
            self.assertTrue(full)
            for s, o in full:
                if scan.known(bars, s.t) > bars[-1][T] + Q:
                    continue
                self.assertIn("Practice only", sent[f"{s.id}:new"])
                self.assertIn("No fixed target", sent[f"{s.id}:new"])
                if o["end"]:
                    self.assertIn(f"{s.id}:{o['status']}", sent)

    def test_not_allowed_means_silent(self):
        m = BY_ID["gold-trend"]
        self.assertEqual(scan.alerts([(m, s, o) for s, o in trades(m, GOLD)], [], GOLD[-1][T], 10 ** 6, 1.0, self.score, GOLD), [])

    def test_signal_before_the_weekend_waits_for_the_opening(self):
        i = next(i for i in range(1, len(GOLD)) if GOLD[i][T] - GOLD[i - 1][T] > 86_400_000)
        self.assertEqual(scan.known(GOLD, GOLD[i - 1][T] + 2 * Q), GOLD[i][T] + Q)
        self.assertEqual(scan.known(GOLD, GOLD[i - 1][T] + Q), GOLD[i - 1][T] + Q)


class Project(unittest.TestCase):
    def test_config(self):
        cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
        scores = {x["id"] for x in json.loads((ROOT / "docs/scores.json").read_text(encoding="utf-8"))["methods"]}
        self.assertEqual(set(BY_ID), scores, "run python -m engine.backtest again")
        self.assertLessEqual(set(cfg["alert_methods"]), set(BY_ID))

    def test_no_secret_in_the_project(self):
        names = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\n")
        self.assertNotIn("secrets.env", names)
        for n in filter(None, names):
            if (ROOT / n).exists():
                self.assertFalse(re.search(rb"\d{8,}:[\w-]{30,}", (ROOT / n).read_bytes()), f"{n} looks like it has a token inside")


if __name__ == "__main__":
    unittest.main()
