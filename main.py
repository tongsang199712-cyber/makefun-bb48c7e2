"""Hourly Solana paper bot A: trend-plus-dip (bars-replay/v1).

Each hourly bar, symbols are ranked by EMA trend (10h vs 40h), 5h
momentum and distance below the 20h high. A shallow dip inside an
uptrend scores best; a deep dip is treated as a breakdown. At most
3 names are held, with hysteresis on entry/exit scores. Exits fire
on a broken trend, a 7% stop or a 20% take-profit. The bot is
deterministic, paper-money only, and uses only the standard library
plus the vendored makefun_bars shim.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

FAST, SLOW, MOMENTUM_BARS, HIGH_BARS = 10, 40, 5, 20
MAX_HOLDINGS = 3
TARGET_WEIGHT_BPS = 2700
BUY_SCORE, SELL_SCORE = 0.013, -0.009
STOP_LOSS, TAKE_PROFIT = -0.07, 0.20  # stop caps drawdown well under 25%
MAX_IMPACT_BPS, SLIPPAGE_BPS = 85, 170

history = {}
last_trade_seq = {}


def ema(values, span):
    if not values:
        return None
    alpha = 2.0 / (span + 1.0)
    out = float(values[0])
    for value in values[1:]:
        out += alpha * (float(value) - out)
    return out


def score_symbol(closes):
    if len(closes) < SLOW:
        return None
    price = float(closes[-1])
    if price <= 0:
        return None
    trend = ema(closes[-FAST * 3:], FAST) / ema(closes[-SLOW * 2:], SLOW) - 1.0
    momentum = price / float(closes[-1 - MOMENTUM_BARS]) - 1.0
    recent_high = float(max(closes[-HIGH_BARS:]))
    dip = 1.0 - price / recent_high if recent_high > 0 else 0.0
    if 0.01 <= dip <= 0.09 and trend > 0:
        dip_term = dip
    elif dip > 0.16:
        dip_term = -dip
    else:
        dip_term = 0.0
    return 2.4 * trend + 0.85 * momentum + 0.6 * dip_term


def on_batch(state, batch):
    fresh = set()
    for bar in batch["bars"]:
        symbol = bar["symbol"]
        fresh.add(symbol)
        closes = history.setdefault(symbol, [])
        closes.append(int(bar["c"]))
        if len(closes) > 240:
            del closes[:-240]
    if state.warming_up:
        return []
    scores = {}
    for symbol in fresh:
        value = score_symbol(history.get(symbol, []))
        if value is not None:
            scores[symbol] = value
    orders = []
    max_orders = int(state.hello["caps"]["max_orders_per_bar"])
    min_notional = int(state.hello["fees"]["min_notional_quote_units"])
    held = dict(state.positions)
    for symbol, holding in list(held.items()):
        if len(orders) >= max_orders:
            break
        value = state.value(symbol, holding.qty)
        pnl = (value / holding.cost - 1.0) if holding.cost > 0 else 0.0
        score = scores.get(symbol)
        cooled = state.seq - last_trade_seq.get(symbol, -99) >= 2  # 2-bar exit cooldown
        if pnl <= STOP_LOSS or pnl >= TAKE_PROFIT or (cooled and score is not None and score < SELL_SCORE):
            orders.append({"side": "sell", "symbol": symbol, "qty": holding.qty,
                           "max_slippage_bps": SLIPPAGE_BPS})
            last_trade_seq[symbol] = state.seq
            del held[symbol]
    ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    cash_left = state.cash
    for symbol, score in ranked:
        if len(orders) >= max_orders or len(held) >= MAX_HOLDINGS:
            break
        if symbol in held or score < BUY_SCORE:
            continue
        if state.seq - last_trade_seq.get(symbol, -99) < 3:
            continue
        target = state.equity * TARGET_WEIGHT_BPS // 10000
        amount = min(target, cash_left, state.weight_room(symbol))
        impact = state.impact_bps(symbol, amount) if amount > 0 else None
        if impact is not None and impact > MAX_IMPACT_BPS:
            amount = amount * MAX_IMPACT_BPS // max(impact, 1)
        if amount < max(min_notional, 1):
            continue
        orders.append({"side": "buy", "symbol": symbol,
                       "notional_quote_units": amount,
                       "max_slippage_bps": SLIPPAGE_BPS})
        cash_left -= amount
        held[symbol] = True
        last_trade_seq[symbol] = state.seq
    return orders


if __name__ == "__main__":
    makefun_bars.run(on_batch)
