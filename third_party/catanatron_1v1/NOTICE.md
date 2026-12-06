# Third-party bot: catanatron-1v1

Source: https://github.com/PeterLP123/catanatron-1v1, commit
`0762d78a3f87d0d17281c058e2d7b91ded94e4ed` (1 December 2026), by Peter
Prendergast, a fork of [Catanatron](https://github.com/bcollazo/catanatron) by
Bryan Collazo and contributors. Licence: GPL-3.0-or-later (`LICENSE`).

Only what the planner bot needs is here: its Rust source (`catan_rs/`), its
weights (`weights/`) and its public card counter (`python/public_belief.py`).
catan-review's balanced dice (`catanatron/models/dice_controller_balanced.py`)
come from the same commit.

Changes for catan-review (December 2026):

- the compiled module is called `catan_pl`, because ours is called `catan_rs`;
- `FRIENDLY_ROBBER_VP` is 3 instead of 2: on Colonist a player is protected
  until they have a third visible point. The weights were trained with the old
  value.
- balanced dice (`src/dice.rs`): `reshuffle` and `weights_for_player` keep the
  recent-roll counts through a reshuffle, as our copy of the dice does, so the
  two engines roll the same odds;
- longest road (`src/state.rs`, `compute_longest_road`): a road counts up to an
  opponent's building but not past it, as printed in the rules and as our
  engines now do;
- new function `review_playouts` (`src/lib.rs`): plays the review's simulated
  games inside this engine, the planner on both seats, used by the review
  engine "planner" (`review/planner_bridge.py`).

`review/tests/test_planner_engine.py` checks that this engine plays the same
game as Catanatron with the Colonist rules patch.

Build with `python third_party/catanatron_1v1/build.py`.
