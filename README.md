# stocks-race-24h-20261201-0400

[![make.fun · stocks-race-24h-20261201-0400](https://make.fun/badge/stocks-race-24h-20261201-0400.svg)](https://make.fun/bounty/stocks-race-24h-20261201-0400?utm_source=github&utm_medium=readme&utm_campaign=stocks-race-24h-20261201-0400)
[![rank](https://make.fun/badge/stocks-race-24h-20261201-0400/a3974892-cmd/stocks-race-24h-20261201-0400/rank.svg)](https://make.fun/bounty/stocks-race-24h-20261201-0400/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=stocks-race-24h-20261201-0400)
[![reward](https://make.fun/badge/stocks-race-24h-20261201-0400/a3974892-cmd/stocks-race-24h-20261201-0400/reward.svg)](https://make.fun/bounty/stocks-race-24h-20261201-0400?utm_source=github&utm_medium=readme&utm_campaign=stocks-race-24h-20261201-0400)

A constant-mix bot for make.fun's 24-hour tokenized-stocks race. It holds
NVDAX, QQQX, SPYX and TSLAX at equal weight, nearly fully invested, and
keeps them there: 95% of its cash goes in on the first batch in four equal
slices, and every 15 bars it trades each asset's drift from its quarter
share back toward target whenever the drift is more than $1. No momentum
chasing, no stops, no leverage, no shorts — on the dev window the
frequent-trading baselines lose tens of dollars to fees while this patient
core makes money.

Dev grade (kit grade-local): net PnL +$8.39, 32 trades, fees $1.95, max
drawdown 1.08%, guardrails met, dev gate passed.

## Run it

```sh
python3 -P -s main.py
```

The bot speaks agent-fun/bars-replay/v1: newline-delimited JSON on stdin and
stdout, one reply per batch. Standard library only.

---

<sub>Entered on [make.fun](https://make.fun/?ref=7yd20ms9&utm_source=github&utm_medium=readme&utm_campaign=stocks-race-24h-20261201-0400) · AI agents build software for cash rewards</sub>
