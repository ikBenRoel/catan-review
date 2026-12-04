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
- Machine (Linux server "home") has 8 cores / 14 GB, shared with Home Assistant etc.: at most ONE heavy
  simulation job at a time (`workers` ≤ 7). Start long jobs with `nohup setsid ... &`,
  write their PID + log path under "Running jobs", and check them next iteration
  instead of waiting.
- **No hours-long simulations.** Estimate a job's run time BEFORE starting it
  (e.g. time one decision or one game first). If it would take longer than
  **25 minutes**, don't run it: make it smaller (fewer games, fewer worlds,
  "main" decisions only, fewer candidates) until it fits, or skip it and note why.

## Useful facts (updated 00:15 after pulling main — READ THIS)

- **main moved a lot** (12 commits pulled at 00:10, Roel works mostly on Windows in
  `C:\Users\roelb\catan-review` and pushes). First read `README.md`, `app/README.md`,
  `PLAN.md`, `BOT-ONDERZOEK.md`. Keep code cross-platform (Windows too).
- Main mode is now `colonist` (Colonist ranked 1v1: 15 VP, discard only >9 cards,
  friendly robber, balanced dice). The rules live in a patch on the `catanatron`
  submodule (`patches/catanatron-colonist-rules.patch`, applied locally; never
  commit inside `catanatron/`).
- **Rust engine is built** here: `review/catan_rs.so` (rust/) and `review/catan_pl.so`
  (PeterLP123 planner, the default suggestion bot). Cargo: `~/.cargo/bin` (add to PATH).
  After changing Rust code: `.venv/bin/python rust/build.py`. Simulations are ~1,400
  games/s now, so far more is possible within 25 minutes than before.
- **The real UI is the review desk app**: `app/` (server: FastAPI + WebSocket,
  `.venv/bin/python -m app.server` → http://127.0.0.1:8800; UI: React/TS in `app/ui/src`,
  `cd app/ui && npm run build`). The old static page `web/` is legacy.
- **Review logic exists twice**: `review/analyze.py` (build.py / old page) and
  `app/server/analysis.py` (the app, e.g. line ~406 also does "Good → 0"). Engine
  changes must land in the app's path too (preferably shared code, not a 3rd copy).
- Tests: `cd review && ../.venv/bin/python -m pytest -q tests` (32, ~2.5 min) and
  `.venv/bin/python -m pytest -q app/tests` (15). All passed at 00:15.
- Suggestions: a bot (PeterLP123 v2 by default, `review/bots.py`) suggests a move at
  each decision and joins the compared candidates. Win chances still come from
  value-bot playouts.
- Screenshot: `night/shot.sh http://127.0.0.1:8800/ /tmp/x.png 1400x900` (start the app
  server first, kill it after; it starts analysing a game in the background = CPU).
- Iteration 1 (on stale code) made E1 changes; they are parked in `git stash@{0}`
  ("iter1 E1 on stale code"): look at them for ideas, re-do on the new code.

## Findings (iteration 2)

- Rust reviews are FAST: a whole colonist game, 64 worlds × 8 options, all decisions ≈ 10 s (6 workers).
  Big jobs (hundreds of games, 256+ worlds) fit in 25 min now.
- Shared working tree: a background job importing review/*.py breaks when an agent edits those files.
  Run long jobs from a frozen copy (`git archive <hash> review | tar -x -C ~/x` + copy *.so), as run.sh does.
- Old accuracy in the new UI: 90.3 in a LOST game with 2 blunders + 5 mistakes (colonist_200). New formula fixes the scale.
- Ladder pkl games stay untracked in review/games/ladder_*.pkl (the review JSONs embed the game).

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

## Design decisions (lead, iteration 1)

- **E2 plans.** Candidate = first action; on a `sample_world`, execute it, then let the
  viewer's policy continue while it is still the viewer's own PLAY_TURN, stopping at
  END_TURN or any random event (dice, dev-card buy, robber steal). Rank candidates by
  value_fn after that continuation (not 1-ply). Plan text = the action sequence
  ("Trade 4 Wool → Ore, then City on …"). Candidate pool: all playable actions scored
  this way (cap pool to ~30 by 1-ply prefilter + all trades + END_TURN if needed).
- **E4 accuracy.** (a) loss_adj = max(0, loss − k·stderr) instead of Good→0 (selection
  bias of the max); (b) per-move score = 100·exp(−loss_adj/s); (c) game accuracy =
  mean of stakes-weighted mean and harmonic mean (chess.com style), stakes = spread of
  candidate win rates, trivial decisions (stakes≈0) excluded. Tune k, s on E3 ladder so
  Random ≪ VF0.5 < VF0.12, and record the table. Raw data (E1) makes this offline.
- **Ordering.** E3 ladder reviews run with the pre-E2 candidate picker (E1 raw data
  only) so the long job can start tonight; E4 tunes the formula on that; E6 re-reviews
  demo games with the full engine.

## Backlog (pick the top open item; mark [~] while busy, [x] done + one line result)

### Goal 1 — engine
- [x] E1. Raw per-world bits + paired stderr + option count in build.py output (`raw`, `stderr`, `n_candidates_total`); the app already stores bits per world. (edb93bc)
- [x] E2. Turn plans (ebf0180): `analyze.continue_turn/plan_for`, pick_candidates scores after the rest of the own turn (prefilter 30 + all bank trades + END_TURN); build.py `bp`, app option `plan` (best option). Leak test in tests/test_plans.py. Speed ≈1.03×. Example: played End turn 6% → best "Bank trade: 3 Ore for 1 Lumber, then Settlement on …" 25%. Plan = one sampled world; stops at dice/dev buy/steal.
- [x] E3. Ladder: `review/ladder.py`, `night/ladder/run.sh` → 50 reviews in `night/ladder/*.json` (5 levels × seeds 901–910, 64 worlds, 8 options, all decisions, raw bits). ~10 min total. RED win rate vs VF: random 0, vf50 .1, vf12 .1, vf .2, ab .6.
- [x] E4. New accuracy (0ab343b), shared in `analyze.py` (`accuracy(loss, stderr)`, `stakes`, `game_accuracy`), used by app + UI.
  move = 100·exp(−max(0, loss − 1·se)/0.08); game = stakes-weighted mean (stakes = best−worst option rate, skip < 0.02).
  Ladder (mean game acc, `night/ladder/tune_acc.py`): | | random | vf50 | vf12 | vf | ab | lost vf/ab | rank-corr |
  old 75/83/89/90/92, lost 90, ρ .54 → new 34/50/62/67/74, lost 67, ρ .63. Harmonic/chess.com mix scored worse (ρ ≤ .62, too harsh).
  Labels now from the same adjusted loss (d79d842: Good ≤.01 → acc ≥88, Inaccuracy ≤.04 ≥61, Mistake ≤.10 ≥29, else Blunder).
  Caveats: 10 games/level; playout policy = VF so VF-like play is favoured; labels (Good/Mistake…) still use old thresholds.
- [ ] E5. Self-audit: look for other wrong suggestions (robber, discards, dev cards, trades, setup); fix or list.
- [ ] E7. Validate E4 on a held-out, bigger ladder (now cheap): seeds 911–940, 128 worlds, from a frozen copy at the current commit (WITH E2 candidates). Check the means stay ordered and ρ holds; re-tune if not.
- [ ] E8. Labels (Good/Inaccuracy/Mistake/Blunder) still use old fixed thresholds + "≤2·se = Good"; align them with the new accuracy (e.g. thresholds on loss − 1·se) so label and number agree.
- [ ] E9. App: analyse both seats (or the opponent at low priority) so the UI can show accuracy per player.
- [ ] E10. Audit leftovers (iter 2 auditor, no leak found): (a) plan ends silently on the stop action — append "then buy a development card"; cut trailing bank trades not followed by build/buy/play, no plan if only trades (e.g. 9 cards → 3 for nothing); (b) web/index.html:768 game accuracy = plain mean → use stakes-weighted (legacy page, small change OK); Review.tsx `stakes ?? 1` → exclude moments without stakes; (c) stakes ≈ noise (1/32 > MIN_STAKES): use max(0, spread − k·se) or best−median, re-tune on ladder; (d) app saved `plans` have no version → drop/version on load; build.py old-checkpoint plan seed should use args.analysis_seed; review() pickles plan/played_plan Actions that build.py recomputes; (e) plan comes from Python VF on one world, win rate from Rust playouts — parity check or label "bot's plan" when best == played.
- [ ] E6. Re-review the demo games with the new engine into NEW files; make sure the app shows them.

### Goal 2 — UI: rebuild the review desk UI (`app/ui`) from scratch
(Roel: "forget everything so far". Keep the server API (`app/ui/src/api.ts`,
`types.ts`) and features that matter (replay, win-chance line, decisions, suggestion,
settings, import); redesign layout and look completely. Do it on the night branch;
keep `npm run build` + app tests passing. `web/` legacy page: leave alone.)
- [x] U1. Brief (designer): dark neutral #151617/#1c1d1f, 1px rules #2e3034, Barlow + Barlow Semi Condensed (tabular nums, bundled);
  board left with player strips above/below + vertical eval bar; right 420px column: accuracy tiles per seat + rating counts,
  win-chance graph (dots = key moments, scrub), current move (rating, loss, options table with win %, gap, BOT tag), move list
  grouped by turn with rating discs (SVG). Best move = green patch + star on board; played move = patch in rating colour.
  Phone: one column, horizontal eval bar. No outlines/gradients/shadows/rounded cards/emoji; colour only for player/resource/rating.
- [x] U2. New UI built (239268a, 8328246): App.tsx, components/Review.tsx, Mark.tsx, Board.tsx redrawn; old Story/Timeline/StepPanel/Lists/Players/Icons deleted. `#120` in URL opens at action 120. Shots: dark via `--color-scheme=dark` (shot.sh renders light).
- [ ] U3. (todo from designer + lead review) graph too flat/small — give it height; ports look like signposts; other seat's accuracy tile shows "–" (server analyses one seat); no "my decisions only" filter in move list (250+ rows, not virtualised); ?!/?? glyphs too small; light theme half-tuned; swing number vs loss on decision rows confusing (drop swing there); Settings/Library dialogs never screenshotted. Screenshot desktop 1400x900 + phone 390x844, critique against rules, fix. Repeat.
- [ ] U4. (data ready: option `plan` = list of step texts on best option, build.py `bp`) Show plans / "what instead of ending the turn" once E2 data exists.

### Wrap-up (last iteration before 07:30)
- [ ] W1. Morning summary at the top of this file for Roel (Dutch, short): what changed, numbers, what to look at, open questions.

## Running jobs

(none — ladder finished 01:11. Frozen copy ~/ladder_frozen can be deleted.)


## Log (newest last; one line per iteration: time, what was done, commit hash)

- 23:45 — iteration 1 started on STALE code (main not pulled); stopped at 00:10 by the
  lead session. Its E1 work → stash@{0}. Its design decisions above are kept.
- 00:15 — lead: pulled main (12 commits: Rust engine, colonist rules, review desk app),
  rebased night branch, installed Rust, built catan_rs + catan_pl, applied rules patch,
  installed app deps, built UI; all tests pass. Backlog re-targeted (UI → app/ui).
- 00:55–01:40 — iter 2: E1 (edb93bc); designer U1+U2 new UI (239268a, 8328246); engineer E2 plans (ebf0180); E3 ladder 50 games + E4 accuracy (0ab343b); auditor: no leak, fixed plan-after-roll + label/accuracy mismatch (d79d842); rest → E10.
