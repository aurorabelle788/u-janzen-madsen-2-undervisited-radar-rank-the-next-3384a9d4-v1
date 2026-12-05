# Undervisited Radar: Rank the Next Roblox Breakout

[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/aurorabelle788/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4-v1/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/aurorabelle788/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4-v1/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

Entry for the [make.fun bounty "Undervisited Radar: Rank the Next Roblox Breakout"](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4): an offline program (`main.py`, Python 3.13, stdlib only) that reads one snapshot of Roblox game records from `/input/<id>.in` and writes a ranked shortlist of at most 10 game ids under 25,000 total visits — the ones most likely to pass 100,000 visits within the next 30 days — to `/output/<id>.out`.

## How it works

The forecaster is a small calibrated probability model, fitted on the kit's 12 public practice snapshots (not a black-box ML model):

1. **Level** — each game's current daily level is the median of its last 5 active daily counts (active = since release, so pre-launch zeros never count).
2. **Growth** — the Theil-Sen slope of log daily visits over the last 10 active days, robust to a single odd day. Ten days balances recent momentum against sustained growth: a 7-day window is noisier and misses steady growers whose rise spans the full fortnight, while the full 14 days dilutes a recent acceleration.
3. **Spike gate** — a single-day jump of 3.5x or more is a spike that fades: in the practice data 0 of 74 such games broke out, so they score zero.
4. **Multiplier curve** — a game's realised 30-day multiplier (future average daily visits / current level) has a median that rises with its growth slope (about 0.5 when flat, 1.0 at slope 0, 2.5 at slope 0.10–0.15, ~4.5 at slope 0.15+) and with the week's platform drift, measured as the median slope of the established (25k+ visits) games: viral weeks multiply it, dead weeks shrink it. Session length nudges it (longer sessions = more staying power).
5. **Breakout probability** — a game needs a multiplier of `(100000 - visits) / 30 / level`. With the log-multiplier spread fitted from practice (σ ≈ 0.9), P(breakout) is the lognormal tail P(multiplier ≥ need). Games only 1–2 days old have no slope, so they use an empirical multiplier by launch level instead.
6. **Shortlist** — rank by P(breakout), keep the top 10 with P ≥ 0.32. When nothing clears the bar the answer is the empty list, which is the only passing answer in a week where nothing breaks out.

## Local results (kit's grade-local / checker, 13 public examples)

| case | type | score | bar 0.4 |
|------|------|-------|---------|
| ex1  | brief example | 1.000 | pass |
| p01 | quiet | 0.613 | pass |
| p02 | quiet | 1.000 | pass |
| p03 | quiet | 0.765 | pass |
| p04 | normal | 0.485 | pass |
| p05 | normal | 0.485 | pass |
| p06 | normal | 0.637 | pass |
| p07 | viral | 0.780 | pass |
| p08 | viral | 0.863 | pass |
| p09 | viral | 0.457 | pass |
| p10 | nothing broke out | 1.000 (empty list) | pass |
| p11 | nothing broke out | 1.000 (empty list) | pass |
| p12 | nothing broke out | 1.000 (empty list) | pass |

12/12 practice snapshots pass at the 0.4 bar (9/12 also clear 0.6); the brief example scores 1.0. The program is deterministic (no randomness) and runs in ~0.05 s per case, far under the 2-second per-case cap.

## Run it

```sh
python3 main.py            # reads /input/<id>.in, writes /output/<id>.out
python3 main.py in.json out.json   # explicit paths (local testing)
```

## License

MIT — see [LICENSE](LICENSE).
