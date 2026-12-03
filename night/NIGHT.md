# Night run — shared progress file

Every iteration of `night/run.sh` starts a fresh Claude that reads THIS file first
and updates it before it stops. It is the only memory between iterations: if it
is not written here, the next iteration doesn't know it happened.

## Goals (from Roel, 2026-12-03)

1. **Engine / harness.** The review must suggest the real best move, also for
   "ended the turn": *what should you have done instead* (e.g. "trade 4 Wool for
   Ore, then build a city"). The accuracy number is always high, even in lost
   games: fix it. Beyond these examples: hunt for such problems yourself and fix them.
2. **UI/UX from scratch.** Forget the current page's design. Clean, sharp, NOT an
   "AI look". Inspiration: chess.com's Game Review / analysis, but for Catan.

## Hard rules (never break)

- **No information leak.** A move is judged only on what that player could see.
  All simulations start from `review/infoset.py:sample_world`. `review/tests/` must
  pass after every change (`cd review && ../.venv/bin/python -m pytest -q tests`).
- Wording: "highest estimated chance to win", never claim certainty.
- Never play on, scrape or automate colonist.io.
- Git: work on branch `night-review-quality`, commit small working steps locally
  (message ends with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`).
  **Never push, never merge, never touch main.**
- Don't delete or overwrite existing reviews/games in `review/games`, `web/games`,
  `web/review.json`. New output goes in new files.
- Roel's taste: little text, every line must mean something; no decorative motion,
  no outlines on shapes, no gradients-and-glow "AI slop", no emoji icons.
- Machine has 8 cores, shared with Home Assistant etc.: at most ONE heavy
  simulation job at a time (`workers` ≤ 7). Start long jobs with `nohup setsid ... &`,
  write their PID + log path under "Running jobs", and check them next iteration
  instead of waiting.

## Useful facts

- Python: `~/catan-review/.venv/bin/python` (3.14). Engine: Catanatron (editable).
- RED in demo games = ValueFunctionPlayer with epsilon 0.12 (`review/generate.py`),
  i.e. nearly the SAME bot as the simulation policy → it naturally scores "Best" a
  lot. BLUE = AlphaBeta. Main mode is `1v1` (15 VP).
- A 1v1 review with 64 worlds, all decisions, 8 cores takes ~30 min.
- Screenshot a page: `night/shot.sh v2/index.html /tmp/x.png 1400x900`, then Read the png.
- Serve review page with import/export: `cd review && ../.venv/bin/python server.py`.

## Findings so far (first look, before the loop started)

- `analyze.py`: a move labelled "Good" (loss within 2× stderr) gets accuracy as if
  loss = 0 → 100. With 64 worlds stderr ≈ 3–7 %, so losses up to ~10 % score 100.
  Main suspect for "accuracy always high".
- chess.com formula on win-% loss: per-decision losses in Catan are small (a game
  has 50–150 decisions), so even bad players score ~90 per move. Needs a Catan
  scale, calibrated on bots of known strength (Random < VF eps 0.5 < VF eps 0.12 < AlphaBeta?).
- Game accuracy = plain mean (web/index.html `scored()`); chess.com uses a
  volatility-weighted mean + harmonic mean, which punishes blunders.
- Candidates are ranked by a 1-ply value function (`pick_candidates`): a bank trade
  lowers the hand so it rarely makes top 5, even when "trade → city" is best. So
  "ended turn, should have traded + built" can't be found. Fix: rank by value
  after the policy finishes the own turn, and show the best move as a *plan*
  (first action + the policy's continuation this turn, until END_TURN or a random
  event like buying a dev card), computed on a `sample_world` (no leak).
- Idea: store raw per-world win/loss per candidate in the review data, so accuracy
  formulas can be re-tuned offline without re-simulating.

## Backlog (pick the top open item; mark [~] while busy, [x] done + one line result)

### Goal 1 — engine
- [ ] E1. Store raw per-world results + candidate plans in review output (keep old fields working).
- [ ] E2. Turn plans: rank candidates by value after finishing own turn; best move shown as plan text ("Trade 4 Wool → Ore, then City on …"). Leak test for the plan.
- [ ] E3. Strength ladder data: save 1v1 games with RED = Random, VF eps 0.5, VF eps 0.12, AlphaBeta (≥3 games each), review them (32 worlds, raw data). Long job → background.
- [ ] E4. New accuracy: no "Good → 0" shortcut, Catan scale, chess.com-like aggregate. Tune on E3 data so stronger bots score clearly higher and lost games aren't automatically ~95. Write the results table here.
- [ ] E5. Self-audit: look for other wrong suggestions (robber, discards, dev cards, trades, setup); fix or list.
- [ ] E6. Re-review the demo games with the new engine into NEW files (web/games/*-v2.json).

### Goal 2 — UI (build in `web/v2/`, leave `web/index.html` alone until the end)
- [ ] U1. Design brief (in this file, ≤15 lines): layout, type, palette, chess.com elements mapped to Catan (eval bar = win chance, move list with classification marks, accuracy per player, key moments, win-chance graph, best-move overlay on the board, "show best line").
- [ ] U2. Build web/v2/index.html reading the existing review JSON format (+ new fields when present).
- [ ] U3. Screenshot desktop 1400x900 + phone 390x844, critique against rules, fix. Repeat.
- [ ] U4. Show plans / "what instead of ending the turn" once E2 data exists.

### Wrap-up (last iteration before 07:30)
- [ ] W1. Morning summary at the top of this file for Roel (Dutch, short): what changed, numbers, what to look at, open questions.

## Running jobs

(none)

## Log (newest last; one line per iteration: time, what was done, commit hash)

