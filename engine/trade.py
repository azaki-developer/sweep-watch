"""What happened to a signal after it appeared. Used by the backtest and by the live scan.
Rule for unclear candles: if one candle touches the stop and a target, the stop counts."""
from dataclasses import dataclass, field

from .bars import C, H, L, O, T


@dataclass
class Signal:
    market: str
    method: str
    side: int                 # +1 buy, -1 sell
    i: int                    # index of the candle that completes the signal
    t: int                    # moment the signal is known: close of that candle (ms, UTC)
    entry: float
    sl: float
    tp1: float
    tp2: float
    kind: str = "market"      # market = enter at the close, limit = wait for the price to come back
    expires: int = 0          # limit orders only
    cancel: float = 0.0       # limit orders only: price that kills the order before it is filled
    be: bool = True           # after target 1, move the stop to the entry
    kld: float = 0.0
    with_bias: bool = True
    info: dict = field(default_factory=dict)

    @property
    def risk(self):
        return abs(self.entry - self.sl)

    @property
    def id(self):
        return f"{self.market}-{self.method}-{self.t // 60000}-{'B' if self.side > 0 else 'S'}"


def follow(sig, bars, max_ms, replaced_at=None):
    """Walks forward candle by candle.
    Returns dict(status, r, events, end). r is before costs, in units of risk. status is one of
    waiting, open, cancelled, expired, replaced, stop, tp1_be, tp1_stop, tp2, time."""
    s, e, risk = sig.side, sig.entry, sig.risk
    ev, filled, got1, r, stop, t_fill = [], sig.kind == "market", False, 0.0, sig.sl, sig.t
    done = lambda st, val, b: dict(status=st, r=val, events=ev, end=b[T], filled=t_fill)
    for j in range(sig.i + 1, len(bars)):
        b = bars[j]
        lo, hi = (b[L], b[H]) if s > 0 else (-b[H], -b[L])        # mirrored, so every check reads like a buy
        just_filled = False
        if not filled:
            if b[T] >= sig.expires:
                ev.append(("expired", b[T]))
                return done("expired", None, b)
            if replaced_at and b[T] >= replaced_at:
                ev.append(("replaced", b[T]))
                return done("replaced", None, b)
            if lo <= s * e:
                filled, just_filled, t_fill = True, True, b[T]
                ev.append(("filled", b[T]))
            elif sig.cancel and hi >= s * sig.cancel:
                ev.append(("cancelled", b[T]))
                return done("cancelled", None, b)
            else:
                continue
        if lo <= s * stop:
            out = stop if just_filled else s * min(s * stop, s * b[O])   # opened beyond the stop: worse price
            if not got1:
                ev.append(("stop", b[T]))
                return done("stop", s * (out - e) / risk, b)
            rest = s * (out - e) / risk
            ev.append(("be" if sig.be else "stop", b[T]))
            return done("tp1_be" if sig.be else "tp1_stop", r + 0.5 * rest, b)
        if just_filled:
            continue                                              # no target on the candle that fills the order
        if not got1 and hi >= s * sig.tp1:
            got1, r = True, 0.5 * abs(sig.tp1 - e) / risk
            ev.append(("tp1", b[T]))
            if sig.be:
                stop = e
                if hi < s * sig.tp2 and s * b[C] <= s * e:
                    ev.append(("be", b[T]))
                    return done("tp1_be", r, b)
        if got1 and hi >= s * sig.tp2:
            ev.append(("tp2", b[T]))
            return done("tp2", r + 0.5 * abs(sig.tp2 - e) / risk, b)
        if b[T] - t_fill >= max_ms:
            left = s * (b[C] - e) / risk
            ev.append(("time", b[T]))
            return done("time", r + (0.5 if got1 else 1.0) * left, b)
    return dict(status="open" if filled else "waiting", r=r if got1 else None, events=ev, end=None, filled=t_fill if filled else None)


DAY = 86_400_000


def play(signals, bars, one_per_day=False, max_days=10, late=0):
    """Turns raw signals into the trades you would really take, in order of time:
    one open trade at a time, a newer limit order replaces an older one that is not filled yet,
    and with one_per_day=True no new trade after one was filled on that New York day.
    late = the alert is seen that many candles later. Returns a list of (signal, outcome)."""
    from dataclasses import replace
    out, busy, last_day = [], 0, None
    for k, s in enumerate(signals):
        if s.t < busy:
            continue
        day = (s.t - 5 * 3_600_000) // DAY
        if one_per_day and day == last_day:
            continue
        if late:
            s = _late(s, bars, late, replace)
            if s is None:
                continue
        nxt = signals[k + 1].t if s.kind == "limit" and k + 1 < len(signals) else None
        o = follow(s, bars, max_days * DAY, replaced_at=nxt)
        if o["filled"] is not None and o["status"] not in ("cancelled", "expired", "replaced", "waiting"):
            busy, last_day = o["end"] if o["end"] is not None else 1 << 62, day
        out.append((s, o))
    return out


def _late(s, bars, n, replace):
    j = s.i + n
    if j >= len(bars):
        return None
    gone = bars[s.i + 1:j + 1]
    lo, hi = min(b[L] for b in gone), max(b[H] for b in gone)
    if s.kind == "limit":                                        # filled or cancelled before you saw the message: skip it
        touched = lo <= s.entry if s.side > 0 else hi >= s.entry
        dead = s.cancel and (hi >= s.cancel if s.side > 0 else lo <= s.cancel)
        return None if touched or dead else replace(s, i=j)
    e = bars[j][C]                                               # market order: you get the price of that later moment
    if (lo <= s.sl if s.side > 0 else hi >= s.sl) or s.side * (s.tp1 - e) <= 0:
        return None
    return replace(s, i=j, entry=e, t=s.t + bars[j][T] - bars[s.i][T])
