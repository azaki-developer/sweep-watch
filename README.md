# Sweep Watch

A personal market watch for **gold** and the **Nasdaq 100**. It checks fixed chart rules every 15 minutes,
shows the signals on a web page, and can send alerts to my own Telegram.

**Page:** https://azaki-developer.github.io/sweep-watch/ · **Test results:** [RESULTS.md](RESULTS.md)

A rule may only send alerts after it passed a test on real prices since 2019, with costs included.
Six of the seven marks were written down before the test, the seventh was added later as an extra safety check.
**Today no rule passes all seven, so no alerts are sent.** The page shows all signals for practice.

## The rules

| Rule | Market | In short |
|---|---|---|
| Daily key level | both | (yesterday's high + low + close) / 3. Above it look for buys, below it for sells. |
| Gap with the trend | Nasdaq, 15 min | Three candles leave a gap in the direction of the 200-candle average. Limit order at the edge of candle 1, stop behind candle 1, half out at 2R, the rest at 5R. New York morning only, one trade per day. |
| Gap, stricter | Nasdaq, 15 min | The same gap, but the slower 800-candle average and the key level must agree and the market must be busier than its 5-day normal. Everything out at 3R. |
| CRT | gold, 15 min and 1 h | A big candle, then one that pokes out of it and closes back inside. Trade back to the middle and the other end. |
| Sweep | gold, 15 min and 1 h | A candle takes out an earlier high or low and closes back. Targets 1R and 2R. |

The exact rules are in [engine/rules.py](engine/rules.py), the settings in [engine/methods.py](engine/methods.py).
The live check and the backtest use the same code.

## Connect Telegram (once, about 5 minutes)

1. In Telegram open **@BotFather**, send `/newbot`, and choose a name. You get a token. The token is a password: never post it anywhere.
2. Put the token into `secrets.env` in this folder, after `TELEGRAM_TOKEN=`. This file never goes to GitHub. If it is missing, make it with these two lines:
   ```
   TELEGRAM_TOKEN=
   TELEGRAM_CHAT_ID=
   ```
3. Run `python -m engine.setup_telegram` in this folder. It shows a number. Send that number to your bot. Done for the PC.
4. For GitHub: Settings → Secrets and variables → Actions → New repository secret. Add `TELEGRAM_TOKEN` and `TELEGRAM_CHAT_ID` with the same two values.
5. Test it: Actions → watch the market → Run workflow → tick "Send one test message".

## Use it

| What | How |
|---|---|
| Choose which methods send alerts | `alert_methods` in `config.json`, for example `["nas-gap-plus"]`, then commit and push. Names are in `engine/methods.py`. Methods that failed the test are marked "Practice only" in the message. |
| Fast alerts while the PC is on | `python -m engine.pc --install` (stop with `--remove`) |
| Look now, send nothing | `python -m engine.scan` |
| See the alerts of a past moment (UTC) | `python -m engine.scan --at "2026-12-22 17:31"` |
| Test again with new prices | `python -m engine.history`, then `python -m engine.backtest` |

It needs Python 3.11 or newer and git. No other packages.

## Good to know

- GitHub's free timer is not exact. A check can come late or be skipped. The PC part is faster.
- The PC and GitHub share one list of sent alerts (branch `state`), so the same alert does not come twice.
- GitHub switches the timer off when a project has no activity for 60 days. It sends an e-mail first. Then press "Enable workflow" under Actions.
- Prices come from Dukascopy's free chart service. Your broker's prices are a little different. The service has no promise for the future: if it stops, the page shows old prices and the time of the last check.
- This is a personal project. It is not advice, and it is not connected with any trading group or broker. A good test result can stop at any time.
