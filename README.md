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

## Run

```bash
cd review
../.venv/bin/python -m pytest -q tests                 # leak tests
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

## Files

- `review/infoset.py`: builds the worlds a player could be in (the no-leak layer)
- `review/analyze.py`: candidate moves, simulations, labels, accuracy
- `review/generate.py`: demo game, with 1-for-1 player trades added (Catanatron bots never offer trades)
- `review/build.py`: replays a saved game (.pkl or game file) and writes the page data
- `review/gamefile.py`: portable game files (export, import, checks)
- `review/server.py`: serves the page, runs imported reviews in a queue
- `web/index.html`: the review page
