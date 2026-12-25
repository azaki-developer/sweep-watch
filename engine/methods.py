"""All methods with their fixed settings. Change a number here only together with a new backtest."""
from .bars import MIN, T, resample
from .rules import crt, fvg, sweep
from .trade import play
from .trail import momentum, trend

METHODS = [
    dict(id="gold-trend", market="XAUUSD", tf=15, name="Slow trend", walk=trend, args={}),
    dict(id="nas-momentum", market="NAS100", tf=15, name="Momentum of the day", walk=momentum, args={}),
    dict(id="nas-gap", market="NAS100", tf=15, name="Gap with the trend", rule=fvg, args=dict(hours=(10, 15), min_gap_atr=0.01), one_per_day=True),
    dict(id="nas-gap-plus", market="NAS100", tf=15, name="Gap, stricter", rule=fvg, args=dict(hours=(10, 15), min_gap_atr=0.01, tp=(3.0, 3.0), ema2=800, busy=480),
         one_per_day=True, bias=True),
    dict(id="gold-crt-15", market="XAUUSD", tf=15, name="CRT 15 min", rule=crt, args={}),
    dict(id="gold-crt-60", market="XAUUSD", tf=60, name="CRT 1 hour", rule=crt, args={}),
    dict(id="gold-sweep-15", market="XAUUSD", tf=15, name="Sweep 15 min", rule=sweep, args={}),
    dict(id="gold-sweep-60", market="XAUUSD", tf=60, name="Sweep 1 hour", rule=sweep, args={}),
]
METHODS += [{**m, "id": m["id"] + "-kl", "name": m["name"] + " + key level", "bias": True} for m in list(METHODS) if "rule" in m and not m.get("bias")]
BY_ID = {m["id"]: m for m in METHODS}


def candles(bars15, tf):
    """Finished candles only: the last big candle is dropped while it is still growing."""
    if tf == 15:
        return bars15
    big = resample(bars15, tf)
    if big and big[-1][T] + tf * MIN > bars15[-1][T] + 15 * MIN:
        big.pop()
    return big


def signals(m, bars):
    """bars = finished candles of the method's own size."""
    sig = m["rule"](bars, m["market"], m["tf"], **m["args"])
    return [s for s in sig if s.with_bias] if m.get("bias") else sig


def trades(m, bars, late=0, mode=None):
    """Returns [(signal, outcome)]. Methods with a moving stop walk through the candles themselves."""
    if "walk" in m:
        return m["walk"](bars, m["market"], mode=mode or ("late" if late else "base"), **m["args"])
    return play(signals(m, bars), bars, one_per_day=m.get("one_per_day", False), late=late)
