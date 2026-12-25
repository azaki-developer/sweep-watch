# Test results

Not yet. None of the 11 versions passed all 7 marks, so none of them sends alerts. They stay here for practice. The closest is Nasdaq: Gap, stricter, with 6 of 7: its profit disappears when orders fill a little worse than in the test.

All numbers are after costs (gold 0.015% of the price per trade, Nasdaq 0.01%). R = the money risked on one trade.
If one candle touches the stop and a target, it counts as a loss.

The marks, for 2019–2024 after costs: (1) at least 100 trades; (2) at least +0.15R per trade; (3) profit factor at least 1.2; (4) still positive with double costs; (5) 2025–2026 positive with profit factor at least 1.1; (6) still positive when entered one candle late; (7) still positive when every fill is judged strictly. The first six were fixed before the test. The seventh came after the first results, as an extra safety check, and looks at 2019–2026. A version must pass all of them.

| Method | Trades 2019–2024 | Wins | R per trade | Profit factor | Double costs | One candle late | Strict fills | Trades 2025–2026 | R per trade | Profit factor | Marks |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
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

## Data

- Nasdaq 100: 185 927 candles of 15 minutes, 2018-11-01 to 2026-12-24, bid price.
- Gold: 187 851 candles of 15 minutes, 2019-01-03 to 2026-12-24, bid price.
- Overnight fees are only in the strict version. Worse prices in fast markets, beyond the cost above, are not included.
