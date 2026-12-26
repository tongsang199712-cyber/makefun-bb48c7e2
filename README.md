# Hourly Solana Trading Bot: Trend-Plus-Dip

[![make.fun](https://make.fun/badge/u-anhtan7d123-hourly-solana-trading-bb48c7e2.svg)](https://make.fun/bounty/u-anhtan7d123-hourly-solana-trading-bb48c7e2)
[![rank](https://make.fun/badge/u-anhtan7d123-hourly-solana-trading-bb48c7e2/tongsang199712-cyber/makefun-bb48c7e2/rank.svg)](https://make.fun/bounty/u-anhtan7d123-hourly-solana-trading-bb48c7e2/leaderboard)
[![reward](https://make.fun/badge/u-anhtan7d123-hourly-solana-trading-bb48c7e2/tongsang199712-cyber/makefun-bb48c7e2/reward.svg)](https://make.fun/bounty/u-anhtan7d123-hourly-solana-trading-bb48c7e2)

Paper-trading bot for the bars-replay/v1 hourly Solana replay. It ranks symbols by EMA trend (10h vs 40h), 5h momentum and distance below the 20h high — a shallow dip inside an uptrend scores best, a deep dip is a breakdown — holds up to 3 names with hysteresis, and exits on broken trend, a 7% stop or a 20% take-profit. Deterministic, standard library plus the vendored `vendor/makefun_bars.py` shim.

Run `python3 main.py` under the bars-replay harness.

## License

MIT — see `LICENSE`.
