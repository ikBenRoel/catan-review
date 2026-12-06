# Catan Game Review

A chess.com-style review for Catan: replay a finished game, and for each of your
decisions see your estimated chance to win, the best option, and a label
(Best, Good, Inaccuracy, Mistake, Blunder).

## Rule number one: no information leak

A move is only judged on what the player could see at that moment. Every
simulation starts from `review/infoset.py:sample_world`, which keeps the board,
your hand, card counts and the bank, and re-shuffles everything else:
opponents' hands and dev cards, the dev deck order, future dice, and the hidden
parts of the log. `review/tests/test_no_leak.py` proves it: two games that look
identical to you but differ in hidden cards and future dice get exactly the
same review.

## What is reused (not built here)

- **Rules engine and bots:** [Catanatron](https://github.com/bcollazo/catanatron)
  (GPL-3.0). Its value-function bot is the policy every seat follows in the
  simulations; its AlphaBeta bot plays Blue in the demo game.
- **Game data:** the 43,947-game Colonist dataset (Catan-data/dataset) is
  offline as of Dec 2026. Players can record their own Colonist games with
  [ColonyHistorian](https://github.com/lemeryfertitta/ColonyHistorian); a
  converter from that format to Catanatron is the next step. The demo uses a
  Catanatron bot game.

## Rules

The main mode, `colonist`, follows Colonist's ranked 1 vs 1: first to 15
points, you discard on a 7 only with more than 9 cards, the friendly robber
protects a player until they have a third *visible* point, and the dice are
balanced. The balanced dice are an imitation (from PeterLP123/catanatron-1v1)
that Colonist has not confirmed; trading between players is left out. The modes
`1v1` and `4p` keep Catanatron's default rules, for older saved games. Reviews
made before December 4, 2026 are in `archive/`.

The rule changes sit in the `catanatron` submodule, which points to the
original repository. They are kept here as a patch. After a fresh clone:

```bash
git submodule update --init
git -C catanatron apply ../patches/catanatron-colonist-rules.patch
```

## Suggestion bots

In the review desk (`app/`, Settings, "Bot that suggests a move") you choose who
suggests a move at each of your decisions. Every bot only gets a sampled world,
never the real game. Won against the value bot under the `colonist` rules, 400
games, both colors on the same maps (`experiments/bot-onderzoek/colonist_match.py`):

| Bot | Won | Time per decision, 16 processes at once |
|---|---|---|
| PeterLP123 v2 (default) | 98.5% ± 1.2 | 22 ms |
| PeterLP123 v1 | 97.3% ± 1.6 | 5 ms |
| Rollout 32 (uses the value bot as its opponent model) | 86.5% ± 3.3 | 153 ms |

Rollout 128, AlphaBeta, the value bot and the contender can be chosen too; they
were not measured under these rules. This says how strong a bot is against the
value bot, not against people. With the Rust or Python engine the win chances come from games the value bot
plays out, so they can disagree with a suggestion.

The planner also plays the simulated games themselves, by default when it is
built: engine "Planner (1 vs 1)" under Advanced (`review/planner_bridge.py`). For 6 turns after the
move under review both seats play PeterLP123 v2, then the planner without its
networks, all inside the Rust engine. Over 4 games this chose the same opening
spot as v2 for the whole game in 7 of 8 and never a clearly worse one; the value
bot did in 4 of 8 (`experiments/mixed-playouts/`). It is about 20 times slower
than the Rust value bot. Games that aren't 1 vs 1 fall back to the value bot.

The PeterLP123 bot is GPL-3.0-or-later code by Peter Prendergast, see
`third_party/catanatron_1v1/NOTICE.md`. Build it once with
`.venv/Scripts/python third_party/catanatron_1v1/build.py`.

## Run

```bash
cd review
../.venv/bin/python -m pytest -q tests                 # leak and engine tests
../.venv/bin/python save_games.py 22                     # play + save a demo game
../.venv/bin/python build.py --game games/game_22.pkl --worlds 64 --out review_22.json
cp review_22.json ../web/review.json                     # page reads web/review.json
```

## Import and export

```bash
cd review
../.venv/bin/python server.py                            # http://127.0.0.1:8765
```

On the page:

- **Export → Game file**: the game itself (`*.game.json`), to review again
  with other settings or on another machine.
- **Export → Full review**: the review data of the page, to open elsewhere
  without reviewing again.
- **Import**: drop a game file or a review file. A review file opens straight
  away (no server needed). A game file is replayed and checked by the server,
  then you choose the settings and start the review:
  - player to review, all or only the main decisions;
  - method: *fixed* (N worlds per decision) or *adaptive* (start with N,
    add worlds while the best move is unclear, up to a maximum, stop at a
    chosen certainty);
  - options compared per decision, CPU cores, analysis seed.
  Reviews run one at a time on the server, with progress, a time estimate and
  cancel; a review cut off by a server restart resumes from its checkpoint.
  Finished reviews appear in the game list (`web/games/index.json`).

Same from the command line:

```bash
../.venv/bin/python gamefile.py export games/1v1_103.pkl game_103.json
../.venv/bin/python gamefile.py check game_103.json
../.venv/bin/python build.py --game game_103.json --method adaptive --start 32 --cap 256 \
    --viewer RED --decisions all --candidates 5 --out review.json
```

A game file stores the seed, mode and every action with its result (rolls,
draws, steals), plus the map and seating as a check: a file whose board or
seats don't match its seed is refused rather than replayed wrongly. Games from
other sources (e.g. Colonist) still need a converter to this format.

## Rust engine

The simulated games can be played by a Rust port of the parts of Catanatron
they use (`rust/`, GPL-3.0 like Catanatron). Sampling the worlds, choosing the
options and labelling stay in Python, which is also the fallback and the
reference. It needs [Rust](https://rustup.rs) and, on Windows, the Visual
Studio C++ tools.

```bash
.venv/Scripts/python rust/build.py        # Linux: .venv/bin/python
```

Once built (restart a running server), reviews use Rust by default. To use
Python instead, pick it under Advanced on the import page, or pass
`--engine python` to `build.py`. Without the build everything runs on Python.

Of equally good moves the value bot takes the first, and which one comes first
changes win chances a lot. Playouts therefore list moves the way the Python
engine does (`rust/src/pyorder.rs`).

Checks, from `review/reference/` after building:

```bash
python compare.py rules --games 5000   # same moves and same position, step by step
python compare.py replay               # the saved games, from their logs
python compare.py bot --worlds 2       # same values and same bot moves
python order.py                        # Python's own road order, rebuilt
python speed.py                        # speed per core and per thread
python review_compare.py               # a whole review: Python against Rust
```

## Files

- `review/infoset.py`: builds the worlds a player could be in (the no-leak layer)
- `review/analyze.py`: candidate moves, simulations, labels, accuracy
- `review/generate.py`: demo game, with 1-for-1 player trades added (Catanatron bots never offer trades)
- `review/build.py`: replays a saved game (.pkl or game file) and writes the page data
- `review/gamefile.py`: portable game files (export, import, checks)
- `review/server.py`: serves the page, runs imported reviews in a queue
- `rust/`: the Rust engine; `review/rust_bridge.py` connects it
- `web/index.html`: the review page
