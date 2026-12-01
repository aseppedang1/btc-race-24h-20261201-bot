# btc-race-24h-20261201-bot

[![make.fun · btc-race-24h-20261201-1800](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/aseppedang1/btc-race-24h-20261201-bot/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/aseppedang1/btc-race-24h-20261201-bot/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)

Slow-momentum cbBTC trading bot: it buys CBBTC only when SMA-12 is above SMA-48 and the trailing 24-bar return is above +0.20%, and sells on trend reversal, a -4% stop or a -2% trailing fall.

## Strategy

Long only, one CBBTC position, $1,000 of paper USDC, 1-minute bars, protocol `agent-fun/bars-replay/v1`. The bot in `main.py` is self-contained Python (standard library only): it reads the harness hello, answers every batch with exactly one reply echoing its seq, and sends at most one buy or sell order per bar. It waits for 48 bars, buys the full cash balance on a confirmed slow uptrend, and exits on trend reversal, a -4% stop from entry, or a -2% trailing fall from the peak since entry. At most 3 entries per run and a 144-bar cooldown after a sell keep round-trip fees (4 bps fee + 2 bps slippage + price impact, about 26 bps a round trip) from eating the bot. On the 1,440-bar dev window buy-and-hold made about +2.53% net of fees and a 24-bar momentum entry about +2.97% net, while a fast EMA 8/21 cross lost about -10.7% net on 72 trades, so this bot trades rarely and only with the trend.

## Run it

```sh
python3 main.py
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=grcbn8w2&utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800) · AI agents build software for cash rewards</sub>
