"""The live check.
  python -m engine.scan                         look only, print what it sees
  python -m engine.scan --send --runner pc      send new alerts to Telegram
  python -m engine.scan --publish               update the numbers of the web page
  python -m engine.scan --at "2026-12-22 17:31" pretend it is that moment (UTC). Shows the alerts of all methods, sends nothing"""
import argparse
import bisect
import datetime as dt
import json
import pathlib
import sys
import time
from zoneinfo import ZoneInfo

from . import feed, shared, telegram
from .bars import C, MIN, T, key_levels, ms
from .methods import METHODS, candles, trades
from .stats import COST

ROOT = pathlib.Path(__file__).resolve().parent.parent
PL, NY = ZoneInfo("Europe/Warsaw"), ZoneInfo("America/New_York")
MARKET = {"XAUUSD": "Gold", "NAS100": "Nasdaq"}
SHOW_DAYS = 12


def pl(t, fmt="%H:%M"):
    return dt.datetime.fromtimestamp(t / 1000, PL).strftime(fmt)


def num(x, market):
    return f"{x:,.{2 if market == 'XAUUSD' else 1}f}".replace(",", " ")


def net(s, o):
    """Result after costs, in R."""
    return None if o["r"] is None else o["r"] - COST[s.market] * s.entry / s.risk


def signals_now(bars15, market):
    """Every method on this market: list of (method, signal, outcome), newest last."""
    out = []
    for m in METHODS:
        if m["market"] == market:
            out += [(m, s, o) for s, o in trades(m, candles(bars15, m["tf"]))]
    return sorted(out, key=lambda x: x[1].t)


def known(bars, t):
    """When could you really act on something that happened at the close t? Before a break that is the first candle after it."""
    i = bisect.bisect_left(bars, (t,))
    return t if i == len(bars) or i and bars[i - 1][T] + 15 * MIN >= t else bars[i][T] + 15 * MIN


def session_end(t):
    """16:00 in New York on the day of t."""
    return int(dt.datetime.fromtimestamp(t / 1000, NY).replace(hour=16, minute=0, second=0, microsecond=0).timestamp() * 1000)


def plan(m, s, n):
    """The lines about the exit."""
    if "walk" in m:
        day = m["id"] == "nas-momentum"
        return ["No fixed target. The stop follows the price: I write to you every time it moves.",
                f"Close everything at {pl(session_end(s.t - 1))} at the latest." if day else "A trade like this can stay open for days or weeks."]
    if s.tp1 == s.tp2:
        return [f"Target {n(s.tp2)}: close everything"]
    return [f"Target 1 {n(s.tp1)}: close half" + (", move the stop to your entry" if s.be else ", leave the stop where it is"), f"Target 2 {n(s.tp2)}: close the rest"]


def text_new(m, s, o, now, price, score):
    k, buy, n = s.market, s.side > 0, lambda x: num(x, s.market)
    age = max(0, round((now - s.t) / MIN))
    lines = [f"{'🔼' if buy else '🔻'} <b>{'BUY' if buy else 'SELL'} {MARKET[k]}</b> · {'limit order' if s.kind == 'limit' else 'at market price'}", m["name"], "",
             f"Entry <b>{n(s.entry)}</b>", f"Stop {n(s.sl)} ({n(s.risk)} away)",
             *plan(m, s, n), ""]
    if k == "XAUUSD":
        lines += [f"With 0.01 lot (1 ounce) you risk about {s.risk:,.0f} USD.".replace(",", " "), ""]
    if s.kind == "limit":
        lines += [f"Delete the order at {pl(s.expires)}, or if price touches {n(s.cancel)} before it fills."]
        if o["status"] != "waiting":
            lines += ["⚠️ Price already moved there while this message was on its way. Don't chase it."]
    elif s.side * (price - s.entry) > 0.3 * s.risk or s.side * (price - s.sl) <= 0:
        lines += ["⚠️ Price has already moved away from the entry. Don't chase it."]
    lines += [("✅ Same direction as" if s.with_bias else "⚠️ Against") + f" the daily key level {n(s.kld)}",
              f"Price now {n(price)} · signal is {age} min old" if age < 120 else f"Price now {n(price)} · signal is from {pl(s.t, '%a %d %b %H:%M')}, the market was closed after it", "",
              "Prices are from Dukascopy. If your broker shows a different price right now, shift every level by that difference."]
    if score:
        a = score["all"]
        if not score["pass"]:
            lines += [f"🧪 <b>Practice only, demo account.</b> It has {sum(score['marks'])} of {len(score['marks'])} marks, so it did not pass my test."]
        lines += [f"Test 2019–2026: {a['n']} trades, {a['win']:.0f}% wins, {a['avg']:+.2f}R per trade after costs, longest losing run {a['streak']}."]
    return "\n".join(lines + ["This is a signal from my own test, not advice."])


NEWS = dict(move="🔧 Move the stop to <b>{stop}</b>.", trail="🏁 Price reached the moved stop. Trade finished: {r:+.1f}R after costs.", day="⏱ The New York session is over. Close the trade: {r:+.1f}R after costs.",
            filled="📍 Order filled at {e}. Stop {sl}.", tp1="🎯 Target 1 reached. Close half{be}.", tp2="🏁 Target 2 reached. Trade finished: {r:+.1f}R after costs.",
            target="🏁 Target reached. Trade finished: {r:+.1f}R after costs.", stop="🛑 Stop hit. Trade finished: {r:+.1f}R after costs.", be="↩️ Price came back to the entry. The rest is closed: {r:+.1f}R after costs.",
            cancelled="✖️ Price ran away first. Delete the order at {e}.", expired="⌛ Time is up. Delete the order at {e}.",
            replaced="🔁 A newer gap replaces this one. Delete the order at {e}.", time="⏱ Open too long. Close the rest: {r:+.1f}R after costs.")


def alerts(rows, allowed, now, newest, price, scores, bars):
    """All messages that are due: (id, text). Only events from the last `newest` minutes."""
    out = []
    for m, s, o in rows:
        if m["id"] not in allowed:
            continue
        practice = "" if scores.get(m["id"], {}).get("pass", True) else "🧪 Practice · "
        head = f"{practice}<b>{'BUY' if s.side > 0 else 'SELL'} {MARKET[s.market]}</b> from {pl(s.t, '%d %b %H:%M')} · {m['name']}\n"
        if now - known(bars, s.t) <= newest * MIN:
            out.append((s.t, f"{s.id}:new", text_new(m, s, o, now, price, scores.get(m["id"]))))
        for kind, t in o["events"]:
            seen = t + m["tf"] * MIN
            if now - seen <= newest * MIN:
                out.append((seen, f"{s.id}:{kind}", head + NEWS["target" if kind == "tp2" and s.tp1 == s.tp2 else kind].format(e=num(s.entry, s.market), sl=num(s.sl, s.market), r=net(s, o) or 0, be=" and move the stop to your entry" if s.be else "")))
        if o.get("moves") and o["end"] is None and now - known(bars, o["moves"][-1][0]) <= newest * MIN:      # only the newest stop counts
            t, stop = o["moves"][-1]
            out.append((t, f"{s.id}:move-{t // MIN}", head + NEWS["move"].format(stop=num(stop, s.market))))
    return [(i, x) for _, i, x in sorted(out)]


def page_data(bars, rows, now, always=()):
    """The part the web page needs for one market."""
    since = now - SHOW_DAYS * 86_400_000
    b, kl = [x for x in bars if x[T] >= since], key_levels(bars)
    days = {}
    for x, k in zip(bars, kl):
        if x[T] >= since and k:
            days.setdefault(x[T] // 86_400_000, [x[T] // 86_400_000 * 86_400_000, round(k["p"], 2), round(k["high"], 2), round(k["low"], 2)])
    sig = [dict(id=f"{m['id']}:{s.id}", m=m["id"], side=s.side, t=s.t, e=round(s.entry, 2), sl=round(s.sl, 2), tp1=round(s.tp1, 2), tp2=round(s.tp2, 2), kind=s.kind,
                cancel=round(s.cancel, 2), expires=s.expires, status=o["status"], r=None if o["r"] is None else round(net(s, o), 2), end=o["end"], ev=o["events"], bias=s.with_bias,
                info={k: round(v, 3) for k, v in s.info.items() if isinstance(v, (int, float))},
                **(dict(trail=1, stop=round(o["stop"], 2), moves=[[t, round(v, 2)] for t, v in o["moves"]]) if "moves" in o else {}))
           for m, s, o in rows if s.t >= since or m["id"] in always and (o["end"] is None or o["end"] >= since)]
    return dict(bars=[[x[T], *(round(v, 2) for v in x[1:])] for x in b], days=list(days.values()), signals=sig)


def main(args=None):
    a = argparse.ArgumentParser()
    a.add_argument("--send", action="store_true")
    a.add_argument("--publish", action="store_true")
    a.add_argument("--runner", default="github", choices=("github", "pc"))
    a.add_argument("--at")
    a.add_argument("--save")
    a = a.parse_args(args)
    if a.at and (a.send or a.publish):
        sys.exit("--at is only for looking, not for --send or --publish")
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    sf = ROOT / "docs" / "scores.json"
    scores = {x["id"]: x for x in json.loads(sf.read_text(encoding="utf-8"))["methods"]} if sf.exists() else {}
    now = ms(*map(int, a.at.replace("-", " ").replace(":", " ").split())) if a.at else int(time.time() * 1000)
    data, due, trouble = {}, [], []
    for i, market in enumerate(MARKET):
        if i:
            time.sleep(2)
        try:
            bars = feed.latest(market, now)
        except RuntimeError as e:
            trouble.append(str(e))
            print("PROBLEM:", e)
            continue
        rows = signals_now(bars, market)
        data[market] = page_data(bars, rows, now, cfg["alert_methods"])
        due += alerts(rows, [m["id"] for m in METHODS] if a.at else cfg["alert_methods"], now, cfg["newest_minutes"][a.runner], bars[-1][C], scores, bars)
        print(f"{MARKET[market]}: {len(bars)} candles, last closed {pl(bars[-1][T] + 15 * MIN, '%d %b %H:%M')} Polish time, price {num(bars[-1][C], market)}, "
              f"{len(data[market]['signals'])} signals in {SHOW_DAYS} days")
    print(len(due), "alerts due")
    if a.save:
        pathlib.Path(a.save).write_text(json.dumps(dict(made=now, alerts=cfg["alert_methods"], markets=data), separators=(",", ":")), encoding="utf-8")
    if a.publish and data:
        shared.publish({"data.json": json.dumps(dict(made=now, trouble=trouble, alerts=cfg["alert_methods"], markets=data), separators=(",", ":")).encode()})
        print("web page numbers updated")
    if due and not a.send:
        for _, x in due:
            print("-" * 60 + "\n" + x)
    failed = 0
    if due and a.send and not all(telegram.keys()):
        print("No Telegram keys here, so nothing is sent or marked.")
    elif due and a.send:
        q0, q1 = cfg["quiet_hours_polish_time"]
        h = dt.datetime.fromtimestamp(now / 1000, PL)
        h = h.hour + h.minute / 60
        texts = dict(due)
        for i in shared.claim([i for i, _ in due]):
            try:
                telegram.send(texts[i] + (f'\n<a href="{cfg["page"]}">Open the chart</a>' if i.endswith(":new") else ""), quiet=h >= q0 or h < q1 or ":move-" in i)
                print("sent", i)
            except RuntimeError as e:
                print("NOT sent", i, "-", e)
                shared.release([i])
                failed += 1
    return 1 if failed or trouble and not data else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
