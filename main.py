#!/usr/bin/env python3
"""Undervisited Radar: rank the next Roblox breakout.

Reads one snapshot of game records per input file and writes the ids
of the eligible games (under 25,000 visits) most likely to pass
100,000 total visits within the 30 days after the snapshot, likeliest
first, at most 10 of them. An empty list is a valid answer.

Model, per eligible game:

* winsorize its daily-visits series at twice the series median, so a
  one-day spike that fades within days cannot masquerade as growth;
* take the level as the mean of the last three winsorized days;
* fit the growth factor g as exp() of the least-squares slope of the
  log of the winsorized series, clamped to [0.88, 1.20] per day;
* estimate staying power rho from the favorites share and the
  average session length, and let the growth premium (g - 1) decay
  by rho on each projected day;
* project 30 days forward and keep the games whose projected total
  (visits at the snapshot plus the projected 30 days) reaches 90,000,
  ranked by that total.

Week gate: when the median log-slope of the established games
(25,000 visits or more) falls below -0.015, the whole platform is
sliding, nothing is breaking out, and the answer is an empty list.

Deterministic; Python standard library only.
"""

import json
import math
import os
import sys
from statistics import median

ELIGIBLE_VISITS = 25000      # a game is eligible below this many visits
PICK_TOTAL = 90000           # projected total a pick must reach
HORIZON_DAYS = 30            # the projection window after the snapshot
MAX_PICKS = 10
GROWTH_MIN = 0.88            # daily growth factor clamp, low end
GROWTH_MAX = 1.20            # daily growth factor clamp, high end
WINSOR_CAP = 2.0             # winsorize at this multiple of the median
GATE_SLOPE = -0.015          # week gate on the established games' slope


def winsorize(series):
    """Cap each day of the series at WINSOR_CAP times its median."""
    if not series:
        return []
    cap = WINSOR_CAP * median(series)
    if cap <= 0:
        return [float(v) for v in series]
    return [min(float(v), cap) for v in series]


def log_slope(series):
    """Least-squares slope of log(value) over the days value > 0."""
    pts = [(i, math.log(v)) for i, v in enumerate(series) if v > 0]
    if len(pts) < 3:
        # Two points make a slope out of pure noise: a game seen for
        # two days has shown no trend worth projecting yet.
        return 0.0
    n = len(pts)
    mean_x = sum(p[0] for p in pts) / n
    mean_y = sum(p[1] for p in pts) / n
    num = sum((x - mean_x) * (y - mean_y) for x, y in pts)
    den = sum((x - mean_x) ** 2 for x, _ in pts)
    if den == 0:
        return 0.0
    return num / den


def growth_factor(series):
    """Daily growth factor: exp of the log slope, clamped."""
    g = math.exp(log_slope(series))
    return max(GROWTH_MIN, min(GROWTH_MAX, g))


def staying_power(game):
    """How long growth lasts, from favorites share and session time."""
    visits = game.get("visits") or 0
    fav_share = (game.get("favorites") or 0) / visits if visits else 0.0
    session = game.get("avg_session_min") or 0.0
    return 0.80 + 1.2 * fav_share + 0.005 * session


def projected_total(game, series):
    """Visits at the snapshot plus the projected next 30 days."""
    visits = game.get("visits") or 0
    if not series:
        return float(visits)
    tail = series[-3:]
    level = sum(tail) / len(tail)
    premium = growth_factor(series) - 1.0
    # Staying power above 1 means the premium never decays; it must
    # not compound upward, or tiny fast games project to absurdity.
    rho = min(staying_power(game), 1.0)
    value = level
    decay = 1.0
    gained = 0.0
    for _ in range(HORIZON_DAYS):
        gained += value
        value *= 1.0 + premium * decay
        decay *= rho
    return visits + gained


def rank_games(snapshot):
    """The ranked pick list for one snapshot (possibly empty)."""
    games = snapshot.get("games", [])
    eligible = []
    established_slopes = []
    for game in games:
        series = winsorize(game.get("daily_visits") or [])
        if (game.get("visits") or 0) >= ELIGIBLE_VISITS:
            established_slopes.append(log_slope(series))
        else:
            eligible.append((game, series))

    # Week gate: a sliding platform means a no-breakout week.
    if established_slopes and median(established_slopes) < GATE_SLOPE:
        return []

    scored = []
    for game, series in eligible:
        total = projected_total(game, series)
        if total >= PICK_TOTAL:
            scored.append((total, game["id"]))
    # Highest projected total first; id order breaks ties so the
    # output is byte-for-byte deterministic.
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [game_id for _, game_id in scored[:MAX_PICKS]]


def run(in_dir, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    for name in sorted(os.listdir(in_dir)):
        if not name.endswith(".in"):
            continue
        with open(os.path.join(in_dir, name), "r", encoding="utf-8") as fh:
            snapshot = json.load(fh)
        ranked = rank_games(snapshot)
        out_name = name[: -len(".in")] + ".out"
        with open(os.path.join(out_dir, out_name), "w", encoding="utf-8") as fh:
            fh.write(json.dumps({"ranked": ranked}, separators=(",", ":")))
            fh.write("\n")


def main(argv):
    in_dir = argv[1] if len(argv) > 1 else "/input"
    out_dir = argv[2] if len(argv) > 2 else "/output"
    run(in_dir, out_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
