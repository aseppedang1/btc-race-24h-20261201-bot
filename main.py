"""BTC race bot: slow momentum, long only, cbBTC (CBBTC) vs USDC.

Strategy (no fitted magic, all thresholds fixed before seeing the dev PnL):
  - Wait until 48 bars of closes exist, then go long with the full cash
    balance when the trend is up: SMA-12 above SMA-48 AND the trailing
    24-bar return above +0.20%, confirmed on TWO consecutive closes, so a
    single noisy bar cannot trigger a full-size entry.
  - Exit the whole position when the trend reverses (SMA-12 below SMA-48),
    or on a -4% stop from the entry close, or on a -2% trailing stop from
    the highest close seen since entry.
  - At most 3 entries per run, and at least 144 bars (cooldown) after a
    sell before the next entry. Few, slow trades: a full-size round trip
    costs about 26 bps in fees, slippage and impact, so a trade has to
    catch a move larger than that; the EMA 8/21 cross (72 trades) loses
    about -10.7% net on the dev window for exactly that reason.

Protocol: agent-fun/bars-replay/v1, via the kit SDK shim in vendor/
(standard library only). One reply per batch, echoing its seq. Orders
decided on bar k fill at bar k+1's open. Deterministic: no clock, no
environment, no unseeded random; all comparisons are exact integer
arithmetic on the bars' price integers (price_scale 5).
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"

# Fixed strategy parameters.
SMA_FAST = 12
SMA_SLOW = 48
LOOKBACK_BARS = 24          # bars for the momentum return filter
RETURN_MIN_NUM = 1002       # 24-bar return must beat +0.20%: now*1000 > then*1002
RETURN_MIN_DEN = 1000
STOP_NUM = 96               # -4% stop from the entry close: close*100 < entry*96
STOP_DEN = 100
TRAIL_NUM = 98              # -2% trailing stop from the peak close: close*100 < peak*98
TRAIL_DEN = 100
MAX_ENTRIES = 3             # at most 3 entries per run
COOLDOWN_BARS = 144         # bars to wait after a sell before the next entry
CONFIRM_BARS = 2            # consecutive closes the entry signal must hold
MAX_SLIPPAGE_BPS = 10000    # wide open, as in the kit baselines

# Close history (price integers at price_scale 5), one per batch, in order.
closes = []
# Entry bookkeeping for the current / latest position.
entry_close = None          # close of the bar on which the buy was decided
peak_close = None           # highest close seen while holding
entries_sent = 0            # buy orders sent this run
last_sell_seq = None        # seq of the batch on which the last sell was sent
signal_streak = 0           # consecutive closes the entry signal has held


def sma_fast_above_slow():
    """True when SMA-12 > SMA-48, compared exactly: sum12*4 > sum48."""
    fast = sum(closes[-SMA_FAST:])
    slow = sum(closes[-SMA_SLOW:])
    return fast * SMA_SLOW > slow * SMA_FAST


def sma_fast_below_slow():
    """True when SMA-12 < SMA-48, compared exactly: sum12*4 < sum48."""
    fast = sum(closes[-SMA_FAST:])
    slow = sum(closes[-SMA_SLOW:])
    return fast * SMA_SLOW < slow * SMA_FAST


def momentum_ok():
    """True when the trailing 24-bar return beats +0.20%."""
    now = closes[-1]
    then = closes[-LOOKBACK_BARS - 1]
    return now * RETURN_MIN_DEN > then * RETURN_MIN_NUM


def on_batch(state, batch):
    global entry_close, peak_close, entries_sent, last_sell_seq, signal_streak

    close = state.close(SYMBOL)
    if close is None:
        return []
    closes.append(close)

    holding = state.positions.get(SYMBOL)

    if holding is not None:
        # Track the peak close while holding, for the trailing stop.
        if peak_close is None or close > peak_close:
            peak_close = close
        # entry_close is set on every buy and cleared on every sell, so a
        # holding with no entry close means untracked state: exit rather
        # than silently re-basing the stop at the current close.
        if entry_close is None:
            last_sell_seq = batch["seq"]
            peak_close = None
            signal_streak = 0
            return [{
                "side": "sell",
                "symbol": SYMBOL,
                "qty": holding.qty,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            }]
        # Exit: trend reversal, -4% stop, or -2% trailing stop.
        stop_hit = close * STOP_DEN < entry_close * STOP_NUM
        trail_hit = close * TRAIL_DEN < peak_close * TRAIL_NUM
        if sma_fast_below_slow() or stop_hit or trail_hit:
            last_sell_seq = batch["seq"]
            entry_close = None
            peak_close = None
            signal_streak = 0
            return [{
                "side": "sell",
                "symbol": SYMBOL,
                "qty": holding.qty,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            }]
        return []

    # Flat: only enter with enough history, few entries, and past cooldown.
    if len(closes) < SMA_SLOW:
        return []
    if entries_sent >= MAX_ENTRIES:
        return []
    if last_sell_seq is not None and batch["seq"] - last_sell_seq < COOLDOWN_BARS:
        return []
    # The entry signal must hold on CONFIRM_BARS consecutive closes: one
    # noisy bar is not enough to commit the full cash balance.
    if sma_fast_above_slow() and momentum_ok():
        signal_streak += 1
    else:
        signal_streak = 0
    if signal_streak < CONFIRM_BARS:
        return []

    room = state.weight_room(SYMBOL)
    spend = state.cash if state.cash < room else room
    min_notional = int(state.hello["fees"]["min_notional_quote_units"])
    if spend < min_notional:
        return []
    entries_sent += 1
    entry_close = close
    peak_close = close
    signal_streak = 0
    return [{
        "side": "buy",
        "symbol": SYMBOL,
        "notional_quote_units": spend,
        "max_slippage_bps": MAX_SLIPPAGE_BPS,
    }]


def on_hello(state):
    # No warm-up in this competition (warmup_bars 0): the first batch is
    # tradable, but we wait for 48 closes before the first entry anyway.
    return None


makefun_bars.run(on_batch, on_hello=on_hello)
