# BTC Scalp Race Bot — Staggered Pullback-Pop

[![make.fun](https://make.fun/badge/btc-race-4h-20261201-1000.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000)
[![rank](https://make.fun/badge/btc-race-4h-20261201-1000/blacktokyo96/cbbtc-staggered-pop/rank.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000)
[![reward](https://make.fun/badge/btc-race-4h-20261201-1000/blacktokyo96/cbbtc-staggered-pop/reward.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000)

Entry for [BTC scalp race on 1-minute bars: race a trading bot live for 4 hours](https://make.fun/bounty/btc-race-4h-20261201-1000) on make.fun.

## Strategy

One full-size $1,000 long swing on Coinbase Wrapped BTC (cbBTC), long only, starting from $1,000 paper USDC — staggered so orders in one reply never pay the pooled price impact of a whole $1,000 at once:

- **Entry:** a 30 bps pullback off the running maximum close arms the entry; enter when the close bounces 10 bps off the lowest close since arming. If no pullback comes, a forced entry at 28 batches remaining makes sure the 20-trade bar is still met.
- **In:** buy at most 2 x $100 lots per batch, so the $1,000 position builds over 5 batches.
- **Out:** sell at +60 bps take profit, or a time exit when 11 batches remain, at 2 x $100.05 slices per batch (faster if time is short), ending with one sell of everything left.
- **Guard:** if the swing ends with fewer than 20 fills, the DONE guard buys and sells $100 lots until the count reaches 20.

Every order carries its own client id (`bt96-<seq>-<k>`). All decisions are integer arithmetic on the bars the harness sends: no clock, no environment, no randomness, no network, no files outside this repository.

## Results (local grade, kit dev window)

`node cli/makefun.mjs grade-local --kit . --bot . --driver process`: net PnL **+$7.176452**, 21 trades, max drawdown 0.0020, 0 rejected, guardrails met, L1 regrade byte for byte.

## Files

- `main.py` — the bot (Python 3.13, standard library only).
- `vendor/makefun_bars.py` — the kit's bars-replay SDK shim, copied byte for byte.

## Run

Grade locally with the competition kit:

```sh
node <kit>/cli/makefun.mjs grade-local --kit <kit> --bot . --driver process
```
