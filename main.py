#!/usr/bin/env python3
"""Undervisited Radar: rank Roblox games under 25,000 visits most likely
to pass 100,000 visits within 30 days.

Reads one snapshot JSON ({"snapshot_date": ..., "games": [...]}) and writes
a ranked shortlist {"ranked": [ids]} of at most 10 eligible games.

Method (all deterministic, standard library only):
  * Level: median of the nonzero daily visits over the last 7 days.
  * Growth: Theil-Sen slope of log daily visits over the 14 days, credited
    only when at least 3 days are nonzero, capped to [-0.05, 0.22] per day
    and shrunk by npts / (npts + 2).
  * Faded peak: when the last day is under half the max of the last 7 days,
    the slope is capped at 0 (a one-day spike that already faded).
  * Projection: 30 days forward, geometric, with persistence 0.8 applied
    to the daily growth rate.
  * Rank score: log10(projected total) + 8 * (favorites / visits)
    + 0.03 * (average session minutes), minus 0.3 for games with fewer
    than 5 nonzero days (young-game penalty).
  * Only games whose projected total reaches 80,000 are picked.
  * Platform drift: ratio of the platform's average daily visits over the
    last 3 days to the first 3 days. Below 1.08 the week looks dead and
    the answer is an empty list.
  * Pick cap: 10 in a viral week (9+ games clear the floor), otherwise
    3 or 7 depending on drift.
"""

import json
import math
import os
import sys
from pathlib import Path

ELIGIBLE_VISITS = 25000
BREAKOUT_TARGET = 100000
PROJECTION_FLOOR = 80000
MAX_PICKS = 10
SLOPE_MIN = -0.05
SLOPE_MAX = 0.22
PERSISTENCE = 0.8
DRIFT_EMPTY_BELOW = 1.08
VIRAL_PASSING_COUNT = 9


def median(values):
    vals = sorted(values)
    n = len(vals)
    if n == 0:
        return 0.0
    mid = n // 2
    if n % 2:
        return float(vals[mid])
    return (vals[mid - 1] + vals[mid]) / 2.0


def theil_sen_log_slope(daily):
    """Median pairwise slope of log daily visits over nonzero days."""
    pts = [(i, math.log(v)) for i, v in enumerate(daily) if v > 0]
    npts = len(pts)
    if npts < 3:
        return 0.0, npts
    slopes = []
    for a in range(npts):
        ia, la = pts[a]
        for b in range(a + 1, npts):
            ib, lb = pts[b]
            slopes.append((lb - la) / (ib - ia))
    return median(slopes), npts


def project_total(visits, level, slope):
    """Projected total visits 30 days out: current visits plus the
    geometric sum of the next 30 days of daily visits."""
    if level <= 0:
        return float(visits)
    g = slope * PERSISTENCE
    if abs(g) < 1e-12:
        future = level * 30.0
    else:
        future = level * (((1.0 + g) ** 30 - 1.0) / g)
    return visits + future


def score_game(game):
    """Return (rank_score, projected_total) for one eligible game."""
    daily = [float(v) for v in game.get("daily_visits", [])]
    visits = float(game.get("visits", 0) or 0)
    favorites = float(game.get("favorites", 0) or 0)
    session = float(game.get("avg_session_min", 0) or 0)

    last7 = daily[-7:] if daily else []
    level = median([v for v in last7 if v > 0])

    slope, npts = theil_sen_log_slope(daily)
    slope = max(SLOPE_MIN, min(SLOPE_MAX, slope))
    slope *= npts / (npts + 2.0)

    if last7:
        peak = max(last7)
        if peak > 0 and daily[-1] < 0.5 * peak:
            slope = min(slope, 0.0)

    projected = project_total(visits, level, slope)

    fav_rate = (favorites / visits) if visits > 0 else 0.0
    rank = math.log10(projected) if projected > 0 else 0.0
    rank += 8.0 * fav_rate
    rank += 0.03 * session
    if npts < 5:
        rank -= 0.3
    return rank, projected


def platform_drift(games):
    """Ratio of platform-wide daily visits, last 3 days vs first 3 days."""
    first = 0.0
    last = 0.0
    for game in games:
        daily = game.get("daily_visits", []) or []
        if len(daily) >= 3:
            first += sum(daily[:3])
            last += sum(daily[-3:])
    if first <= 0:
        return 1.0
    return last / first


def rank_snapshot(snapshot):
    games = snapshot.get("games", []) or []
    drift = platform_drift(games)
    if drift < DRIFT_EMPTY_BELOW:
        return []

    passing = []
    for game in games:
        visits = game.get("visits", 0) or 0
        if visits >= ELIGIBLE_VISITS:
            continue
        rank, projected = score_game(game)
        if projected >= PROJECTION_FLOOR:
            passing.append((rank, game["id"]))

    if not passing:
        return []

    if len(passing) >= VIRAL_PASSING_COUNT:
        cap = MAX_PICKS
    elif drift >= 1.5:
        cap = 7
    else:
        cap = 3

    passing.sort(key=lambda item: (-item[0], item[1]))
    return [gid for _, gid in passing[:cap]]


def process_file(in_path, out_path):
    with open(in_path, "r", encoding="utf-8") as fh:
        snapshot = json.load(fh)
    ranked = rank_snapshot(snapshot)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump({"ranked": ranked}, fh)
        fh.write("\n")


def main(argv):
    if len(argv) >= 3:
        process_file(Path(argv[1]), Path(argv[2]))
        return 0

    in_dir = Path(os.environ.get("MAKEFUN_INPUT_DIR", "/input"))
    out_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    inputs = sorted(in_dir.glob("*.in"))
    if not inputs:
        # No mounted case: still write a valid empty answer so the run
        # never crashes on a missing input.
        out_dir.mkdir(parents=True, exist_ok=True)
        with open(out_dir / "answer.out", "w", encoding="utf-8") as fh:
            json.dump({"ranked": []}, fh)
            fh.write("\n")
        return 0
    for in_path in inputs:
        process_file(in_path, out_dir / (in_path.stem + ".out"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
