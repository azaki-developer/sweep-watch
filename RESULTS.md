# Test results

Not yet. None of the 13 versions passed all 7 marks, so nothing here is ready for real money. The closest is Gold: Slow trend. It misses: at least 100 trades. Practice alerts for a demo account are on for Gold: Slow trend (6 of 7 marks) and Nasdaq: Momentum of the day (6 of 7 marks).

All numbers are after costs (gold 0.015% of the price per trade, Nasdaq 0.01%). R = the money risked on one trade.
If one candle touches the stop and a target, it counts as a loss.

The marks, for 2019–2024 after costs: (1) at least 100 trades; (2) at least +0.15R per trade; (3) profit factor at least 1.2; (4) still positive with double costs; (5) 2025–2026 positive with profit factor at least 1.1; (6) still positive when entered one candle late; (7) still positive when every fill is judged strictly. The first six were fixed before the test. The seventh came after the first results, as an extra safety check, and looks at 2019–2026. A version must pass all of them.

| Method | Trades 2019–2024 | Wins | R per trade | Profit factor | Double costs | One candle late | Strict fills | Trades 2025–2026 | R per trade | Profit factor | Marks |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Gold: Slow trend | 86 | 48% | +0.43 | 2.21 | +0.42 | +0.37 | +0.31 | 37 | +0.33 | 1.95 | ✗✓✓✓✓✓✓ |
| Nasdaq: Momentum of the day | 1119 | 41% | +0.20 | 1.44 | +0.16 | +0.13 | +0.10 | 346 | +0.02 | 1.05 | ✓✓✓✓✗✓✓ |
| Nasdaq: Gap with the trend | 967 | 36% | +0.04 | 1.05 | −0.01 | +0.12 | −0.06 | 295 | +0.11 | 1.16 | ✓✗✗✗✓✓✗ |
| Nasdaq: Gap, stricter | 755 | 30% | +0.16 | 1.22 | +0.12 | +0.15 | −0.01 | 231 | +0.12 | 1.15 | ✓✓✓✓✓✓✗ |
| Gold: CRT 15 min | 8475 | 46% | −0.26 | 0.46 | −0.48 | −0.39 | −0.32 | 2858 | −0.16 | 0.63 | ✓✗✗✗✗✗✗ |
| Gold: CRT 1 hour | 1817 | 53% | −0.18 | 0.60 | −0.28 | −0.18 | −0.23 | 707 | −0.14 | 0.65 | ✓✗✗✗✗✗✗ |
| Gold: Sweep 15 min | 5195 | 46% | −0.26 | 0.59 | −0.46 | −0.19 | −0.31 | 1741 | −0.18 | 0.70 | ✓✗✗✗✗✗✗ |
| Gold: Sweep 1 hour | 1288 | 48% | −0.10 | 0.82 | −0.18 | −0.03 | −0.16 | 442 | −0.13 | 0.77 | ✓✗✗✗✗✗✗ |
| Nasdaq: Gap with the trend + key level | 908 | 37% | +0.06 | 1.09 | +0.02 | +0.13 | −0.06 | 280 | +0.06 | 1.08 | ✓✗✗✓✗✓✗ |
| Gold: CRT 15 min + key level | 3699 | 46% | −0.24 | 0.48 | −0.46 | −0.53 | −0.30 | 1195 | −0.12 | 0.70 | ✓✗✗✗✗✗✗ |
| Gold: CRT 1 hour + key level | 682 | 53% | −0.17 | 0.58 | −0.28 | −0.24 | −0.25 | 234 | −0.16 | 0.60 | ✓✗✗✗✗✗✗ |
| Gold: Sweep 15 min + key level | 1985 | 45% | −0.27 | 0.59 | −0.47 | −0.20 | −0.32 | 623 | −0.22 | 0.64 | ✓✗✗✗✗✗✗ |
| Gold: Sweep 1 hour + key level | 222 | 50% | −0.05 | 0.91 | −0.11 | −0.14 | −0.13 | 56 | −0.18 | 0.69 | ✓✗✗✗✗✗✗ |

## R per trade, year by year

| Method | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Gold: Slow trend | +0.54 | +0.85 | −0.07 | +0.18 | +0.67 | +0.37 | +0.52 | −0.03 |
| Nasdaq: Momentum of the day | +0.11 | +0.08 | +0.33 | +0.25 | +0.29 | +0.15 | −0.09 | +0.14 |
| Nasdaq: Gap with the trend | +0.05 | −0.30 | −0.06 | +0.28 | −0.01 | +0.23 | +0.00 | +0.20 |
| Nasdaq: Gap, stricter | +0.01 | +0.28 | −0.05 | +0.38 | +0.01 | +0.32 | +0.06 | +0.16 |
| Gold: CRT 15 min | −0.33 | −0.19 | −0.26 | −0.26 | −0.27 | −0.24 | −0.21 | −0.11 |
| Gold: CRT 1 hour | −0.17 | −0.18 | −0.19 | −0.20 | −0.22 | −0.10 | −0.14 | −0.15 |
| Gold: Sweep 15 min | −0.27 | −0.21 | −0.33 | −0.26 | −0.30 | −0.22 | −0.24 | −0.12 |
| Gold: Sweep 1 hour | −0.02 | −0.11 | −0.11 | −0.10 | −0.08 | −0.19 | −0.20 | −0.07 |
| Nasdaq: Gap with the trend + key level | +0.07 | −0.27 | −0.00 | +0.32 | −0.07 | +0.31 | +0.00 | +0.10 |
| Gold: CRT 15 min + key level | −0.32 | −0.13 | −0.18 | −0.25 | −0.27 | −0.25 | −0.16 | −0.08 |
| Gold: CRT 1 hour + key level | −0.17 | −0.10 | −0.15 | −0.27 | −0.29 | −0.07 | −0.15 | −0.16 |
| Gold: Sweep 15 min + key level | −0.32 | −0.18 | −0.31 | −0.22 | −0.25 | −0.32 | −0.21 | −0.24 |
| Gold: Sweep 1 hour + key level | −0.05 | −0.11 | −0.08 | +0.17 | −0.14 | −0.09 | −0.14 | −0.21 |

## How "Gap, stricter" was found

After the posted Nasdaq method failed, I tried 44 versions to find something better: 40 for the Nasdaq gap (5 exits x 4 directions x 2 volatility settings; two of them are the posted method itself, with and without the key level) and 4 for gold on 4-hour candles.
The best one was chosen with the years 2019–2022 only. The years 2023–2026 had no vote. With so many tries, a part of any good result is luck, so read its numbers with care.

"Strict fills": an order or a target counts only when the price goes one full cost beyond it, a candle that touches both the cancel price and the entry counts as no trade, and every night costs 0.02% of the price.

## How the two methods with a moving stop were found

On 25 December 2026 I tested 77 more versions, with fixed plans written before each result: ideas from published studies (London breakout, opening range, momentum of the day, slow trend) and popular 30-minute rules (key level retest, order blocks, gaps, sweeps, pin bars).
In each family the winner was chosen with 2019–2022 only. "Slow trend" for gold and "Momentum of the day" for Nasdaq are two of these winners. Both miss one mark. The popular 30-minute rules lost money after costs in 27 of 28 versions.
Together with the earlier 44 versions this is a lot of tries, so expect worse results in real life than in the table.

## Data

- Nasdaq 100: 185 927 candles of 15 minutes, 2018-11-01 to 2026-12-24, bid price.
- Gold: 187 851 candles of 15 minutes, 2019-01-03 to 2026-12-24, bid price.
- Overnight fees are only in the strict version. Worse prices in fast markets, beyond the cost above, are not included.
