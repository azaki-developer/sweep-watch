"""Prices: one small request per market to Dukascopy's free chart service, the same source as the backtest.
Be gentle here. Many requests at once get the connection blocked for several minutes."""
import json
import random
import string
import time
import urllib.parse
import urllib.request

from .bars import MIN, T

NAMES = {"XAUUSD": "XAU/USD", "NAS100": "USATECH.IDX/USD"}
URL = "https://freeserv.dukascopy.com/2.0/index.php?"


def ask(market, since, limit=5000):
    cb = "cb" + "".join(random.choices(string.ascii_lowercase, k=8))
    q = dict(path="chart/json3", splits="true", stocks="true", time_direction="N", jsonp=cb, last_update=str(int(since)),
             offer_side="B", instrument=NAMES[market], interval="15MIN", limit=str(limit))
    req = urllib.request.Request(URL + urllib.parse.urlencode(q),
                                 headers={"User-Agent": "Mozilla/5.0", "Referer": "https://freeserv.dukascopy.com/2.0/"})
    with urllib.request.urlopen(req, timeout=20) as f:
        t = f.read().decode()
    return [(int(x[0]), x[1], x[2], x[3], x[4]) for x in json.loads(t[t.index("(") + 1:t.rindex(")")])]


def latest(market, now, days=45):
    """Finished 15-minute candles of the last `days` days, up to the moment `now` (ms, UTC)."""
    since, got = now - days * 86_400_000, {}
    while True:
        for attempt in range(3):
            try:
                part = ask(market, since)
                break
            except Exception as e:                       # wait longer every time, never hammer
                err = e
                time.sleep(4 * (attempt + 1))
        else:
            raise RuntimeError(f"no prices for {market}: {err}")
        got.update({b[T]: b for b in part})
        if len(part) < 1900 or part[-1][T] <= since or part[-1][T] >= now:
            break
        since = part[-1][T]
        time.sleep(1.5)
    return [got[k] for k in sorted(got) if k + 15 * MIN <= now]
