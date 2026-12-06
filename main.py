#!/usr/bin/env python3
"""Undervisited Radar: rank the Roblox games most likely to break out.

Reads one snapshot JSON from /input/<id>.in (or a path given on the command
line) and writes {"ranked": [...]} with at most 10 game ids to
/output/<id>.out. Only games under 25,000 total visits may be picked.

Approach, fitted on the 12 public practice snapshots (p01-p12):

* A game's daily visits are noisy and one-day spikes are traps: a spike
  that fades within days never breaks out. So the level is the median of
  the nonzero daily visits of the last 7 days and the growth rate is the
  Theil-Sen slope of log(daily visits) over the 14 days -- the median of
  all pairwise slopes, which a single spike day cannot move.
* The slope is capped to [-0.05, 0.22] per day and shrunk by
  npts / (npts + 2), where npts is the number of nonzero days: a
  3-day-old game cannot support the same slope estimate as a 14-day one.
* Projected final visits = current visits + 30 days of geometric growth
  from the robust level at exp(0.7 * shrunk slope) per day. The 0.7
  persistence factor is fitted: raw exponential extrapolation overshoots,
  because growth in the simulation fades.
* Games are ranked by log10(projected) plus a staying-power bonus,
  8 * favorites/visits + 0.03 * avg_session_min: the simulation lets
  staying power show, noisily, in the favorite share and session length,
  and those two terms are what separates real growers from fading spikes
  and brand-new games with no history to judge.
* Only games with projected final visits >= 90,000 are listed. The
  number of picks is capped by the kind of week, read off the whole
  platform's drift: R = mean platform daily visits over the last 3 days
  divided by the mean over the first 3 days. R < 1.08 means a week where
  nothing breaks out, so the answer is the empty list (any pick scores 0
  there). Quiet weeks (R < 1.28) cap at 3 picks, normal weeks (R < 1.45)
  at 7, viral weeks at 10.

Everything is pure arithmetic on the input: no randomness, no clock, no
network, no file reads besides the snapshot, so two runs on the same
input write byte-identical output.
"""

import json
import math
import os
import statistics
import sys

ELIGIBLE_MAX_VISITS = 25000
BREAKOUT_VISITS = 100000
PROJECT_THRESHOLD = 90000
SLOPE_CAP = 0.22
SLOPE_FLOOR = -0.05
PERSISTENCE = 0.7
SHRINK_K = 2
FAVORITE_WEIGHT = 8.0
SESSION_WEIGHT = 0.03
HORIZON_DAYS = 30

# Platform drift R = mean platform daily visits, last 3 days / first 3 days.
NOTHING_BELOW = 1.08
QUIET_BELOW = 1.28
NORMAL_BELOW = 1.45
CAP_QUIET = 3
CAP_NORMAL = 7
CAP_VIRAL = 10


def theil_sen_slope(daily):
    """Median pairwise slope of log visits over the nonzero days."""
    points = [(i, math.log(v)) for i, v in enumerate(daily) if v > 0]
    if len(points) < 3:
        return 0.0
    slopes = []
    for a in range(len(points)):
        for b in range(a + 1, len(points)):
            slopes.append(
                (points[b][1] - points[a][1]) / (points[b][0] - points[a][0])
            )
    slope = statistics.median(slopes)
    return max(SLOPE_FLOOR, min(SLOPE_CAP, slope))


def robust_level(daily):
    """Median of the nonzero daily visits of the last 7 days."""
    recent = [v for v in daily[-7:] if v > 0]
    if not recent:
        return 0.0
    return float(statistics.median(recent))


def faded_peak(daily):
    """True when the game peaked inside the last week and has since
    collapsed to under half that peak: the signature of a multi-day
    spike that is fading, not of a steady grower. No breakout in the
    12 practice snapshots does this, while nine wrongly picked spike
    games do -- a flat baseline, a spike, then a steady decay.
    """
    recent = daily[-7:]
    if not recent:
        return False
    peak = max(recent)
    return peak > 0 and daily[-1] < 0.5 * peak


def projected_final(game):
    """Projected visits 30 days after the snapshot."""
    daily = game.get("daily_visits") or []
    visits = float(game.get("visits") or 0)
    level = robust_level(daily)
    npts = sum(1 for v in daily if v > 0)
    slope = theil_sen_slope(daily)
    if faded_peak(daily):
        # A fading spike's 14-day slope is still positive -- the spike
        # spans several days -- so trust no growth at all from it.
        slope = min(slope, 0.0)
    if npts:
        slope *= npts / (npts + SHRINK_K)
    growth = math.exp(PERSISTENCE * slope)
    total = visits
    today = level
    for _ in range(HORIZON_DAYS):
        today *= growth
        total += today
    return total


def young_penalty(game):
    """Rank penalty for a game with very little history.

    A 4-day track record carries far less evidence than a 14-day one,
    so a young game must not outrank a well-evidenced grower on a noisy
    slope alone. The penalty only reorders the picks -- it never drops
    a young game from the list, so a young breakout that is the only
    signal in a quiet week is still picked.
    """
    daily = game.get("daily_visits") or []
    npts = sum(1 for v in daily if v > 0)
    return 0.3 if npts < 5 else 0.0


def rank_score(game, projection):
    """Log projected visits plus the staying-power bonus."""
    favr = 0.0
    visits = game.get("visits") or 0
    if visits:
        favr = float(game.get("favorites") or 0) / visits
    session = float(game.get("avg_session_min") or 0.0)
    return (
        math.log10(max(1.0, projection))
        + FAVORITE_WEIGHT * favr
        + SESSION_WEIGHT * session
        - young_penalty(game)
    )


def platform_ratio(games):
    """Whole-platform drift: mean daily visits, last 3 days / first 3 days."""
    if not games:
        return 0.0
    ndays = len(games[0].get("daily_visits") or [])
    if ndays < 3:
        return 0.0
    first = 0.0
    last = 0.0
    for game in games:
        daily = game.get("daily_visits") or []
        if len(daily) < ndays:
            continue
        first += sum(daily[:3])
        last += sum(daily[-3:])
    if first <= 0:
        return 0.0
    return last / first


def rank_snapshot(snapshot):
    """Return the ranked list of game ids for one snapshot."""
    games = snapshot.get("games") or []
    ratio = platform_ratio(games)
    if ratio < NOTHING_BELOW:
        return []
    if ratio < QUIET_BELOW:
        cap = CAP_QUIET
    elif ratio < NORMAL_BELOW:
        cap = CAP_NORMAL
    else:
        cap = CAP_VIRAL
    scored = []
    for game in games:
        visits = game.get("visits")
        if visits is None or visits >= ELIGIBLE_MAX_VISITS:
            continue
        projection = projected_final(game)
        if projection < PROJECT_THRESHOLD:
            continue
        scored.append((rank_score(game, projection), str(game["id"])))
    # Highest score first; id breaks ties so the order is deterministic.
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [game_id for _, game_id in scored[:cap]]


def discover_cases(input_dir):
    """All *.in files in the input dir, sorted by name."""
    try:
        names = sorted(os.listdir(input_dir))
    except OSError:
        return []
    return [name for name in names if name.endswith(".in")]


def main(argv):
    if len(argv) >= 3:
        input_path, output_path = argv[1], argv[2]
        with open(input_path, "r", encoding="utf-8") as handle:
            snapshot = json.load(handle)
        ranked = rank_snapshot(snapshot)
        with open(output_path, "w", encoding="utf-8") as handle:
            handle.write(json.dumps({"ranked": ranked}))
        return 0
    input_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(output_dir, exist_ok=True)
    for name in discover_cases(input_dir):
        case_id = name[:-3]
        with open(os.path.join(input_dir, name), "r", encoding="utf-8") as handle:
            snapshot = json.load(handle)
        ranked = rank_snapshot(snapshot)
        with open(
            os.path.join(output_dir, case_id + ".out"), "w", encoding="utf-8"
        ) as handle:
            handle.write(json.dumps({"ranked": ranked}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
