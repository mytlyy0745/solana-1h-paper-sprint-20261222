"""Solana 1h paper sprint bot (agent-fun/bars-replay/v1).

Strategy
--------
A slower, wider momentum rotation than a 12-bar scheme, with a hard
intra-period stop:

* Every 24 hourly bars the bot ranks the universe by trailing 24-bar
  return and holds the top 3 symbols whose return is strictly positive.
  Anything not trending up over the last day is left in cash, which is how
  it can finish ahead of an equal-weight buy-and-hold over a 3-day window
  when part of the universe is falling.
* Between rebalances, every bar checks each holding against its cost
  basis: if the position's current value (``state.value`` at the latest
  close) is more than 8% below what it cost (``holding.cost``, fees
  included), the whole position is sold immediately instead of waiting
  for the next daily rotation.  A stopped-out symbol is then benched for
  24 bars so the next rebalance cannot buy straight back into the move
  that just stopped it out.

Mechanics
---------
* The first rebalance is on the first tradable bar with 24 bars of
  history (warm-up bars count), then every 24 bars.
* Sells always go in their own reply: proceeds never fund same-reply
  buys, so buys follow on a later batch with the cash in hand.  The
  transition is stateful and respects ``max_orders_per_bar`` by spreading
  sells over consecutive bars; a sell refused 3 times is abandoned so it
  cannot stall the rotation.
* Buys split available cash evenly over incoming symbols, each capped by
  ``max_weight_bps`` of equity and the symbol's ``weight_room``; orders
  below ``min_notional`` are skipped.  Caps and fees come from ``hello``
  at runtime -- none are assumed.  Slippage is capped at 300 bps.
* Deterministic: no clock, environment or randomness; ties break by
  symbol name.
"""

import os
import sys

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor")
)
import makefun_bars  # noqa: E402

LOOKBACK_BARS = 24
REBALANCE_EVERY = 24
TOP_N = 3
STOP_LOSS_BPS = 800  # sell when value is >8% below cost
BENCH_BARS = 24  # bars a stopped-out symbol sits out
MAX_SLIPPAGE_BPS = 300
MAX_SELL_ATTEMPTS = 3

_history = {}  # symbol -> latest close per batch seq (None before first bar)
_next_rebalance = None
_pending_target = None  # target list while a rebalance transition runs
_sell_attempts = {}
_benched_until = {}  # symbol -> first seq it may be bought again


def _record(state):
    for entry in state.hello["symbols"]:
        symbol = entry["symbol"]
        _history.setdefault(symbol, []).append(state.close(symbol))


def _slots(state):
    return min(TOP_N, int(state.hello["caps"]["max_open_positions"]))


def _target(state):
    seq = state.seq
    ranked = []
    for entry in state.hello["symbols"]:
        symbol = entry["symbol"]
        if seq < _benched_until.get(symbol, 0):
            continue
        closes = _history[symbol]
        if seq - LOOKBACK_BARS < 0 or seq >= len(closes):
            continue
        now, then = closes[seq], closes[seq - LOOKBACK_BARS]
        if now is None or then is None or then <= 0 or now <= then:
            continue
        ranked.append((-(now / then), symbol))
    ranked.sort()
    return [symbol for _, symbol in ranked[: _slots(state)]]


def _sell(state, symbol):
    return {
        "side": "sell",
        "symbol": symbol,
        "qty": state.positions[symbol].qty,
        "max_slippage_bps": MAX_SLIPPAGE_BPS,
    }


def _stop_loss_sells(state):
    """Holdings down more than 8% from cost, worst first, within the cap."""
    max_orders = int(state.hello["caps"]["max_orders_per_bar"])
    breached = []
    for symbol in sorted(state.positions):
        holding = state.positions[symbol]
        if holding.cost <= 0 or state.close(symbol) is None:
            continue
        value = state.value(symbol, holding.qty)
        if value is None or value < 0:
            continue  # unpriced/garbled valuation: never stop out on it
        # value < cost * (1 - 8%), compared exactly in integers.
        if value * 10_000 < holding.cost * (10_000 - STOP_LOSS_BPS):
            breached.append(symbol)
    orders = []
    for symbol in breached[:max_orders]:
        _benched_until[symbol] = state.seq + BENCH_BARS
        orders.append(_sell(state, symbol))
    return orders


def _buys(state, target):
    caps, fees = state.hello["caps"], state.hello["fees"]
    room = _slots(state) - len(state.positions)
    if room <= 0 or state.cash <= 0 or state.equity <= 0:
        return []  # never size a buy off empty cash or non-positive equity
    coming = [
        s
        for s in target
        if s not in state.positions
        and state.close(s)
        and state.seq >= _benched_until.get(s, 0)
    ][:room]
    if not coming:
        return []
    min_notional = int(fees["min_notional_quote_units"])
    by_weight = int(caps["max_weight_bps"]) * state.equity // 10_000
    slice_ = min(state.cash // len(coming), by_weight)
    orders = []
    for symbol in coming:
        amount = min(slice_, state.weight_room(symbol))
        if amount < min_notional or amount <= 0:
            continue
        orders.append(
            {
                "side": "buy",
                "symbol": symbol,
                "notional_quote_units": amount,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            }
        )
    return orders[: int(caps["max_orders_per_bar"])]


def _transition(state):
    global _pending_target
    target = _pending_target
    max_orders = int(state.hello["caps"]["max_orders_per_bar"])
    sells = []
    for symbol in sorted(s for s in state.positions if s not in target):
        if _sell_attempts.get(symbol, 0) >= MAX_SELL_ATTEMPTS:
            continue
        if len(sells) >= max_orders:
            break
        _sell_attempts[symbol] = _sell_attempts.get(symbol, 0) + 1
        sells.append(_sell(state, symbol))
    if sells:
        return sells
    _pending_target = None
    return _buys(state, target)


def on_batch(state, batch):
    global _next_rebalance, _pending_target
    _record(state)
    if _next_rebalance is None:
        _next_rebalance = max(LOOKBACK_BARS, state.warmup_bars)
    if state.warming_up:
        return []
    # The stop runs every bar and outranks everything else; a rebalance
    # transition simply resumes on the next batch.
    stops = _stop_loss_sells(state)
    if stops:
        if _pending_target is not None:
            # A stopped holding may still be in the pending target; drop it
            # so the transition does not buy it straight back.
            stopped = {o["symbol"] for o in stops}
            _pending_target = [s for s in _pending_target if s not in stopped]
        return stops
    if _pending_target is not None:
        return _transition(state)
    if state.seq < _next_rebalance:
        return []
    _next_rebalance = state.seq + REBALANCE_EVERY
    _pending_target = _target(state)
    _sell_attempts.clear()
    return _transition(state)


if __name__ == "__main__":
    makefun_bars.run(on_batch)
