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

- `test_rust.py::test_playouts_break_ties_like_python` failed once in a full run (04:35) and passed alone and in other runs → flaky (order.py games likely unseeded). Re-run before blaming a change.
- Usage limit: iter 3 was cut off ~00:55 (its NIGHT.md update was left uncommitted); iterations 5–23 (00:55–04:10)
  all died on a 5-hour rate limit. Use fewer/cheaper agents per iteration.

- Rust reviews are FAST: a whole colonist game, 64 worlds × 8 options, all decisions ≈ 10 s (6 workers).
  Big jobs (hundreds of games, 256+ worlds) fit in 25 min now.
- Shared working tree: a background job importing review/*.py breaks when an agent edits those files.
  Run long jobs from a frozen copy (`git archive <hash> review | tar -x -C ~/x` + copy *.so), as run.sh does.
- `night/shot.sh` has NO dark-mode option (earlier note was wrong); it renders light.
- Old accuracy in the new UI: 90.3 in a LOST game with 2 blunders + 5 mistakes (colonist_200). New formula fixes the scale.
- App analysis cache files are versioned (`ENGINE_VERSION` in app/server/analysis.py, now 3): bump it after any change to estimates/bots, else stale analyses are reused.
- Don't `pkill -f`/`pgrep -f` with a pattern that also appears in the same Bash command line: it kills/matches the own shell (exit 144). Kill by PID or use `[d]evtest`-style patterns.
- Python 3.14 here: multiprocessing defaults to forkserver → workers re-import modules; pass settings via env vars, not module globals set in __main__.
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
- [x] E5. Self-audit (iter 3 auditor): no leak; discards/friendly robber/knight-before-roll/YoP/RB pools OK. Issues → E11–E17.
- [x] E7. Held-out ladder `night/ladder2/` (70 games, seeds 911–924, 64 worlds, E2 candidates, ~12 min; 394339c). k=1 s=0.08 w: random 24 / vf50 51 / vf12 64 / vf 71 / ab 67, lost vf/ab 66, ρ .57 (plain mean ρ .47). Ordered except ab < vf (playouts are VF → VF-like play favoured). No re-tune.
- [x] E8. (already done in d79d842) Labels (Good/Inaccuracy/Mistake/Blunder) still use old fixed thresholds + "≤2·se = Good"; align them with the new accuracy (e.g. thresholds on loss − 1·se) so label and number agree.
- [x] E9. (iter 5, b6d2283) After the viewer's analysis the engine queues the other seat (back of queue, only if `has_work`); snapshot `others` = `Analysis.summary` (stakes-weighted, no plans); seat tile shows it ('Not analysed yet' / acc + % done); page re-watches on the other seat's 'finished'. Test app/tests/test_seats.py. App: analyse both seats (or the opponent at low priority) so the UI can show accuracy per player.
- [x] E10. (a,b,d done 365276c; c: stakes variants compared on both ladders (`night/ladder/tune_stakes.py`): spread−k·se and best−median are no better (ρ ≤ spread) → keep spread; e open) Audit leftovers (iter 2 auditor, no leak found): (a) plan ends silently on the stop action — append "then buy a development card"; cut trailing bank trades not followed by build/buy/play, no plan if only trades (e.g. 9 cards → 3 for nothing); (b) web/index.html:768 game accuracy = plain mean → use stakes-weighted (legacy page, small change OK); Review.tsx `stakes ?? 1` → exclude moments without stakes; (c) stakes ≈ noise (1/32 > MIN_STAKES): use max(0, spread − k·se) or best−median, re-tune on ladder; (d) app saved `plans` have no version → drop/version on load; build.py old-checkpoint plan seed should use args.analysis_seed; review() pickles plan/played_plan Actions that build.py recomputes; (e) plan comes from Python VF on one world, win rate from Rust playouts — parity check or label "bot's plan" when best == played.
- [x] E11. (8902cc5) "Best" is mostly noise: 76% of best≠played moments have loss < 2·se, yet a star is shown (vf_902 #16: robber on own 6 'best'; worst at 1024 worlds). Decision: loss ≤ 2·se → moment `clear: false`, no star/plan; adaptive stop must resolve best vs played. (engineer, iter 3)
- [x] E12. (403d1f3) Candidate pool misses the right move (vf_910 #277: Buy dev 0.875 not in pool of 4× '4 Brick for X'; 30/58 dev-buy-best cases missing; settlements 11/69). Decision: always keep END_TURN, BUY_DEV, best per PLAY_* type and per build type; dedupe same end state; ≤1 trade per given resource unless followed by build; BUY_DEV scored over ~4 draws. (engineer, iter 3)
- [x] E13. (14206fe) Plans stop after Monopoly needlessly (result is public) → drop that stop. (engineer)
- [x] E14. (c83689c + format.ts step()) 2:1/3:1 trades say "Bank trade" → "Port trade". (engineer)
- [x] E15. (iter 4) Separate dice/steal xoshiro streams, `decide()` look-ahead on a `fork()` (Random mode; tape unchanged, parity tests pass). `night/pairing.py`: top-2 per-world corr .15–.21 → .31 (52 decisions, 512 worlds); se barely changes. Rest of the gap: balanced dice depend on state, so diverged games roll differently → E20. Rust pairing broken: dice, steals and balanced-dice share one stream and `decide()` look-ahead consumes it → top-2 per-world correlation only .30 (variance −25%). Fix: separate streams (seed^DICE, seed^STEAL), look-ahead on a forked Chance (rust/src/sim.rs:47, value.rs:126, chance.rs). Then rebuild (`rust/build.py`), check parity tests. Big win for se → fewer noisy 'bests'.
- [x] E16. (iter 4: `_own_copy` gives each scored copy its own seeded stream; steals = mean over 4 seeded draws, same draws for all steal candidates, in one-ply and pool scoring) Steal candidates ranked on a shared random stream (Game.copy shares RNG) → each steal steals a different card; reseed per candidate or average 4 seeds (analyze.py ~224).
- [x] E17. (iter 5, c936332 engineer) planner votes over 3 worlds (5 was 2–2.5× slower); rollout bot passes None; `analyze.is_main(played, playable)` shared by review/build/app (main = played in REVIEWED or any build/buy/play possible; trades/END_TURN excluded) → 'main' counts grow; infoset `bought_this_turn` → fresh opponent dev cards not playable. Was: Low: PeterLP123 suggests from ONE sampled world (bots.py:171) → majority over ~5 worlds; rollout bot passes playable_actions[0] as played (bots.py:55) → None; "main" filter tests the PLAYED move's type (match.py:89, analyze.py:413) → test whether any candidate is a main type; infoset.py:108 opponent dev cards bought this turn marked playable.
- [x] E18. (iter 4, `night/e18_setup.py`, 5 s) Real, not noise: #0 64→1024 worlds node 9 .97→.95, played 28 .08→.09. Cause = VF-vs-VF playouts snowball early edges (setup spreads ~.9). Capping stakes weight (min(spread,.1/.2/.3), sqrt) in `tune_stakes.py`: ρ ±.02 only, but lost-game accuracy +6 → keep spread. Open question for Roel: are setup swings this big believable? Suspicious: colonist_200 #0 first setup settlement "Blunder −81" (97% vs 16%, 64 worlds). Check whether setup spreads that big are real (re-run with 512 worlds) or a playout artefact.
- [x] E19. (iter 4) Label 'Inaccuracy' next to 'No clearly better move' (loss in (se+.01, 2se]). Making it 'Good' broke label↔accuracy agreement (= the old Good→0 bug), so the UI says 'Behind the top option, but within the noise' instead.
- [x] E20. (iter 5: tried, reverted) Per-turn dice reseed: corr .333→.311, se no better (51 decisions × 512 worlds, 4 ladder games). Reason: balanced dice draw exactly 2 numbers per roll, so candidates already get identical rolls by roll index; dice state depends only on rolls. Remaining decorrelation = different decisions, inherent. Pairing still weak (corr .31): balanced-dice outcomes depend on game state. Idea: key each roll to (seed, turn number) — e.g. reseed the dice stream per turn from seed^turn — so candidates see the same dice per turn even after diverging. Measure with `night/pairing.py --so-dir` (old .so copy: /tmp/old). Check it doesn't bias balanced-dice behaviour.
- [x] E6. (iter 5) App cache: `ENGINE_VERSION` in app/server/analysis.py, saved analyses now `…-v2.json` → app re-analyses demo games with the new engine on demand; old files untouched. Bump it on every engine change! Re-review the demo games with the new engine into NEW files; make sure the app shows them.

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
- [x] U3. (designer iter 3: 7e2b900, 0398202 — graph 132px + turn axis + ±2se band, flat harbour wedges, other-seat tile 'Analysed one seat at a time', move list tabs All/Mine/Errors, loss only on decisions, 18px glyphs, light theme dice, Settings fixed, 'Ratings on board' works) (todo from designer + lead review) graph too flat/small — give it height; ports look like signposts; other seat's accuracy tile shows "–" (server analyses one seat); no "my decisions only" filter in move list (250+ rows, not virtualised); ?!/?? glyphs too small; light theme half-tuned; swing number vs loss on decision rows confusing (drop swing there); Settings/Library dialogs never screenshotted. Screenshot desktop 1400x900 + phone 390x844, critique against rules, fix. Repeat.
- [x] U4. (7e2b900: plan block 'Instead of ending the turn' / 'Best plan' with numbered steps, hover highlights best) (data ready: option `plan` = list of step texts on best option, build.py `bp`) Show plans / "what instead of ending the turn" once E2 data exists.

- [x] U5. (7d0c311: 'No clearly better move', options top 3 + played with toggle, thin line over band, plan = one 'then' line under best row, Settings 11→7) Designer leftovers: right column crowded at 900px (fold options to top 3 + played); graph in lost games = grey band near 0 → thin line; plan step 1 repeats best row; trade-only plans have no board spot; Settings has 12 options → cut (e.g. 'Playing past a swing'); when E11 lands, show 'no clearly better move' for `clear: false` (no star, no plan).

- [x] U6. (iter 5, 4e86c00 ee36b8d) `planAt` (server match.describe_plan) marks a trade-first plan's first build on board; phone: board → current move → graph; Settings: bot in Analysis, shorter hints. Was: Designer U5 leftovers: plan starting with a trade doesn't show its later settlement on the board; phone: current-move panel is below the graph (past first screen); Settings panel not screenshotted after trimming.

- [x] E21. (iter 6 auditor) No leak (planner worlds = re-samples of a sample_world; bought_this_turn from public action types; other seat uses its own Analysis/infoset). Fixed (1e1bbad): planner votes never differed (0/56, planner reads public state only) → PLANNER_WORLDS 1 (3× cheaper, same output, no ENGINE_VERSION bump); MIN_STAKES epsilon so page = seat tile (2/100 case); summary `analysed` → tile says 'Analysing' correctly; 'finished' toast only for the viewer's seat. Rest → E25.
- [x] E22. (iter 6, lead decision: keep setup rated + fully weighted; `night/ladder/tune_setup.py`) Setup (turn 1) = median 15% of stakes weight, spreads .20–.27 vs .09 mid-game. Excluding setup kills the ladder order (ρ .63→.11 / .57→−.03); capping setup stakes at .10/.20 or ×.25: ρ −.05…−.11 and lost-game acc +2…+5. So setup is where most of the signal is; no change. Was: setup huge swings (colonist_200 #0 'Blunder −78').
- [x] E23. (iter 6, ladder3: 15 games vf50/vf/ab seeds 931–935 at 64 AND 256 worlds, `night/ladder3/compare.py`) Noise is NOT the cause: 256 worlds halves se (.035→.015) but mid-game loss−se stays vf50 .014 / vf .012 / ab .035 (64w: .013/.013/.028); mid-only acc 87/87/71, ρ −.18 (64w −.39). AB (wins .6 vs VF) scores WORST mid-game, vf50 = vf. ⇒ mid-game accuracy measures agreement with greedy-VF playouts (rust/src/value.rs:127 is the only playout policy), not strength. Small sample (5 games/level) but same sign at both world counts.
- [x] E24. (iter 8, negative) Noisy playouts (10b6861, env CATAN_PLAYOUT_EPS/NOISE, default off) re-reviewed the 15 ladder3 games at 64w. Mid-only acc vf50/vf/ab: eps0 89/85/74 · u10 79/87/77 · t25 85/87/74 · t50 84/87/80. AB stays worst mid-game in every variant, and se rises .035→.047–.052. Decision: keep eps 0 (old results). The bias is not the playout noise level; see E26.
- [x] E26. (iter 8, f8026d3, `night/e26/devtest.py`) The most common mid-game correction is "End turn / port trade → Buy a development card" (w256: vf 13×, ab 14×+14×). Head-to-head check: VF that buys a dev card whenever it would end its turn vs plain VF, Colonist rules, seats alternate, 1200 games: **.540 ± .014**. So this advice is real (not a playout artefact), and AB's low mid-game score is partly real too (it skips dev cards). Method = ground truth for one advice class.
- [x] E25. (b495069) `is_main(..., types)` honours the reviewed set, docstring fixed; server publishes `{t: "seat", summary}` after each analysed moment and the page updates the other seat tile live.
- [x] U7. (iter 6 designer: 1e4064f c812a9b 8c4145d) Settings: Machine options behind 'Advanced' (closed); board viewBox cropped to land+ports; graph = thin line over faint ±2se band, 0/50/100 rules, height 76–132px by range; server `describe_plan` returns all build targets → `planMore`, later builds marked fainter (PLAN_VERSION 7).
- [x] U8. (designer 27268f7 079df35 c8e2e94) View settings 7→5 rows (animation + walk/jump removed; reduced-motion still honoured); graph cursor = 1px hairline + 7px dot; later plan builds numbered 2, 3… (first keeps the star). Phone: current-move panel already in first screen.
- [x] U9. (designer c635f6e b1e376f; U10 lead 5424752: header no longer 'Blue · Blue ended the turn') U8 leftovers: plan step numbers ~3–4 px on phone (unreadable; scale up or hide there); a later step on the played spot is hidden under the played mark; dark-mode cursor hairline ≈ grid lines.

- [~] E27. (a done iter 8: VF that buys a dev card instead of a bank/port trade vs VF: **.628 ± .014**, 1200 games, `DEVTEST_MODE=trade` → 'Port trade → Buy dev' advice is real; explains part of AB's low mid-game score) Extend the E26 head-to-head to the next advice classes: (a) "Port/bank trade → Buy dev" (VF that buys dev before trading), (b) robber placement (VF vs VF-with-review-robber is too slow; instead: VF that always robs the leader's best hex), (c) 'Bank trade then build' plans (VF + 1-step trade look-ahead). ~1.2 s/game single core, 1200 games on 6 workers ≈ 4 min each. Record score ± se; a class whose bot loses = suspicious advice → investigate.
- [~] E28. (iter 9, `night/e28/abtest.py`, AB_MODE=setup|mid|full vs VF) setup-only AB: **.503 ± .014** (1200 games) → AB's setup gives NO edge; mid-only AB **.483 ± .024** (420) → no mid-game edge either. full (300) running: if full ≈ .5 too, the ladder's 'AB wins .6' (10 games) was noise and AB rating worst mid-game is NOT a paradox (no evidence AB is stronger) → close E23/E24 worry. If full > .5 while both halves ≈ .5: interaction (consistent plan) — note it. AB mid-game paradox: AB wins .6 vs VF yet rates worst mid-game. Split AB's win edge: play AB in setup only (VF afterwards) and VF in setup + AB afterwards, 600 games each (AB is slow: time 2 games first, shrink to fit 25 min). If AB's edge is all setup, the mid-game ratings are consistent.
- [x] U11. (designer 2997a6e + lead 3cfc6df) Non-decision moves = one compact line on phone; desktop keeps 150px min-height (compact there made the move list jump ~110px on every step). Phone: on an opponent's move the current-move panel is a large empty block (title only) that pushes the accuracy tiles down; make it compact there.

- [~] E29. (script b4d86cd `night/e29/reviewbot.py`, env RB_WORLDS/RB_OPTIONS/RB_MINTURN/RB_ADVICE; ~29 s/game/core, ~34 main decisions/game; leak-free via pick_candidates+estimate on sample_world, played=None. 150 games queued, see Running jobs) Ground truth for the whole review: 'ReviewBot' = plays the review's best option (Rust, 64 worlds × 8 options, plans off) at main decisions, VF otherwise, vs VF, seats alternate. A whole-game review ≈ 10 s on 6 workers ⇒ ~60 core-s/game ⇒ ~100 games in ~17 min (time 2 games first). Score > .5 = advice helps on average; also log per-advice-class (dev buy, robber, build, trade) how often it differs from VF. Strongest possible check of goal 1.
- [ ] E27b/c still open (robber advice; trade-then-build plans).

### Wrap-up (last iteration before 07:30)
- [ ] W1. Morning summary at the top of this file for Roel (Dutch, short): what changed, numbers, what to look at, open questions.

## Running jobs

- E28 `night/e28/run.sh` (PID 3959247), log `night/e28/log.txt`; setup+mid done, full 300 expected ~05:58, then 'DONE'. Record full score under E28.
- E29 `night/e29/run.sh` (PID 3965504) waits for E28 'DONE', then ReviewBot vs VF 150 games, 6 workers, from frozen copy `~/e29run` (commit b4d86cd); log `night/e29/log.txt`, expected done ~06:15. Record score ± se + advice-class table under E29.
- (E24 ladder results under night/ladder3/e24_*, untracked like w64/w256.)

(E15 catan_rs.so copy at /tmp/e15. Old pre-E15 catan_rs.so kept at /tmp/old/catan_rs.so for `night/pairing.py --so-dir`.)


## Log (newest last; one line per iteration: time, what was done, commit hash)

- 23:45 — iteration 1 started on STALE code (main not pulled); stopped at 00:10 by the
  lead session. Its E1 work → stash@{0}. Its design decisions above are kept.
- 00:15 — lead: pulled main (12 commits: Rust engine, colonist rules, review desk app),
  rebased night branch, installed Rust, built catan_rs + catan_pl, applied rules patch,
  installed app deps, built UI; all tests pass. Backlog re-targeted (UI → app/ui).
- 00:55–01:40 — iter 2: E1 (edb93bc); designer U1+U2 new UI (239268a, 8328246); engineer E2 plans (ebf0180); E3 ladder 50 games + E4 accuracy (0ab343b); auditor: no leak, fixed plan-after-roll + label/accuracy mismatch (d79d842); rest → E10.
- 04:19–04:55 — iter 4: committed iter-3 leftovers; U5 designer (7d0c311); E15 Rust streams (486f04a, corr .15–.21→.31); E16 steal draws + E19 noise wording (c5b7531); E18 checked (real spread, keep stakes=spread). Tests 47/15 pass (1 flaky). — 85b8776
- 04:39–05:00 — iter 5: E20 tried+reverted (no pairing gain); designer U6 (4e86c00, ee36b8d); engineer E17 (c936332); E6 via ENGINE_VERSION cache; E9 other seat accuracy (b6d2283). Tests 51/16 pass. Auditor skipped (rate limits) → E21.
- 04:53–05:10 — iter 6: E22 decided (keep setup weighted, cfdb56d); designer U7 (1e4064f c812a9b 8c4145d); auditor E21 no leak + fixes (1e1bbad); E23 ladder3 64 vs 256 worlds → mid-game accuracy = agreement with VF playouts, AB scores worst → E24 playout policy. Tests 51/16 pass.

- 05:07–05:30 — iter 7: E25 done (b495069); designer U8 (27268f7 079df35 c8e2e94); engineer E24 part 1 noisy playouts (10b6861); E24 ladder run started (results next iteration). Tests 52/16 pass.
- 05:16–05:35 — iter 8: E24 negative (keep eps 0); E26 dev-card advice validated head-to-head .540±.014 (f8026d3); designer U9 (c635f6e b1e376f); U10 header dedupe (5424752); tune_setup importable (d69ca73). E27a trade→dev .628±.014. App tests 16 pass (no engine change → review tests not re-run).
- 05:34–05:45 — iter 9: U11 compact non-decision panel (2997a6e, phone-only 3cfc6df); E28 started: AB setup-only vs VF .503±.014 (no setup edge); mid-only AB .483±.024 (no edge either); full running. E29 ReviewBot script (b4d86cd, engineer), 150-game run queued after E28.
