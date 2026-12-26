"""Hourly Solana paper bot: buy shallow dips inside uptrends.
Score = EMA trend (10h vs 40h) + 5h momentum + dip vs 20h high:
1-9% pullback in an uptrend is the entry, >16% is a breakdown.
Max 3 names ~27% each, enter >+1.3%, leave <-0.9% (hysteresis),
hard-exit -7%/+20%. Paper money, stdlib + vendored makefun_bars.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

FAST, SLOW, MOM, HIGH, MAX_HOLD, WEIGHT_BPS = 10, 40, 5, 20, 3, 2700
BUY_AT, SELL_AT, STOP, TAKE = 0.013, -0.009, -0.07, 0.20
MAX_IMPACT, SLIP = 85, 170
closes_by_symbol, last_trade = {}, {}


def ema(values, span):
    alpha, out = 2.0 / (span + 1.0), float(values[0])
    for v in values[1:]:
        out += alpha * (float(v) - out)
    return out


def score(closes):
    if len(closes) < SLOW or min(closes[-HIGH:]) <= 0 or closes[-1 - MOM] <= 0:
        return None
    price = float(closes[-1])
    trend = ema(closes[-30:], FAST) / ema(closes[-80:], SLOW) - 1.0
    momentum = price / float(closes[-1 - MOM]) - 1.0
    dip = 1.0 - price / float(max(closes[-HIGH:]))
    dip_term = dip if (0.01 <= dip <= 0.09 and trend > 0) else (-dip if dip > 0.16 else 0.0)
    return 2.4 * trend + 0.85 * momentum + 0.6 * dip_term


def on_batch(state, batch):
    fresh = set()
    for bar in batch["bars"]:
        fresh.add(bar["symbol"])
        hist = closes_by_symbol.setdefault(bar["symbol"], [])
        hist.append(int(bar["c"]))
        del hist[:-240]
    if state.warming_up:
        return []
    scores = {s: v for s in fresh if (v := score(closes_by_symbol[s])) is not None}
    orders, held = [], dict(state.positions)
    max_orders = int(state.hello["caps"]["max_orders_per_bar"])
    min_notional = int(state.hello["fees"]["min_notional_quote_units"])
    for symbol, pos in list(held.items()):
        if len(orders) >= max_orders:
            break
        pnl = state.value(symbol, pos.qty) / pos.cost - 1.0 if pos.cost > 0 else 0.0
        cooled = state.seq - last_trade.get(symbol, -99) >= 2
        weak = cooled and scores.get(symbol, 0.0) < SELL_AT and symbol in scores
        if pnl <= STOP or pnl >= TAKE or weak:
            orders.append({"side": "sell", "symbol": symbol, "qty": pos.qty,
                           "max_slippage_bps": SLIP})
            last_trade[symbol] = state.seq
            del held[symbol]
    cash = state.cash
    for symbol, value in sorted(scores.items(), key=lambda kv: -kv[1]):
        if len(orders) >= max_orders or len(held) >= MAX_HOLD:
            break
        if symbol in held or value < BUY_AT or state.seq - last_trade.get(symbol, -99) < 3:
            continue
        amount = min(state.equity * WEIGHT_BPS // 10000, cash, state.weight_room(symbol))
        impact = state.impact_bps(symbol, amount) if amount > 0 else None
        if impact and impact > MAX_IMPACT:
            amount = amount * MAX_IMPACT // impact
        if amount < max(min_notional, 1):
            continue
        orders.append({"side": "buy", "symbol": symbol,
                       "notional_quote_units": amount, "max_slippage_bps": SLIP})
        cash -= amount
        held[symbol] = True
        last_trade[symbol] = state.seq
    return orders


if __name__ == "__main__":
    makefun_bars.run(on_batch)
