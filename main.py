#!/usr/bin/env python3
"""Undervisited Radar: rank the Roblox games under 25k visits most likely to
pass 100k visits within 30 days.

Method (fitted on the kit's 12 public practice snapshots):
  * For each eligible game, take L = median of its last 5 active daily
    counts and s = Theil-Sen slope of log daily visits over its last 10
    active days (active = since release, so launch zeros never inflate
    it). Ten days balances recent momentum against sustained growth:
    a 7-day window is noisier and misses steady growers whose rise
    spans the full fortnight, while the full 14 days dilutes a recent
    acceleration.
  * A single-day jump of 3.5x or more is a spike that fades: in the
    practice data 0 of 74 such games broke out, so they score 0.
  * Otherwise the game's future 30-day multiplier (realised avg daily
    visits / L) has a median that rises with s (about 0.5 flat, 1.0 at
    s=0, 2.5 at s=0.10-0.15, 4.5 at s=0.15-0.20) and with the week's
    platform drift (median slope of the established games): viral weeks
    multiply it, dead weeks shrink it. Session length nudges it
    (longer sessions = more staying power).
  * Breakout needs a multiplier of need = (100000 - visits) / 30 / L.
    With log-multiplier spread sigma, P(breakout) is the lognormal tail
    P(mult >= need). Games aged 1-2 days have no slope; they use an
    empirical multiplier by launch level instead.
  * Rank by P, keep the top 10 with P >= 0.32. When nothing clears the
    bar (a week where nothing breaks out) the answer is the empty list,
    which is the only passing answer there.

Reads the single /input/<id>.in snapshot, writes {"ranked": [...]} to
/output/<id>.out. Stdlib only, deterministic, no network, no randomness.
"""

import json
import math
import os
import statistics
import sys

# --- fitted constants (from the 12 public practice snapshots) -------------

# Median realised 30-day multiplier (future avg daily / current level) by
# Theil-Sen log-slope of the last 10 active days, spike games excluded.
# Log-interpolated between knots.
MULT_KNOTS = [
    (-0.10, 0.54), (0.00, 1.02), (0.05, 1.24), (0.10, 2.46),
    (0.15, 4.46), (0.20, 4.00), (0.30, 4.50), (0.40, 4.50),
]

# Median multiplier for 1-2-day-old games, by launch level (no slope yet).
YOUNG_MULT = [(500, 0.92), (900, 1.42), (1400, 0.90), (float("inf"), 0.40)]

SPIKE_RATIO = 3.5   # a single-day jump this big never sustained (0/74)
WEEK_K = 35.0       # platform-drift factor: exp(WEEK_K * platform slope)
SESS_EXP = 0.3      # session-length exponent on the multiplier
SIGMA = 0.9         # spread of log(multiplier) around its median
YOUNG_SIGMA = 1.05
PICK_BAR = 0.32     # minimum breakout probability to list a game
MAX_PICKS = 10
VISIT_CAP = 25000
TARGET = 100000


def theil_slope(vals):
    """Median pairwise slope of log(v+1); robust to one odd day."""
    ys = [math.log(v + 1) for v in vals]
    slopes = []
    for i in range(len(ys)):
        for j in range(i + 1, len(ys)):
            slopes.append((ys[j] - ys[i]) / (j - i))
    return statistics.median(slopes) if slopes else 0.0


def max_day_ratio(active):
    """Largest day-over-day jump in the last 7 active days (>= 1)."""
    worst = 1.0
    window = active[-7:]
    for prev, cur in zip(window[:-1], window[1:]):
        if prev > 0:
            worst = max(worst, cur / prev)
    return worst


def base_multiplier(slope):
    if slope <= MULT_KNOTS[0][0]:
        return MULT_KNOTS[0][1]
    if slope >= MULT_KNOTS[-1][0]:
        return MULT_KNOTS[-1][1]
    for (x0, y0), (x1, y1) in zip(MULT_KNOTS, MULT_KNOTS[1:]):
        if x0 <= slope <= x1:
            t = (slope - x0) / (x1 - x0)
            return math.exp(math.log(y0) * (1 - t) + math.log(y1) * t)
    return 1.0


def young_multiplier(level):
    for cap, mult in YOUNG_MULT:
        if level < cap:
            return mult
    return YOUNG_MULT[-1][1]


def norm_cdf(z):
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def breakout_prob(game, platform_slope):
    daily = game["daily_visits"]
    age = game["days_since_release"]
    active = daily[max(0, len(daily) - age):] or daily
    level = statistics.median(active[-5:])
    if level <= 0:
        return 0.0
    need = ((TARGET - game["visits"]) / 30.0) / level
    if need <= 0:
        return 1.0
    if age <= 2:
        mu = math.log(young_multiplier(level))
        sigma = YOUNG_SIGMA
    else:
        if max_day_ratio(active) >= SPIKE_RATIO:
            return 0.0
        slope = theil_slope(active[-10:])
        mult = base_multiplier(slope)
        mult *= max(0.4, min(math.exp(WEEK_K * platform_slope), 2.5))
        sess = game["avg_session_min"] / 13.0
        mult *= max(0.6, min(sess ** SESS_EXP, 1.6))
        mu = math.log(mult)
        sigma = SIGMA
    z = (math.log(need) - mu) / sigma
    return 1.0 - norm_cdf(z)


def rank_games(games):
    established = [g for g in games
                   if g["visits"] >= VISIT_CAP and len(g["daily_visits"]) >= 7]
    if established:
        platform_slope = statistics.median(
            [theil_slope(g["daily_visits"]) for g in established])
    else:
        platform_slope = 0.0
    scored = []
    for game in games:
        if game["visits"] >= VISIT_CAP:
            continue
        p = breakout_prob(game, platform_slope)
        if p > 0.0:
            scored.append((p, game["id"]))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [gid for p, gid in scored[:MAX_PICKS] if p >= PICK_BAR]


def find_case():
    """Return (input_path, output_path) for this run's single case."""
    if len(sys.argv) >= 3:
        return sys.argv[1], sys.argv[2]
    in_dir = "/input"
    out_dir = "/output"
    names = sorted(n for n in os.listdir(in_dir) if n.endswith(".in"))
    if not names:
        raise FileNotFoundError("no .in file under /input")
    case_id = names[0][:-3]
    return os.path.join(in_dir, names[0]), os.path.join(out_dir, case_id + ".out")


def main():
    in_path, out_path = find_case()
    with open(in_path, "r", encoding="utf-8") as fh:
        snapshot = json.load(fh)
    ranked = rank_games(snapshot["games"])
    out_dir = os.path.dirname(out_path)
    if out_dir:  # bare filename (e.g. local `main.py in.json out.json`)
        os.makedirs(out_dir, exist_ok=True)  # makedirs("") would raise
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump({"ranked": ranked}, fh)
        fh.write("\n")


if __name__ == "__main__":
    main()
