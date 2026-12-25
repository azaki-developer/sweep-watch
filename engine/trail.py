"""Two methods from published research. Both have no fixed target: the stop follows the price.
Each function reads finished 15-minute candles and returns [(signal, outcome)], like trade.play.
mode: base, late (you enter one candle later) or strict (worse entry price, and a fee for every night)."""
import datetime as dt
from functools import lru_cache
from zoneinfo import ZoneInfo

from .bars import C, H, L, MIN, O, T, atr, ema, key_levels, resample, utc
from .stats import COST
from .trade import DAY, Signal

NY = ZoneInfo("America/New_York")
QUARTER = 15 * MIN


@lru_cache(None)
def short_days(y):
    """Days on which the New York stock market is closed or closes early."""
    def nth(month, weekday, n):
        d = dt.date(y, month, 1)
        return d + dt.timedelta((weekday - d.weekday()) % 7 + 7 * (n - 1))
    seen = lambda d: d + dt.timedelta({5: -1, 6: 1}.get(d.weekday(), 0))          # Saturday -> Friday, Sunday -> Monday
    a, b, c = y % 19, y // 100, y % 100
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    q = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * q) // 451
    easter = dt.date(y, (h + q - 7 * m + 114) // 31, (h + q - 7 * m + 114) % 31 + 1)
    thanks, may31 = nth(11, 3, 4), dt.date(y, 5, 31)
    days = {nth(1, 0, 3), nth(2, 0, 3), easter - dt.timedelta(2), may31 - dt.timedelta(may31.weekday()), seen(dt.date(y, 7, 4)), dt.date(y, 7, 3), nth(9, 0, 1),
            thanks, thanks + dt.timedelta(1), dt.date(y, 12, 24), seen(dt.date(y, 12, 25))}
    if dt.date(y, 1, 1).weekday() != 5:
        days.add(seen(dt.date(y, 1, 1)))
    if y >= 2022:
        days.add(seen(dt.date(y, 6, 19)))
    return frozenset(days)


def _signal(market, name, side, i, t, e, sl, kl):
    p = kl["p"] if kl else 0.0
    return Signal(market, name, side, i, t, e, sl, e, e, be=False, kld=p, with_bias=bool(kl) and side * (e - p) > 0)


def _open(sig):
    return dict(sig=sig, stop=sig.sl, moves=[])


def _done(pos, px=None, t=None, status=None, fee=0.0):
    """The outcome. Without a price the trade is still open."""
    s = pos["sig"]
    r = None if px is None else s.side * (px - s.entry) / s.risk - fee * s.entry / s.risk
    return s, dict(status=status or "open", r=r, events=[(status, t)] if status else [], end=t, filled=s.t, moves=pos["moves"], stop=pos["stop"])


def _hit(pos, x):
    """Price at which the stop closes the trade in candle x, or None. Opened beyond the stop: worse price."""
    s, stop = pos["sig"].side, pos["stop"]
    return s * min(s * stop, s * x[O]) if (x[L] <= stop if s > 0 else x[H] >= stop) else None


def _move(pos, stop, t):
    s = pos["sig"].side
    if s * (stop - pos["stop"]) > 0:
        pos["stop"] = stop
        pos["moves"].append((t, stop))


def _stopped(pos):
    return "trail" if pos["moves"] else "stop"


def trend(bars, market, n=60, k=3.0, mode="base"):
    """Slow trend, buys only. A 4-hour candle closes above the highest price of the last n candles: buy at the close.
    The stop starts k x ATR below and follows every 4-hour close at that distance. It never moves down."""
    step, g, out, pos = 240 * MIN, COST[market], [], None
    big, kls, first = resample(bars, 240), key_levels(bars), {}
    for i, x in enumerate(bars):
        first.setdefault(x[T] - x[T] % step, i)
    a = atr(big)
    for i in range(n + 14, len(big)):
        x, start = big[i], first[big[i][T]]
        stop_at = first[big[i + 1][T]] if i + 1 < len(big) else len(bars)
        finished = i + 1 < len(big) or bars[-1][T] + QUARTER >= x[T] + step
        if pos and i > pos["i"]:
            for y in bars[start:stop_at]:
                px = _hit(pos, y)
                if px is not None:
                    nights = y[T] // DAY - pos["sig"].t // DAY
                    out.append(_done(pos, px, y[T], _stopped(pos), nights * 0.0002 if mode == "strict" else 0.0))
                    pos = None
                    break
            else:
                if finished:
                    _move(pos, x[C] - k * a[i], x[T] + step)
        if pos is None and finished and x[C] > max(y[H] for y in big[i - n:i]):
            j = i + 1 if mode == "late" else i
            if j < len(big):
                e, last = big[j][C] * (1 + g if mode == "strict" else 1), stop_at - 1
                pos = dict(_open(_signal(market, "trend", 1, last, big[j][T] + step, e, e - k * a[i], kls[last])), i=j)
    if pos:
        out.append(_done(pos))
    return out


def momentum(bars, market, slow=800, days=14, mode="base"):
    """Momentum of the day. For every half hour the normal distance from the day's open is known (mean of the last 14 days).
    Price closes outside that zone, on the right side of the slow average: enter. The stop is the day's average price and follows it.
    Everything closes at 16:00 New York time."""
    g, avg, kls, sessions = COST[market], ema(bars, slow), key_levels(bars), {}
    for i, x in enumerate(bars):
        u = utc(x[T])
        if u.weekday() < 5 and 13 <= u.hour < 21:
            q = u.astimezone(NY)
            m = q.hour * 60 + q.minute - 570
            if 0 <= m < 390:
                sessions.setdefault(q.date(), []).append((i, m))
    hist, out, prev = {}, [], None
    for day, v in sorted(sessions.items()):
        running = v[-1][0] == len(bars) - 1 and v[-1][1] < 375                    # today, not over yet
        if v[0][1] != 0 or (day in short_days(day.year) if running else len(v) < 20):
            continue
        op, last, pos, total = bars[v[0][0]][O], None if running else v[-1][0], None, 0.0
        for n, (i, m) in enumerate(v, 1):
            x, end = bars[i], m + 15
            total += (x[H] + x[L] + x[C]) / 3
            mean = total / n
            if pos and i > pos["i"]:
                px = _hit(pos, x)
                if px is not None:
                    out.append(_done(pos, px, x[T], _stopped(pos)))
                    pos = None
                elif i == last:
                    out.append(_done(pos, x[C], x[T], "day"))
                    pos = None
                elif end % 30 == 0:
                    _move(pos, mean, x[T] + QUARTER)
            if pos is None and prev and end % 30 == 0 and 30 <= end <= 360 and len(hist.get(end, [])) >= days and avg[i] is not None:
                wide = sum(hist[end][-days:]) / days
                side = 1 if x[C] > max(op, prev) * (1 + wide) else -1 if x[C] < min(op, prev) * (1 - wide) else 0
                j = i + 1 if mode == "late" else i
                if side and side * (x[C] - avg[i]) > 0 and j < len(bars) and (last is None or j < last):
                    e = bars[j][C] * (1 + side * g if mode == "strict" else 1)
                    if side * (e - mean) > 0.0005 * e:
                        pos = dict(_open(_signal(market, "momentum", side, j, bars[j][T] + QUARTER, e, mean, kls[i])), i=j)
        if pos:
            out.append(_done(pos))
        if not running:
            for i, m in v:
                hist.setdefault(m + 15, []).append(abs(bars[i][C] / op - 1))
            prev = bars[last][C]
    return out
