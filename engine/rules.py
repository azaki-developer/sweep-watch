"""The three methods, written once. The backtest and the live scan both call these functions.
Rebuilt from the publicly posted examples (screenshots and channel posts), not from anybody's code.
Every signal uses finished candles only."""
from .bars import C, H, L, MIN, O, T, atr, ema, key_levels, utc
from .trade import Signal


def _bias(side, price, level):
    """Daily key level: above it look for buys, below it look for sells."""
    return (price > level) == (side > 0)


def crt(bars, market, tf, body_min=0.70, buf_atr=0.25, min_rr=0.0):
    """Candle Range Theory. Candle 1 has a big body. Candle 2 pokes out of its range and closes back inside.
    Enter at the close of candle 2. Target 1 = middle of candle 1, target 2 = its other end. Stop behind the poke."""
    out, a, kl = [], atr(bars), key_levels(bars)
    for i in range(20, len(bars)):
        c1, c2 = bars[i - 1], bars[i]
        rng = c1[H] - c1[L]
        if rng <= 0 or kl[i] is None or c2[T] - c1[T] != tf * MIN:
            continue
        body = abs(c1[C] - c1[O]) / rng
        if body < body_min or not c1[L] < c2[C] < c1[H]:
            continue
        up, down = c2[H] > c1[H], c2[L] < c1[L]
        if up == down:
            continue
        side, mid, e = (1 if down else -1), (c1[H] + c1[L]) / 2, c2[C]
        sl = c2[L] - buf_atr * a[i] if side > 0 else c2[H] + buf_atr * a[i]
        tp2 = c1[H] if side > 0 else c1[L]
        if side * (mid - e) <= 0 or side * (tp2 - e) < min_rr * abs(e - sl):
            continue
        out.append(Signal(market, f"crt{tf}", side, i, c2[T] + tf * MIN, e, sl, mid, tp2, kld=kl[i]["p"],
                          with_bias=_bias(side, e, kl[i]["p"]),
                          info=dict(c1=c1[T], crh=c1[H], crl=c1[L], body=body, poke=c2[L] if side > 0 else c2[H])))
    return out


def sweep(bars, market, tf, k=5, look=96, buf_atr=0.25):
    """Liquidity sweep. A candle takes out an earlier swing high (or low) and closes back on the other side.
    Swing = highest high of k candles left and right. Enter at the close, stop behind the wick, targets 1R and 2R."""
    out, a, kl = [], atr(bars), key_levels(bars)
    highs, lows = [], []                                  # untouched swings: (index, price)
    for i in range(2 * k, len(bars)):
        b, p = bars[i], i - k                             # the swing at p is confirmed when candle i closes
        for side, pool, price in ((-1, highs, b[H]), (1, lows, -b[L])):
            hit = [x for x in pool if price > x[1] and i - x[0] <= look]
            pool[:] = [x for x in pool if price <= x[1] and i - x[0] <= look]
            if not hit or kl[i] is None or a[i] is None:
                continue
            lvl = max(x[1] for x in hit)          # the furthest swing that was taken out
            close = b[C] if side < 0 else -b[C]
            if close >= min(x[1] for x in hit):           # must close back behind every level it took
                hit = [x for x in hit if close < x[1]]
                if not hit:
                    continue
                lvl = max(x[1] for x in hit)
            e, wick = b[C], (b[H] if side < 0 else b[L])
            sl = wick - side * buf_atr * a[i]
            r = abs(e - sl)
            out.append(Signal(market, f"sweep{tf}", side, i, b[T] + tf * MIN, e, sl, e + side * r, e + side * 2 * r,
                              kld=kl[i]["p"], with_bias=_bias(side, e, kl[i]["p"]),
                              info=dict(level=lvl if side < 0 else -lvl, poke=wick, confirm=b[L] if side < 0 else b[H],
                                        since=bars[max(hit, key=lambda x: x[1])[0]][T])))
        left, right = bars[p - k:p], bars[p + 1:i + 1]
        if all(bars[p][H] > x[H] for x in left) and all(bars[p][H] >= x[H] for x in right):
            highs.append((p, bars[p][H]))
        if all(bars[p][L] < x[L] for x in left) and all(bars[p][L] <= x[L] for x in right):
            lows.append((p, -bars[p][L]))
    return out


def _ny_hour(t):
    """Hour of the day in New York (US summer time: second Sunday of March to first Sunday of November)."""
    d = utc(t)
    y = d.year
    mar = 14 - (utc_weekday(y, 3, 14) + 1) % 7
    nov = 7 - (utc_weekday(y, 11, 7) + 1) % 7
    summer = (d.month, d.day, d.hour) >= (3, mar, 7) and (d.month, d.day, d.hour) < (11, nov, 6)
    return (d.hour + d.minute / 60 - (4 if summer else 5)) % 24


def utc_weekday(y, m, d):
    import datetime as dt
    return dt.date(y, m, d).weekday()


def fvg(bars, market, tf=15, ema_n=200, hours=None, min_gap_atr=0.0, buf_atr=0.1, valid_h=6, far_edge=True,
        tp=(2.0, 5.0), cancel_atr=0.2, trend=None, ema2=None, busy=None):
    """Fair value gap in the direction of the trend (EMA200). Limit order inside the gap, stop behind candle 1,
    target 1 = 2R (half), target 2 = 5R. The order dies after valid_h hours, or if price runs away first.
    hours = (from, to) in New York time, for the closing time of the third candle.
    ema2 = a second, slower average that must agree. busy = only when the last 14 candles move more than the average of that many candles."""
    out, a, kl, e200 = [], atr(bars), key_levels(bars), trend or ema(bars, ema_n)
    slow, run = ema(bars, ema2) if ema2 else None, [0.0]
    for x in a if busy else ():
        run.append(run[-1] + (x or 0))
    for i in range(20, len(bars)):
        c1, c3 = bars[i - 2], bars[i]
        if e200[i] is None or kl[i] is None or c3[T] - c1[T] != 2 * tf * MIN:
            continue
        t = c3[T] + tf * MIN
        if hours and not hours[0] < _ny_hour(t) <= hours[1]:
            continue
        if c3[L] > c1[H] and c3[C] > e200[i]:
            side, near, far, stop = 1, c3[L], c1[H], min(c1[L], bars[i - 1][L])
        elif c3[H] < c1[L] and c3[C] < e200[i]:
            side, near, far, stop = -1, c3[H], c1[L], max(c1[H], bars[i - 1][H])
        else:
            continue
        if abs(near - far) < min_gap_atr * a[i]:
            continue
        if slow and (slow[i] is None or (c3[C] > slow[i]) != (side > 0)):
            continue
        if busy and (i < busy + 14 or a[i] <= (run[i] - run[i - busy]) / busy):
            continue
        e = far if far_edge else near
        sl = stop - side * buf_atr * a[i]
        r = abs(e - sl)
        if r <= 0:
            continue
        out.append(Signal(market, f"fvg{tf}", side, i, t, e, sl, e + side * tp[0] * r, e + side * tp[1] * r, kind="limit",
                          expires=t + valid_h * 60 * MIN, cancel=((c3[H] if side > 0 else c3[L]) + side * cancel_atr * a[i]) if cancel_atr is not None else 0.0, be=False,
                          kld=kl[i]["p"], with_bias=_bias(side, e, kl[i]["p"]), info=dict(near=near, far=far, c1=c1[T])))
    return out
