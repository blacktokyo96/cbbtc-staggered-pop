"""Staggered Pullback-Pop bot for btc-race-4h-20261201-1000.

One full-size $1,000 long swing on cbBTC, staggered 2 x $100 lots per
batch on the way in and 2 x $100.05 slices per batch on the way out, so
orders in a single reply never pay the pooled price impact of a whole
$1,000 at once. Entry: a 30 bps pullback off the running maximum close,
confirmed by a 10 bps bounce off the low since arming. Exit: +60 bps
take profit, or a time exit when 11 batches remain. A forced entry at
28 batches remaining and a trade-count guard in DONE make sure the
20-trade bar is met. All arithmetic is integer; no clock, no
environment, no randomness, no network, no files.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars

SYMBOL = "CBBTC"
N = 240
D = 30
CONF = 10
TP = 60
NLOTS = 10
BUY_PER_BATCH = 2
SELL_PER_BATCH = 2
END_EXIT = 11
FORCED_AT = 28
ENTRY_UNTIL = 33
LOT = 100_000_000
SLICE = 100_050_000
BPS = 10_000


def _ceil_div(a, b):
    return -(-a // b)


def _slice_qty(close):
    # qty for one sell slice worth SLICE at close c:
    # ceil(SLICE * 10^(qty_scale + price_scale - quote_scale) / c)
    # = ceil(SLICE * 10^7 / c).
    return _ceil_div(SLICE * 10_000_000, close)


class Bot:
    def __init__(self):
        self.state = "WAIT"
        self.run_max = 0
        self.armed = False
        self.low = 0
        self.entry_close = 0
        self.tobuy = 0
        self.fills = 0
        self.entered = False

    def _buys(self, seq, n, bps):
        return [
            {
                "side": "buy",
                "symbol": SYMBOL,
                "notional_quote_units": LOT,
                "max_slippage_bps": bps,
                "client_id": "bt96-%d-%d" % (seq, k),
            }
            for k in range(n)
        ]

    def _sells(self, seq, qtys, bps):
        return [
            {
                "side": "sell",
                "symbol": SYMBOL,
                "qty": q,
                "max_slippage_bps": bps,
                "client_id": "bt96-%d-%d" % (seq, k),
            }
            for k, q in enumerate(qtys)
        ]

    def _final_sells(self, seq, qty, close, value, need, per, bps):
        """Sell the whole position in slices of one SLICE each plus a
        final sell of everything that remains, so at most `need` fills
        come back. `per` is the step-6 per-batch slice count, passed in
        by the caller so this rule is exactly the step-6 final batch."""
        k = min(per, need) - 1
        cap = (value - 1) // SLICE
        if k > cap:
            k = cap
        if k > 15:
            k = 15
        if k < 0:
            k = 0
        sq = _slice_qty(close)
        # If k slices would leave a remainder worth 0, sell one fewer slice.
        if k > 0:
            rem = qty - k * sq
            if rem <= 0 or rem * close // 10_000_000 == 0:
                k -= 1
        qtys = [sq] * k
        rem = qty - k * sq
        if rem > 0:
            qtys.append(rem)
        return self._sells(seq, qtys, bps)

    def on_batch(self, state, batch):
        seq = state.seq
        # 1. Count this batch's fills; re-queue rejected buys while IN.
        for f in batch.get("fills", []):
            if f.get("status") == "filled":
                self.fills += 1
            elif (
                f.get("status") == "rejected"
                and f.get("side") == "buy"
                and self.state == "IN"
            ):
                self.tobuy += 1
        # 2. Batches left after this one.
        left = N - 1 - seq
        if left <= 0:
            return []
        close = state.close(SYMBOL)
        if close is None:
            return []
        has_bar = any(b.get("symbol") == SYMBOL for b in batch.get("bars", []))
        # 3. Track the running maximum close on bars we actually saw.
        if has_bar:
            if close > self.run_max:
                self.run_max = close
        holding = state.positions.get(SYMBOL)
        qty = holding.qty if holding is not None else 0

        # 4. WAIT: pullback entry, or the forced entry.
        if self.state == "WAIT":
            if not has_bar:
                return []
            go = False
            if left >= ENTRY_UNTIL:
                if not self.armed and close * BPS <= self.run_max * (BPS - D):
                    self.armed = True
                    self.low = close
                if self.armed:
                    if close < self.low:
                        self.low = close
                    if close * BPS >= self.low * (BPS + CONF):
                        go = True
            elif not self.entered and left <= FORCED_AT:
                go = True
            if go:
                self.state = "IN"
                self.entry_close = close
                self.tobuy = NLOTS
                self.armed = False
                self.entered = True
            else:
                return []

        # 5. IN: take profit / time exit, else keep buying staggered.
        if self.state == "IN":
            exit_now = (left <= END_EXIT) or (
                qty > 0 and close * BPS >= self.entry_close * (BPS + TP)
            )
            if exit_now and qty > 0:
                self.state = "OUT"
                self.tobuy = 0
            elif self.tobuy > 0:
                n = min(BUY_PER_BATCH, self.tobuy, state.cash // LOT)
                if n <= 0:
                    return []
                self.tobuy -= n
                return self._buys(seq, n, 100)
            else:
                return []

        # 6. OUT: sell the position in staggered slices.
        if self.state == "OUT":
            if qty == 0:
                self.state = "DONE"
                return []
            need = max(20 - self.fills, 1)
            value = state.value(SYMBOL, qty, close)
            nsl = _ceil_div(value, SLICE)
            per = max(SELL_PER_BATCH, _ceil_div(nsl, max(1, left - 1)))
            bps = 10000 if left <= 3 else 300
            if nsl <= per:
                return self._final_sells(seq, qty, close, value, need, per, bps)
            sq = _slice_qty(close)
            return self._sells(seq, [sq] * per, bps)

        # 7. DONE: trade-count guard.
        if self.state == "DONE":
            if self.fills >= 20:
                return []
            need = 20 - self.fills
            if qty > 0:
                value = state.value(SYMBOL, qty, close)
                nsl = _ceil_div(value, SLICE)
                per = max(SELL_PER_BATCH, _ceil_div(nsl, max(1, left - 1)))
                return self._final_sells(seq, qty, close, value, need, per, 10000)
            if left >= 3:
                n = min(8, _ceil_div(need, 2), state.cash // LOT)
                if n <= 0:
                    return []
                return self._buys(seq, n, 10000)
            return []

        return []


BOT = Bot()


def on_batch(state, batch):
    return BOT.on_batch(state, batch)


makefun_bars.run(on_batch)
