# Undervisited Radar

[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/ahmadcrypto/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4-entry/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/ahmadcrypto/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4-entry/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

A small offline forecaster that scans a snapshot of Roblox games and
picks the undervisited ones most likely to break out — the quiet games
sitting under 25,000 visits today that could pass 100,000 within a
month. It reads one JSON snapshot and writes a ranked shortlist of at
most ten game ids, ordered most-likely-first.

## The idea

A breakout needs two things: a real audience right now, and growth that
is still alive. The program measures both from the 14 days of daily
visits each game carries:

- **Level** — the median of the nonzero daily visits over the last 7
  days. A median, not a mean, so one lucky day cannot inflate it.
- **Growth** — a Theil–Sen slope of the log of daily visits, which is
  robust to noisy days. The slope only counts when at least 3 days are
  nonzero, is capped to the range [-0.05, 0.22] per day, and is shrunk
  toward zero for games with little history.
- **Faded peak** — if the most recent day is under half of the best day
  of the last week, the spike is treated as over and the slope is capped
  at zero. A game that already peaked does not get to ride its old
  numbers.
- **Projection** — the level is grown geometrically for 30 days with a
  persistence of 0.8 on the daily rate, and the result is added to the
  game's current visits. A game is picked only when that projection
  reaches 80,000 visits.
- **Rank score** — `log10(projection) + 8 * (favorites / visits) +
  0.03 * (average session minutes)`, minus 0.3 for games with fewer
  than 5 nonzero days. Favorites share and session length are the
  snapshot's only hints at staying power, so they nudge the order
  without ever overriding the projection itself.

## Reading the week, not just the game

A snapshot is one week of the whole platform, and the platform's mood
matters as much as any single game. The program compares the platform's
total daily visits over the last 3 days with the first 3 days:

- If the ratio is under 1.08, the week looks dead — nothing is breaking
  out, and the answer is an empty list. Guessing in a dead week only
  costs points.
- When 9 or more games clear the projection floor, the week is viral
  and up to 10 picks are made.
- Otherwise the cap is 7 when the drift ratio is at least 1.5, and 3
  below that — a quiet week only earns a short, confident list.

## Running it

Python 3.13, standard library only, fully deterministic (the same
input always produces the same bytes).

```sh
python3 main.py /input/<id>.in /output/<id>.out
```

With no arguments it scans the input directory for `*.in` files and
writes the matching `*.out` files. `MAKEFUN_INPUT_DIR` and
`MAKEFUN_OUTPUT_DIR` set the directories instead of the defaults
`/input` and `/output`.

The answer is `{"ranked": ["g123", "g45", ...]}` — an empty list when
the week looks dead or no game clears the floor.

## Local results

Graded on the kit's 12 public practice snapshots plus the worked
example with the kit checker, the program passes 13 of 13 cases with
an average score of 0.79. The three no-breakout weeks all return an
empty list (score 1.0), and the worked example picks `g114` alone
(score 1.0).

## Files

- `main.py` — the whole forecaster, one file, no dependencies.
- `LICENSE` — MIT.
