"""Slow-momentum cbBTC bot for make.fun bars-replay/v1.

Protocol: agent-fun/bars-replay/v1, NDJSON on stdin/stdout.
The harness sends one hello, then one batch per 1-minute bar, then done.
The bot answers every batch with exactly one reply echoing its seq and
carrying its orders for that bar. Orders decided on bar t fill at the
open of bar t+1, so this bot never expects a fill in the same reply.

Strategy (long only, one CBBTC position, $1,000 paper USDC):
- Wait for 48 bars of history, then buy the full cash balance only when
  the trend is confirmed: SMA-12 above SMA-48 and the trailing 24-bar
  return above +0.20%. That is the slow momentum / buy-and-hold idea.
- Sell the whole position when the trend turns (SMA-12 below SMA-48 and
  the 24-bar return negative), on a -4% stop from entry, or on a -2%
  trailing fall from the highest close since entry.
- At most 3 entries per run and a 144-bar cooldown after a sell, so
  round-trip fees (4 bps fee + 2 bps slippage + price impact, about
  26 bps a round trip) cannot eat the bot the way fast signals do.

Why slow: on the 1,440-bar dev window (close $58,777.82 -> $60,463.23,
+2.87%) buy-and-hold made about +2.53% net of fees and a 24-bar
momentum entry about +2.97% net, while an EMA 8/21 cross made 72
trades and lost about -10.7% net because every whipsaw paid the
round-trip cost. This bot therefore trades rarely and only with the
trend. It is deterministic: integer prices only, no clock, no
randomness, no environment, no network, standard library only.
"""

import json
import sys

PROTOCOL = "agent-fun/bars-replay/v1"
SYMBOL = "CBBTC"
MIN_NOTIONAL = 1_000_000  # 1 USDC, in micro-USDC quote units
MAX_SLIPPAGE_BPS = 100  # 1% from the latest close
MAX_ENTRIES = 3
COOLDOWN_BARS = 144
ENTRY_RETURN_BPS = 20  # +0.20% over the trailing 24 bars
STOP_BPS = 400  # sell at -4% from the entry close
TRAILING_BPS = 200  # sell at -2% from the peak close since entry
LAST_TRADE_SEQ = 1438  # do not open/close on the final bars; the harness flattens at the close


def sma(closes, n):
    """Integer simple moving average of the last n closes, or None."""
    if len(closes) < n:
        return None
    return sum(closes[-n:]) // n


class Bot:
    def __init__(self, hello):
        self.hello = hello
        self.warmup_bars = int(hello.get("warmup_bars") or 0)
        caps = hello.get("caps") or {}
        self.max_weight_bps = int(caps.get("max_weight_bps") or 10000)
        fees = hello.get("fees") or {}
        self.min_notional = int(fees.get("min_notional_quote_units") or MIN_NOTIONAL)
        self.closes = []
        self.entries = 0
        self.cooldown_until = 0
        self.entry_close = None
        self.peak_close = None
        self.pending_entry_close = None
        self.pending_seq = -10

    def decide(self, batch):
        """Decide the orders for one batch (one bar). Returns a list."""
        seq = int(batch["seq"])
        if seq < self.warmup_bars:
            return []
        bar = None
        for item in batch.get("bars") or []:
            if item.get("symbol") == SYMBOL:
                bar = item
                break
        if bar is None:
            return []
        close = int(bar["c"])
        self.closes.append(close)
        account = batch.get("account") or {}
        cash = int(account.get("cash_quote_units") or 0)
        equity = int(account.get("equity_quote_units") or cash)
        holding = None
        for pos in account.get("positions") or []:
            if pos.get("symbol") == SYMBOL:
                holding = pos
                break
        qty = int(holding["qty"]) if holding is not None else 0
        if qty <= 0:
            if seq > self.pending_seq + 2:
                self.pending_entry_close = None
            self.entry_close = None
            self.peak_close = None
        else:
            if self.entry_close is None:
                self.entry_close = self.pending_entry_close or close
                self.peak_close = close
            if close > self.peak_close:
                self.peak_close = close
        if seq >= LAST_TRADE_SEQ:
            return []
        # Trailing 24-bar return, in bps (needs 25 closes).
        ret24_bps = None
        if len(self.closes) >= 25:
            ref = self.closes[-25]
            ret24_bps = (close - ref) * 10000 // ref
        fast = sma(self.closes, 12)
        slow = sma(self.closes, 48)
        if qty > 0:
            sell = False
            if self.entry_close is not None and close * 100 <= self.entry_close * (100 - STOP_BPS // 100):
                sell = True  # -4% stop from entry
            if self.peak_close is not None and close * 100 <= self.peak_close * (100 - TRAILING_BPS // 100):
                sell = True  # -2% trailing fall from the peak
            if fast is not None and slow is not None and ret24_bps is not None:
                if fast < slow and ret24_bps < 0:
                    sell = True  # trend turned down
            if sell:
                self.cooldown_until = seq + COOLDOWN_BARS
                return [{"side": "sell", "symbol": SYMBOL, "qty": str(qty), "max_slippage_bps": MAX_SLIPPAGE_BPS}]
            return []
        # No position: buy only on a confirmed slow uptrend.
        if (
            len(self.closes) >= 48
            and self.entries < MAX_ENTRIES
            and seq >= self.cooldown_until
            and fast is not None
            and slow is not None
            and ret24_bps is not None
            and fast > slow
            and ret24_bps > ENTRY_RETURN_BPS
            and cash >= self.min_notional
        ):
            room = equity * self.max_weight_bps // 10000
            notional = cash if cash < room else room
            if notional >= self.min_notional:
                self.entries += 1
                self.pending_entry_close = close
                self.pending_seq = seq
                return [{"side": "buy", "symbol": SYMBOL, "notional_quote_units": str(notional), "max_slippage_bps": MAX_SLIPPAGE_BPS}]
        return []


def main():
    bot = None
    for raw in sys.stdin.buffer:
        if not raw.strip():
            continue
        msg = json.loads(raw.decode("utf-8"))
        kind = msg.get("type")
        if kind == "hello":
            if msg.get("protocol") != PROTOCOL:
                raise ValueError("unsupported protocol: %r" % (msg.get("protocol"),))
            bot = Bot(msg)
        elif kind == "batch":
            if bot is None:
                raise ValueError("batch before hello")
            orders = bot.decide(msg)
            reply = json.dumps({"type": "reply", "seq": int(msg["seq"]), "orders": orders}, separators=(",", ":"))
            sys.stdout.write(reply + "\n")
            sys.stdout.flush()
        elif kind == "done":
            return 0
        else:
            raise ValueError("unknown message type: %r" % (kind,))
    raise ValueError("input ended before done")


if __name__ == "__main__":
    raise SystemExit(main())
