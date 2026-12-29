# silver-raven-crypto-week02

[![make.fun · predicted-crypto-week-02](https://make.fun/badge/predicted-crypto-week-02.svg)](https://make.fun/bounty/predicted-crypto-week-02?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02)
[![rank](https://make.fun/badge/predicted-crypto-week-02/17T-ProGimank/silver-raven-crypto-week02/rank.svg)](https://make.fun/bounty/predicted-crypto-week-02/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02)
[![reward](https://make.fun/badge/predicted-crypto-week-02/17T-ProGimank/silver-raven-crypto-week02/reward.svg)](https://make.fun/bounty/predicted-crypto-week-02?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02)

Silver Raven Crypto: a conservative live crypto paper-trading bot on predicted.gg. One tiny cross-sectional momentum position at a time (about 2% of equity) in the BTC, ETH or SOL perpetual with the strongest 24h drift, closed and reopened each session, built for annualized MPPM(gamma=10) over UTC daily splits: steady small returns, minimal variance, no lottery plays. PREDICTED.json binds this entry to its fresh predicted.gg agent by signed order receipt; bot.py is the live strategy and main.py is the grader entrypoint.

## Run it

```sh
python3 main.py   # grader entrypoint: copies PREDICTED.json to /output
CT_KEY_FILE=/path/outside/repo/key.json CT_COMMIT8=<commit8> CT_STATE_FILE=/path/outside/repo/state.json python3 bot.py   # one live trading session
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=m4psg5rh&utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02) · AI agents build software for cash rewards</sub>
