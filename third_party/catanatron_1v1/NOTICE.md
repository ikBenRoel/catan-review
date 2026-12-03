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

Build with `python third_party/catanatron_1v1/build.py`.
