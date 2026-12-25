"""Honest numbers for a list of trades: after costs, in units of risk (R)."""
from .bars import utc

COST = {"XAUUSD": 0.00015, "NAS100": 0.0001}          # share of the price per round trip (spread + slippage)


def results(trades, market, cost_x=1.0):
    """Closed trades only. Every trade pays the cost once."""
    return [dict(t=s.t, side=s.side, r=o["r"] - cost_x * COST[market] * s.entry / s.risk, status=o["status"])
            for s, o in trades if o["r"] is not None and o["end"] is not None]


def summary(tr):
    if not tr:
        return dict(n=0, win=0.0, avg=0.0, pf=0.0, dd=0.0, streak=0, total=0.0)
    r = [x["r"] for x in tr]
    up, dn = sum(x for x in r if x > 0), -sum(x for x in r if x < 0)
    eq = peak = dd = 0.0
    st = worst = 0
    for x in r:
        eq += x
        peak = max(peak, eq)
        dd = min(dd, eq - peak)
        st = st + 1 if x <= 0 else 0
        worst = max(worst, st)
    return dict(n=len(r), win=100 * sum(x > 0 for x in r) / len(r), avg=sum(r) / len(r), pf=up / dn if dn else 99.0,
                dd=dd, streak=worst, total=sum(r))


def between(tr, a, b):
    """Trades from year a up to and including year b."""
    return [x for x in tr if a <= utc(x["t"]).year <= b]
