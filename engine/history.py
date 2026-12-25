"""Downloads the price history for the backtest into cache/. Slow on purpose: one request every 12 seconds,
because the free price service blocks you for some minutes when you ask faster. Start it again to continue.
  python -m engine.history"""
import datetime as dt
import json
import pathlib
import sys
import time

from .bars import T, ms, utc
from .feed import NAMES, ask

ROOT = pathlib.Path(__file__).resolve().parent.parent


def main():
    (ROOT / "cache").mkdir(exist_ok=True)
    now = int(dt.datetime.now(dt.timezone.utc).timestamp() * 1000)
    for market in NAMES:
        f = ROOT / "cache" / f"{market}.json"
        got = {b[0]: b for b in json.loads(f.read_text())} if f.exists() else {}
        at, bad = max(got) if got else ms(2018, 11, 1), 0
        while at < now - 86_400_000:
            try:
                part, bad = ask(market, at), 0
            except Exception as e:
                bad += 1
                print("waiting, the server says:", str(e)[:80])
                if bad == 4:
                    sys.exit("The server refuses. Try again in an hour.")
                time.sleep(100 * bad)
                continue
            if not part or part[-1][T] <= at:
                break
            got.update({b[T]: list(b) for b in part})
            at = part[-1][T]
            f.write_text(json.dumps([got[k] for k in sorted(got) if k + 900_000 <= now]))
            print(market, utc(at).date(), len(got), "candles", flush=True)
            time.sleep(12)


if __name__ == "__main__":
    main()
