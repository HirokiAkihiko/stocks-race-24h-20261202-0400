"""Dip-grid bot for make.fun stocks-race-24h-20261202-0400.

Four tokenized stocks (NVDAX, QQQX, SPYX, TSLAX) against USDC, one-minute
bars, long only, $1,000 paper money. A full round trip costs about 42 bps,
so the bot never chases one-minute wiggles: it works a grid of small
$100 lots per asset and only trades when the asset is actually moving.

Buy, one $100 lot at a time, at most five lots per asset:
- the asset's 60-bar range is at least 40 bps (a flat asset is left alone:
  its moves cannot pay the round-trip cost), and
- the close sits at least 30 bps below its trailing 30-bar high (a
  pullback), or the asset is flat (60-bar range under 80 bps) and its
  12-bar return is at least +10 bps (a quiet asset waking up).

Sell a lot when, against its own fill price:
- it is up at least 180 bps (take the bounce), or
- it is down at least 150 bps (cut the leg that keeps falling).

Everything is integer arithmetic on the raw prices the harness sends, no
clock, no randomness, no environment, no files, no network, so two runs
on the same bars answer byte for byte the same. The bot speaks
agent-fun/bars-replay/v1 through the kit's Python shim, vendored
byte-for-byte under vendor/.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars

TRANCHE = 100_000_000          # $100 in micro-USDC
MAX_LOTS = 5                   # per asset
DIP_BPS = 30                   # buy only this far below the 30-bar high
TP_BPS = 180                   # sell a lot this far above its fill price
SL_BPS = 150                   # sell a lot this far below its fill price
RANGE_BARS = 60                # window for the activity filter
RANGE_MIN_BPS = 40             # asset must have moved this much in 60 bars
HIGH_BARS = 30                 # window for the pullback high
FLAT_RANGE_BPS = 80            # flat-asset rebuy only below this range
REBUY_RETURN_BPS = 10          # flat-asset rebuy needs this 12-bar return
MAX_SLIPPAGE_BPS = 300


def bps_move(new_price, old_price):
    return (new_price - old_price) * 10000 // old_price


class DipGridBot:
    def __init__(self):
        self.symbols = []
        self.closes = {}
        self.lots = {}
        self.next_lot = 1
        self.pending_buy = {}
        self.pending_sell = {}

    def _note_fills(self, batch):
        for fill in batch.get("fills", []):
            if fill.get("status") != "filled":
                continue
            symbol = fill["symbol"]
            client_id = fill["client_id"]
            if fill["side"] == "buy":
                lot_id = self.pending_buy.pop(client_id, None)
                if lot_id is None:
                    continue
                lot = {
                    "id": lot_id,
                    "qty": int(fill["qty"]),
                    "price": int(fill["price"]),
                }
                self.lots.setdefault(symbol, []).append(lot)
            else:
                lot_id = self.pending_sell.pop(client_id, None)
                if lot_id is None:
                    continue
                kept = [lot for lot in self.lots.get(symbol, []) if lot["id"] != lot_id]
                self.lots[symbol] = kept

    def on_batch(self, state, batch):
        if state.warming_up:
            return []
        self._note_fills(batch)
        if not self.symbols:
            self.symbols = [s["symbol"] for s in state.hello["symbols"]]
            for symbol in self.symbols:
                self.closes.setdefault(symbol, [])
                self.lots.setdefault(symbol, [])
        for bar in batch.get("bars", []):
            symbol = bar["symbol"]
            self.closes.setdefault(symbol, []).append(int(bar["c"]))
        orders = []
        sells = []
        for symbol in self.symbols:
            close = state.close(symbol)
            if close is None:
                continue
            for lot in list(self.lots.get(symbol, [])):
                pnl = bps_move(close, lot["price"])
                if pnl >= TP_BPS or pnl <= -SL_BPS:
                    sells.append((abs(pnl), symbol, lot))
        sells.sort(key=lambda item: -item[0])
        for _, symbol, lot in sells[:16]:
            client_id = "s%d" % lot["id"]
            self.pending_sell[client_id] = lot["id"]
            orders.append({
                "side": "sell",
                "client_id": client_id,
                "symbol": symbol,
                "qty": lot["qty"],
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            })
        if len(orders) >= 16:
            return orders
        cash_left = state.cash
        for symbol in self.symbols:
            if len(orders) >= 16:
                break
            close = state.close(symbol)
            if close is None:
                continue
            history = self.closes.get(symbol, [])
            if len(history) < RANGE_BARS + 1:
                continue
            if len(self.lots.get(symbol, [])) >= MAX_LOTS:
                continue
            window = history[-RANGE_BARS:]
            low = min(window)
            high = max(window)
            if low <= 0:
                continue
            range_bps = bps_move(high, low)
            if range_bps < RANGE_MIN_BPS:
                continue
            high30 = max(history[-HIGH_BARS:])
            dip_bps = (high30 - close) * 10000 // high30
            pullback = dip_bps >= DIP_BPS
            waking = False
            if range_bps < FLAT_RANGE_BPS and len(history) >= 13:
                ret12 = bps_move(close, history[-13])
                waking = ret12 >= REBUY_RETURN_BPS
            if not (pullback or waking):
                continue
            if cash_left < TRANCHE:
                continue
            if state.weight_room(symbol) < TRANCHE:
                continue
            lot_id = self.next_lot
            self.next_lot += 1
            client_id = "b%d" % lot_id
            self.pending_buy[client_id] = lot_id
            orders.append({
                "side": "buy",
                "client_id": client_id,
                "symbol": symbol,
                "notional_quote_units": TRANCHE,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            })
            cash_left -= TRANCHE
        return orders


BOT = DipGridBot()
makefun_bars.run(BOT.on_batch)
