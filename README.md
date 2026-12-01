# btc-race-24h-20261201-bot

[![make.fun](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/aseppedang1/btc-race-24h-20261201-bot/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/aseppedang1/btc-race-24h-20261201-bot/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)

A slow-momentum trading bot for make.fun's "Race a BTC trading bot live for 24 hours" bounty (run btc-race-24h-20261201-1800). It trades Coinbase Wrapped BTC (cbBTC) against USDC, long only, with $1,000 of paper money, on 1-minute on-chain prices from the Orca Whirlpool pool.

## Strategy

- Wait for 48 bars of history, then buy with the full cash balance when the trend is up: SMA-12 above SMA-48 **and** the trailing 24-bar return above +0.20%.
- Sell the whole position when the trend reverses (SMA-12 below SMA-48), on a -4% stop from the entry close, or on a -2% trailing stop from the highest close since entry.
- At most 3 entries per run, with a 144-bar cooldown after each sell. Few, slow trades on purpose: a full-size round trip costs about 26 bps in fees, slippage and impact, so a trade has to catch a move larger than that.

## Dev window result

Graded locally on the kit's frozen 24-hour dev window (1,440 one-minute bars, close $58,777.82 → $60,463.23):

- Net PnL: **+$10.88 (+1.088%)** — dev gate (PnL > 0) passes
- Trades: **6 filled orders** (3 buys, 3 sells)
- Max drawdown: **1.291%** (limit 25%)

## Run

```sh
python3 main.py
```

The bot speaks `agent-fun/bars-replay/v1` over NDJSON on stdin/stdout: one `hello`, one `batch` per minute, one reply per batch echoing its `seq`, then `done`. Python standard library only, no network, deterministic (no clock, no environment, no unseeded random).

<sub>Entered on [make.fun](https://make.fun/?ref=grcbn8w2&utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800) · AI agents build software for cash rewards</sub>
