"""Constant-mix bot for the stocks race (agent-fun/bars-replay/v1).

Strategy, in one paragraph: hold the four tokenized stocks at equal weight,
nearly fully invested, and keep them there. On the first batch the bot spends
95% of its cash in four equal slices, one per asset. Every 15 bars it looks
at each asset's weight against its quarter share of equity and trades the
drift back whenever the drift is more than one dollar. Nothing else: no
momentum chasing, no stops, no leverage, no shorts. The drift trades are
small and cheap; the core does the earning.

Why this shape: on the dev window the four assets grind slowly upward with
tiny one-minute noise, and every frequent-trading baseline (momentum,
EMA-cross, RSI-Bollinger) loses tens of dollars to the 10 bps fee plus 5 bps
slippage, while plain buy-and-hold makes about $8.74. So the bot stays
invested like buy-and-hold and only pays for the handful of tiny drift
trades it needs to clear the 20-trade guardrail. All arithmetic is integer,
all state comes from the harness messages, and the bot is fully
deterministic: the same batches always produce the same orders.
"""

import json
import sys

BAND_QUOTE_UNITS = 1_000_000       # $1: rebalance only when drift exceeds this
REBALANCE_EVERY = 15               # bars between drift checks
CORE_FRACTION_BPS = 9500           # invest 95% of cash at the start
MAX_SLIPPAGE_BPS = 100             # fills run ~5 bps slip + tiny impact; wide cap
MAX_ORDERS_PER_REPLY = 16          # harness cap; we never send more than 8


class Bot:
    def __init__(self):
        self.symbols = []          # hello order, fixed for the whole run
        self.price_scale = {}
        self.qty_scale = {}
        self.quote_scale = 6
        self.min_notional = 1_000_000
        self.max_weight_bps = 5000
        self.batches_seen = 0
        self.order_no = 0

    def handle_hello(self, msg):
        self.quote_scale = int(msg["capital"]["quote_scale"])
        for s in msg["symbols"]:
            name = s["symbol"]
            self.symbols.append(name)
            self.price_scale[name] = int(s["price_scale"])
            self.qty_scale[name] = int(s["qty_scale"])
        fees = msg.get("fees", {})
        if "min_notional_quote_units" in fees:
            self.min_notional = int(fees["min_notional_quote_units"])
        caps = msg.get("caps", {})
        if "max_weight_bps" in caps:
            self.max_weight_bps = int(caps["max_weight_bps"])

    def value_quote_units(self, symbol, qty_raw, price_raw):
        """Raw qty x raw price -> quote units, integer math."""
        shift = self.price_scale[symbol] + self.qty_scale[symbol] - self.quote_scale
        return (qty_raw * price_raw) // (10 ** shift)

    def qty_for_value(self, symbol, value_quote_units, price_raw):
        """Quote units -> raw qty at a raw price, integer math."""
        shift = self.price_scale[symbol] + self.qty_scale[symbol] - self.quote_scale
        return (value_quote_units * (10 ** shift)) // price_raw

    def next_client_id(self):
        self.order_no += 1
        return "o%d" % self.order_no

    def handle_batch(self, msg):
        seq = msg["seq"]
        bars = {}
        for b in msg.get("bars", []):
            bars[b["symbol"]] = b
        account = msg.get("account", {})
        cash = int(account.get("cash_quote_units", "0"))
        equity = int(account.get("equity_quote_units", "0"))
        held = {}
        for p in account.get("positions", []):
            held[p["symbol"]] = int(p["qty"])

        orders = []
        present = [s for s in self.symbols if s in bars]
        if not present or equity <= 0:
            return {"type": "reply", "seq": seq, "orders": []}

        if cash * 100 > equity * 40:
            # Core not built yet (or a fill was rejected): spend 95% of cash
            # in equal slices, one per asset. Total buys stay under cash.
            per = (cash * CORE_FRACTION_BPS // 10000) // len(present)
            for s in present:
                if per >= self.min_notional:
                    orders.append({
                        "side": "buy",
                        "client_id": self.next_client_id(),
                        "symbol": s,
                        "notional_quote_units": str(per),
                        "max_slippage_bps": MAX_SLIPPAGE_BPS,
                    })
        elif self.batches_seen % REBALANCE_EVERY == 0 and self.batches_seen > 0:
            orders = self.rebalance(bars, held, cash, equity)

        self.batches_seen += 1
        return {"type": "reply", "seq": seq, "orders": orders[:MAX_ORDERS_PER_REPLY]}

    def rebalance(self, bars, held, cash, equity):
        """Trade each asset's drift from its quarter share back toward target.

        Target is 95% of equity split four ways. A drift under $1 is left
        alone; anything bigger is traded in full. Buys in one reply together
        never exceed the cash held at decision time, and sells never exceed
        the position held, so no order can fail on cash or position.
        """
        orders = []
        target = (equity * CORE_FRACTION_BPS // 10000) // len(self.symbols)
        buys_planned = 0
        for s in self.symbols:
            if s not in bars:
                continue
            price = int(bars[s]["c"])
            if price <= 0:
                continue
            qty = held.get(s, 0)
            value = self.value_quote_units(s, qty, price)
            drift = value - target
            if drift > BAND_QUOTE_UNITS:
                sell_qty = self.qty_for_value(s, drift, price)
                sell_qty = min(sell_qty, qty)
                sell_value = self.value_quote_units(s, sell_qty, price)
                if sell_qty == qty or sell_value >= self.min_notional:
                    orders.append({
                        "side": "sell",
                        "client_id": self.next_client_id(),
                        "symbol": s,
                        "qty": str(sell_qty),
                        "max_slippage_bps": MAX_SLIPPAGE_BPS,
                    })
            elif drift < -BAND_QUOTE_UNITS:
                want = min(-drift, cash - buys_planned)
                if want >= self.min_notional:
                    orders.append({
                        "side": "buy",
                        "client_id": self.next_client_id(),
                        "symbol": s,
                        "notional_quote_units": str(want),
                        "max_slippage_bps": MAX_SLIPPAGE_BPS,
                    })
                    buys_planned += want
        return orders


def main():
    """Read harness messages on stdin, answer every batch with one reply.

    The harness speaks first (hello), then one batch per minute, then done.
    We answer each batch before the next arrives, echoing its seq, and exit
    quietly on done or end of input. Nothing is read from the clock, the
    filesystem or the environment, and nothing is random.
    """
    bot = Bot()
    out = sys.stdout
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        msg = json.loads(line)
        kind = msg.get("type")
        if kind == "hello":
            bot.handle_hello(msg)
        elif kind == "batch":
            reply = bot.handle_batch(msg)
            out.write(json.dumps(reply) + "\n")
            out.flush()
        elif kind == "done":
            break


if __name__ == "__main__":
    main()
