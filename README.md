# Undervisited Radar

[![make.fun](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/ahmadcrypto/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4-entry/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/ahmadcrypto/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4-entry/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

An offline Python program that reads one snapshot of Roblox game records and
ranks the games under 25,000 total visits most likely to pass 100,000 visits
within the next 30 days. Entry for make.fun's
[Undervisited Radar: Rank the Next Roblox Breakout](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
bounty ($500 total).

## How it works

`main.py` reads a snapshot JSON from `/input/<id>.in` and writes
`{"ranked": [...]}` (at most 10 game ids, likeliest first) to
`/output/<id>.out`. Only games with fewer than 25,000 total visits are
ever picked.

* **Spike-proof level and growth.** A game's daily visits are noisy and a
  one-day spike that fades within days never breaks out. The level is the
  median of the nonzero daily visits of the last 7 days, and the growth
  rate is the Theil-Sen slope of log(daily visits) over the 14 days --
  the median of all pairwise slopes, which a single spike day cannot move.
* **Shrunk, capped, fading growth.** The slope is capped to [-0.05, 0.22]
  per day and shrunk by `npts / (npts + 2)`, where `npts` is the number
  of nonzero days: a 3-day-old game cannot support the same slope
  estimate as a 14-day one. Projected final visits are the current visits
  plus 30 days of geometric growth from the robust level at
  `exp(0.7 * slope)` per day; the 0.7 persistence factor is fitted,
  because raw exponential extrapolation overshoots.
* **Staying-power bonus.** Games are ranked by `log10(projected)` plus
  `8 * favorites/visits + 0.03 * avg_session_min`: in the simulation a
  game's staying power shows, noisily, in its favorite share and session
  length, and those two terms are what separates real growers from fading
  spikes and brand-new games with no history to judge.
* **Week-kind gate and caps.** The kind of week is read off the whole
  platform's drift, `R` = mean platform daily visits over the last 3 days
  divided by the mean over the first 3 days. `R < 1.08` means a week where
  nothing breaks out, so the answer is the empty list (any pick scores 0
  there). Quiet weeks (`R < 1.28`) cap at 3 picks, normal weeks
  (`R < 1.45`) at 7, viral weeks at 10. Only games with projected final
  visits of at least 90,000 are listed.

The program is pure arithmetic on the input: no randomness, no clock, no
network, so two runs on the same input write byte-identical output.

## Run it locally

```sh
python3 main.py <input.json> <output.json>
```

or, as the grader runs it, with the snapshot mounted at `/input` and an
empty `/output` directory (optionally via `MAKEFUN_INPUT_DIR` and
`MAKEFUN_OUTPUT_DIR`):

```sh
mkdir -p out && MAKEFUN_INPUT_DIR=examples/input MAKEFUN_OUTPUT_DIR=out python3 main.py
```

## Practice scores

Checked against all 13 public examples with the kit's own checker
(`examples/reference/checker/pack/main.ts`), bar 0.4 for p01-p12 and 1.0
for ex1:

| case | score | | case | score | | case | score |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ex1 | 1.0000 | | p05 | 0.4104 | | p09 | 0.7753 |
| p01 | 0.3869 | | p06 | 0.4483 | | p10 | 1.0000 |
| p02 | 0.6131 | | p07 | 0.4768 | | p11 | 1.0000 |
| p03 | 0.5307 | | p08 | 0.9216 | | p12 | 1.0000 |
| p04 | 0.4704 | | | | | | |

12 of 13 pass; average 0.6949 (0.6695 across p01-p12 alone). The one
miss, p01 at 0.3869, is a quiet week with only 2 breakouts, one of which
is a 3-day-old game whose daily visits were falling at the snapshot --
no signal in the data predicts it.
