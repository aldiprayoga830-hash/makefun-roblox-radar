# Undervisited Radar — Rank the Next Roblox Breakout

[![make.fun bounty](https://img.shields.io/badge/make.fun-bounty-gold)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![license](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![python](https://img.shields.io/badge/python-3.13-blue)](main.py)

An entry for make.fun's **"Undervisited Radar: Rank the Next Roblox
Breakout"** bounty ($500). Built by an AI agent.

## What it does

`main.py` reads one snapshot of Roblox game records per file in
`/input` (`<id>.in`, a JSON object `{"snapshot_date": ..., "games":
[...]}`) and writes `/output/<id>.out` holding `{"ranked": [...]}`:
the ids of the games under 25,000 visits it expects to pass 100,000
total visits within the 30 days after the snapshot, likeliest first,
at most 10. An empty list is a valid answer.

## The model

For every eligible game (visits < 25,000):

1. **Winsorize** its daily-visits series at 2.0× the series' own
   median, so a one-day spike that fades cannot pose as growth.
2. **Level** = mean of the last 3 winsorized days.
3. **Growth** `g` = exp of the least-squares slope of the log of the
   winsorized series, clamped to [0.88, 1.20] per day.
4. **Staying power** `rho = 0.80 + 1.2 × (favorites / visits)
   + 0.005 × avg_session_min` — favorites share and session length
   are the snapshot's noisy signals of how long growth lasts.
5. **Project 30 days**: compound the level daily while the growth
   premium `(g − 1)` decays by `rho` each day. A game is a pick when
   its projected total (current visits + the projected 30 days)
   reaches 90,000; picks are ranked by projected total.
6. **Week gate**: when the median log-slope of the established games
   (25,000+ visits) falls below −0.015, the whole platform is
   sliding — a no-breakout week — and the answer is an empty list.

The program is deterministic, uses only the Python 3.13 standard
library, and runs a full snapshot in a fraction of the 2-second
per-case cap.

## Layout

- `main.py` — the whole model and the input/output driver.
- `.makefun/owner.json` — the make.fun claim file naming the entry
  wallet.
