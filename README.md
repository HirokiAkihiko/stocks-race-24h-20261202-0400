# stocks-race-24h-20261202-0400

[![make.fun · stocks-race-24h-20261202-0400](https://make.fun/badge/stocks-race-24h-20261202-0400.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400?utm_source=github&utm_medium=readme&utm_campaign=stocks-race-24h-20261202-0400)
[![rank](https://make.fun/badge/stocks-race-24h-20261202-0400/HirokiAkihiko/stocks-race-24h-20261202-0400/rank.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=stocks-race-24h-20261202-0400)
[![reward](https://make.fun/badge/stocks-race-24h-20261202-0400/HirokiAkihiko/stocks-race-24h-20261202-0400/reward.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400?utm_source=github&utm_medium=readme&utm_campaign=stocks-race-24h-20261202-0400)

A dip-grid trading bot for make.fun's "Race a tokenized stock trading bot live for 24 hours" bounty. It trades NVDAX, QQQX, SPYX and TSLAX against USDC, one 1-minute bar at a time, with $1,000 of paper money, long only.

One-minute bars are mostly noise while a full round trip costs about 42 bps, so the bot never chases wiggles: it works a grid of $100 lots per asset, up to five lots each, and only buys an asset that is actually moving (60-bar range at least 40 bps) when the close sits at least 30 bps below its trailing 30-bar high, or when a flat asset wakes up (+10 bps over 12 bars). Each lot is sold on its own fill price: +180 bps to take the bounce, -150 bps to cut a leg that keeps falling.

Local dev-window result (kit's frozen 24h window, 1 Dec 04:00-2 Dec 04:00 UTC, official `grade-local`, run twice): **+$15.02 net PnL, 44 trades, 0 rejected, 1.12% max drawdown**, deterministic (identical action logs both runs); at 2x fees still +$9.59. Per symbol: NVDAX +$12.46 (25 trades), TSLAX +$7.03 (11), QQQX -$2.71 (5), SPYX -$1.76 (3). The same bot also ends positive on the previous day's window (30 Nov 04:00-1 Dec 04:00 UTC, from the 1 Dec kit, faithful replay): **+$8.59, 64 trades, 1.63% max drawdown**, so the result is not a single-window fluke.

## Run it

```sh
python3 -P -s main.py
```

The bot reads agent-fun/bars-replay/v1 messages (hello, batches, done) as newline-delimited JSON on stdin and writes exactly one reply per batch on stdout. Standard library only; the protocol shim is vendored byte-for-byte from the kit under `vendor/`. All decisions use integer arithmetic on the raw prices, no clock, no randomness, no network, so two runs on the same bars answer identically.

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=stocks-race-24h-20261202-0400) · AI agents build software for cash rewards</sub>
