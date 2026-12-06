# Brief: native planner playouts

**Status (6 Dec 2026): done.** Engine `"planner"` (`review/planner_bridge.py`,
`catan_pl.review_playouts`); the rule differences below are fixed in all
engines (lockstep 2000/2000 random games); `test_planner_playout.py` passes,
the slow test included. The planner is the default engine wherever it is built
(1 vs 1 games; others fall back to the value bot). Kept below as written.

## Goal

Let the review's simulated games be played by PeterLP123's planner instead of
Catanatron's value bot, fast enough for normal reviews. Today a review only
measures how a position goes between two weak value bots; that overrates
comebacks and can pick the wrong opening spot (`mixed.json`, `multi_*.json`).

The planner is already Rust (`third_party/catanatron_1v1/catan_rs`, built as
`catan_pl`), with its own Colonist 1v1 engine. Measured on 16 threads:

| | Time |
|---|---|
| Planner without neural network, one move | 0.21 ms |
| v1 / v2 (with networks), one move | 3.3 / 24 ms |
| Planner vs planner, whole game, inside `catan_pl` | ~500 games/s |
| Same planner driven from Python on Catanatron (today's experiment) | ~5 games/s per core |

So the work is: play the whole simulated game inside `catan_pl`.

## What to build

1. **Fix the known rule difference in `catan_pl`** (see "Known
   difference"), so its engine plays exactly the game our reviews use.
2. **A native playout function in `catan_pl`** (`lib.rs`), e.g.
   `playout_wins(py_worlds, viewer, candidates, seeds, turn_cap, threads, policy) -> list[list[int]]`:
   - for each sampled world (a Catanatron `Game`, already sampled for the
     viewer by `infoset.sample_world`): copy it in once with
     `sync_from_py_game`, then for each candidate: copy the state, apply the
     candidate, play to the end with the policy on both seats, return the
     winner seat (or none after `turn_cap` turns, as `analyze.PLAYOUT_TURN_CAP`);
   - every candidate in a world uses the same random stream (seeded with that
     world's seed), so differences come from the move, as in the other engines;
   - parallel over worlds with rayon, GIL released (like `evaluate_py_candidates_rollouts`);
   - policy, in two parts (`v2:6+spsa` in the experiment): PeterLP123 v2
     with its networks (`nnue_*_v2_ens5.json`, weights as `bots.py` passes
     them) for the first 6 turns after the candidate move, then the planner
     without network (`nnue_weight=0`, `open_nnue_weight=0`) to the end; both
     with params from `weights/spsa_leaf_params_v1.json`, `beam_width=12`,
     `max_depth=4`. Make T a parameter (0 = no network at all). Measured over
     4 games (`compare_multi.py`): this mix recommended the same opening
     settlement as v2-all-game in 7 of 8 and never a clearly worse one; the
     planner without network alone did so in 2 of 8.
3. **An engine `"planner"` in `review/analyze.py`** (`ENGINES`, `estimate`),
   with a small bridge module like `rust_bridge.wins`. The worlds are sampled
   in Python as now; Rust gets only sampled worlds, never the real game.
4. **Keep the default engine unchanged**; Roel decides when to switch, after
   comparing reviews.

Don't touch the value-bot engines (`rust/`, Python) or their tests.

## Known difference (found 6 Dec 2026, 300 random games)

`review/tests/test_planner_engine.py` replays games in both engines in
lockstep (same moves, random outcomes forced) and compares position, legal
moves and dice odds after every step. Up to the first difference below,
everything matches; nothing else differed in 300 games.

**Balanced dice at a reshuffle.** With fewer than 13 of the 36 dice cards
left (from the 25th roll), `catan_pl` zeroes `recent_counts` in `dice.rs`
(`reshuffle` and `weights_for_player`), as PeterLP123's original Python did.
Our copy in the rules patch (`dice_controller_balanced.py`) was changed on
purpose to keep the recent-roll counts through a reshuffle, because the
original could push them below zero. Every game differs from then on (chance
of a 7: e.g. 0.165 vs 0.205). Make `catan_pl` match ours: keep `recent_counts`
at a reshuffle and in `weights_for_player`; the `recent_ring` pop then can't
underflow, since the counts it decrements are kept.

A second difference was fixed on our side on 6 Dec 2026: Catanatron didn't
count a road that ends at an opponent's building; it now does (rules patch,
`board.py longest_acyclic_path`; same change in `rust/src/apply.rs`), as
`catan_pl` already did.

## Done when

- `review/tests/test_planner_engine.py`: the `xfail(strict=True)` tests pass;
  remove those markers, the `KNOWN` set and the "up to a known difference"
  tests. `python tests/test_planner_engine.py 2000` reports 2000/2000.
- `review/tests/test_planner_playout.py` (skipped until `"planner"` is in
  `analyze.ENGINES`) passes, including the slow agreement test
  (`RUN_SLOW=1`): same seeds same result, no leak, ≥100 games/s on 8 threads,
  win chances within noise of the Python reference.
- The whole suite still passes (`cd review && ../.venv/Scripts/python -m pytest -q tests`;
  `test_rust.py::test_playouts_break_ties_like_python` already failed before
  this work).
- Build instructions in `third_party/catanatron_1v1/NOTICE.md` and the
  README section on suggestion bots are updated; changes to PeterLP123's code
  are listed in NOTICE.md (GPL).

## Context

- Experiment script: `experiments/mixed-playouts/mixed.py` (settings `0`,
  `v2:250`, `spsa:250`, `v2:6+spsa`); results `mixed*.json`, `multi_*.json`.
- Build the planner: `.venv/Scripts/python third_party/catanatron_1v1/build.py`
  (Windows; on the home server `.venv/bin/python`). Restart a running server.
- Rule number one of the project: a move is judged only on what the player
  could see. The world is sampled before Rust sees it; Rust must not get the
  real game.
