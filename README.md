# Solana 1H Paper Sprint (Top-3 Momentum + 8% Stop)

[![make.fun · u-bryanphan-solana-1h-bar-paper-8d67937f](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-8d67937f.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-8d67937f?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-solana-1h-bar-paper-8d67937f)
[![make.fun rank](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-8d67937f/mytlyy0745/solana-1h-paper-sprint-20261222/rank.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-8d67937f/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-solana-1h-bar-paper-8d67937f)
[![make.fun reward](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-8d67937f/mytlyy0745/solana-1h-paper-sprint-20261222/reward.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-8d67937f?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-solana-1h-bar-paper-8d67937f)


Entry for the make.fun competition: https://make.fun/c/u-bryanphan-solana-1h-bar-paper-8d67937f

Repository: https://github.com/mytlyy0745/solana-1h-paper-sprint-20261222

## How it works

A bars-replay/v1 trading bot. Every 24 hourly bars it ranks the universe
by trailing 24-bar return and holds the top 3 symbols with a strictly positive
return, leaving the rest in cash. Between rebalances it checks every holding
each bar and immediately sells any position worth more than 8% less than its
cost basis; a stopped-out symbol is benched for 24 bars so it cannot be bought
straight back. Sells go in their own reply and buys follow once proceeds land;
buy slices split cash evenly, capped by `max_weight_bps`, with caps/fees read
from `hello` at runtime and slippage capped at 300 bps. Fully deterministic.
`vendor/makefun_bars.py` is the official make.fun Python shim, vendored
byte-identical as documented.

## Running

The grader runs it as `python3 -P -s main.py`, speaking
agent-fun/bars-replay/v1 (one JSON line per batch) on stdin/stdout.

## License

MIT -- see [LICENSE](LICENSE). Copyright (c) 2026 mytlyy0745.

<sub>Entered on [make.fun](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-8d67937f?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-solana-1h-bar-paper-8d67937f)</sub>
