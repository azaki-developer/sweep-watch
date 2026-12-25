"""Candles and small helpers. A candle is a tuple (t, open, high, low, close), t = opening time in ms, UTC."""
import datetime as dt

UTC = dt.timezone.utc
MIN = 60_000
T, O, H, L, C = range(5)


def utc(ms):
    return dt.datetime.fromtimestamp(ms / 1000, UTC)


def ms(*a):
    return int(dt.datetime(*a, tzinfo=UTC).timestamp() * 1000)


def resample(bars, minutes):
    """Bigger candles from small ones. Every big candle starts on a round time (UTC)."""
    step, out = minutes * MIN, []
    for b in bars:
        k = b[T] - b[T] % step
        if out and out[-1][T] == k:
            p = out[-1]
            out[-1] = (k, p[O], max(p[H], b[H]), min(p[L], b[L]), b[C])
        else:
            out.append((k, b[O], b[H], b[L], b[C]))
    return out


def ema(bars, n):
    """EMA of the closes. The first n values are None (not enough history)."""
    k, e, out = 2 / (n + 1), None, []
    for i, b in enumerate(bars):
        e = b[C] if e is None else e + k * (b[C] - e)
        out.append(e if i >= n else None)
    return out


def atr(bars, n=14):
    """Average true range, simple mean of the last n candles. None while there is not enough history."""
    tr, out, s = [], [], 0.0
    for i, b in enumerate(bars):
        x = b[H] - b[L] if i == 0 else max(b[H], bars[i - 1][C]) - min(b[L], bars[i - 1][C])
        tr.append(x)
        s += x
        if i >= n:
            s -= tr[i - n]
        out.append(s / n if i >= n - 1 else None)
    return out


def key_levels(bars):
    """Daily key level for every candle: (high + low + close) / 3 of the last full weekday (UTC days).
    Sunday evening candles use Friday's level, like the published examples."""
    days, order = {}, []
    for b in bars:
        d = b[T] // 86_400_000
        if d not in days:
            days[d] = [b[H], b[L], b[C]]
            order.append(d)
        else:
            q = days[d]
            q[0], q[1], q[2] = max(q[0], b[H]), min(q[1], b[L]), b[C]
    level, last = {}, None
    for d in order:
        level[d] = last
        if (d + 3) % 7 < 5:                      # 1970-01-01 was a Thursday, so (d + 3) % 7 == 0 is Monday
            h, l, c = days[d]
            last = dict(p=(h + l + c) / 3, high=h, low=l, close=c)
    return [level[b[T] // 86_400_000] for b in bars]
