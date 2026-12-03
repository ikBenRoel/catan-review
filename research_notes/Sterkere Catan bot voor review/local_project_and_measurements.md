# Local project analysis and own measurements: stronger bot for the 1v1-to-15 Catan review (2026-12-03)

Tags used in the findings: **[MEASURED]** = measured in this research on this PC; **[FILE]** = read from existing project files (code, docs, logs, JSON), not re-measured; **[DERIVED]** = arithmetic on the former two. Estimates are under "Inferences". Paths are local. All new scripts and outputs are in [experiments/bot-onderzoek](C:/Users/roelb/catan-review/experiments/bot-onderzoek). Nothing existing was modified; the Rust extension was not rebuilt. Another session was active in the folder (a new `app/` directory appeared around 23:01-23:04 and `review/__pycache__/build.cpython-314.pyc` was rewritten at 23:03), so timings taken after about 23:00 (rollout128 and rollout8 duels, `rollout_time.py`, `review_split.py`) may carry some competing load; win rates are not affected in a meaningful way.

## 1. How the review uses the bot, and how long a review takes

### Takeaway
The value-function bot plays every seat in every simulated game (decisions x worlds x candidates, typically about 0.5 million playouts at 1024 worlds), and a Rust review now takes 32-163 s (mean 69 s). Roughly half of that is single-threaded Python world preparation, so a bot N times slower per move costs about `prep + N x playout time`, roughly 35 + 35·N seconds for an average 1024-world review.

### Cited Findings
- [FILE] Every seat in simulations follows `ValueFunctionPlayer` via `_policy` / `_policy_decide`; `playout()` runs until a winner or 250 extra turns (`PLAYOUT_TURN_CAP`). — [review/analyze.py](C:/Users/roelb/catan-review/review/analyze.py)
- [FILE] Candidates: at most 5 (`MAX_CANDIDATES`) ranked by the value function on one sampled world, plus the played move. Each world and its seed are shared by all candidates (paired comparison). "fixed" method = N worlds per decision; "adaptive" = start 32, step 32, cap 256, z=2. Every decision with more than one option is reviewed. — [review/analyze.py](C:/Users/roelb/catan-review/review/analyze.py)
- [FILE] Server defaults: method adaptive, 64 worlds, cap 256, 5 candidates, workers = all cores, engine = Rust when built. The recent saved reviews used fixed 1024 worlds. — [review/server.py](C:/Users/roelb/catan-review/review/server.py), [web/games](C:/Users/roelb/catan-review/web/games)
- [FILE] Where a bot plugs in: Python engine = `analyze._policy_decide` (playouts) and `analyze._value_fn` (candidate ranking). Rust engine = `playout()` in `rust/src/sim.rs` calls `state.decide()` from `rust/src/value.rs` (only `base_fn` is ported). Worlds are sampled in Python and handed to Rust as snapshots (`catan_rs.playouts(jobs, turn_cap, threads)`), which returns only (winner, number of moves) per world and candidate. — [rust/src/sim.rs](C:/Users/roelb/catan-review/rust/src/sim.rs), [rust/src/lib.rs](C:/Users/roelb/catan-review/rust/src/lib.rs), [review/rust_bridge.py](C:/Users/roelb/catan-review/review/rust_bridge.py)
- [FILE] Playouts imitate Python's move order for tie-breaking (`pyorder.rs`); which of two equally scored moves the bot takes changes win chances a lot (example 15% vs 28%). — [PLAN.md](C:/Users/roelb/catan-review/PLAN.md)
- [FILE] 12 saved Rust reviews (fixed 1024 worlds, 16 threads): durations 32-163 s, mean 69 s; mean 114 reviewed decisions; mean 476,000 simulations; 5,713,920 simulations in 829 s = about 6,900 sims/s overall (computed from `meta.seconds`, `moments[].w` and number of `alts`). — [web/games/import-20261203-*.json](C:/Users/roelb/catan-review/web/games)
- [FILE] Older Python-engine reviews: game 101 (adaptive, 16 workers, 110 decisions, about 80,000 sims) 4,743 s (about 17 sims/s); game 103 (fixed 64) 1,955 s; 4-player demo (fixed 64) 1,064 s. — [web/games](C:/Users/roelb/catan-review/web/games), [web/review.json](C:/Users/roelb/catan-review/web/review.json)
- [FILE] PLAN.md: same game 101 review: Python 79 min on 16 workers, Rust on average 52 s on 16 threads (adaptive); Rust about 700x faster per core. Reference runs 46.9 / 79.7 / 30.7 s. — [PLAN.md](C:/Users/roelb/catan-review/PLAN.md), [review/reference/review_compare.json](C:/Users/roelb/catan-review/review/reference/review_compare.json)
- [MEASURED] Re-run in memory of saved game 113 (98 decisions, fixed 1024 worlds, 16 threads): total 41.8 s (saved run: 44 s); Python world preparation (`sample_world` + snapshot, single thread) 20.6 s = 0.21 ms per world for 100,352 worlds; Rust playouts 20.4 s for 415,744 sims = 20,400 sims/s; 129 moves per simulation. Command: `.venv/Scripts/python.exe -B review_split.py`. — [review_split.py](C:/Users/roelb/catan-review/experiments/bot-onderzoek/review_split.py), [review_split.json](C:/Users/roelb/catan-review/experiments/bot-onderzoek/review_split.json)

### Inferences
- Formula (estimate), N = cost per move of the new bot relative to the Rust value bot, both seats using it: `T(N) ≈ T_prep + N × T_play`, with `T_prep ≈ worlds × 0.21-0.33 ms` and `T_play ≈ total_moves / ~2.5 million moves/s` (16 threads). Total simulations = decisions × worlds × candidates (about 114 × W × 4.1).
- Game 113 at 1024 worlds (T ≈ 21 + 20·N s): N=1: 41 s; N=3: 81 s; N=10: 3.7 min; N=30: 10 min; N=100: 34 min; N=1000: 5.6 h.
- Average saved review (T ≈ 35 + 35·N s at 1024 worlds; split extrapolated from game 113): N=10: about 6 min; N=30: about 18 min; N=100: about 1 h. At 256 worlds divide by 4; at 64 worlds divide by 16 (N=100 at 64 worlds: about 4 min).
- If preparation were moved to Rust or parallelised, the fixed part would shrink and T would be close to `N × T_play`.
- A bot that only exists in Python (or as an external process) can only use the Python engine. At about 17 sims/s for the Python value bot, an average 1024-world review would already take about 7-8 h with the value bot itself; a Python bot M times slower than the Python value bot multiplies that. In practice a replacement policy has to live in Rust.
- N has to be measured as cost per move inside Rust; ratios measured in Python (e.g. AlphaBeta) only indicate the order of magnitude.

### Gaps
- No timing was found or measured for the current default (adaptive, cap 256) Rust review on many games; only PLAN.md's game 101 figures. Adaptive mode has many small batches, so its sims/s is likely lower than fixed 1024 (not measured).

## 2. Interface an external bot needs; hidden information; which bots peek

### Takeaway
A bot is a `Player.decide(game, playable_actions)` object (or a stdio JSON process) that returns one of the legal `Action`s, including trade answers. In 1v1 with a visible bank the only hidden items are the opponent's development card identities, deck order and future randomness; wrapping any bot in `sample_world` makes it legal, and for AlphaBeta this made no measurable difference.

### Cited Findings
- [FILE] Python interface: subclass `Player`, implement `decide(game, playable_actions)`; the action is `Action(color, action_type, value)`. State = Catanatron `Game`/`State` (flat `player_state` dict, board, `resource_freqdeck`, `development_listdeck`, `buildings_by_color`, prompt flags, action records). `botmatch.py` only needs an entry in its `BOTS` dict. — [catanatron players](C:/Users/roelb/catan-review/catanatron/catanatron/catanatron/players), [review/botmatch.py](C:/Users/roelb/catan-review/review/botmatch.py)
- [FILE] External-process interface exists: `StdioPlayer` / `exec:` specs, JSON lines (protocol version 1: hello, before, decide, step, after); `decide` sends a redacted state (`client_view`: no seed, no deck order, no opponent hand identities) plus `playable_actions`; default timeout 1000 ms; a bad reply or timeout makes Catanatron play a random legal action. — [protocol.py](C:/Users/roelb/catan-review/catanatron/catanatron/catanatron/protocol.py), [players/stdio.py](C:/Users/roelb/catan-review/catanatron/catanatron/catanatron/players/stdio.py), [serialization.py](C:/Users/roelb/catan-review/catanatron/catanatron/catanatron/serialization.py)
- [FILE] Rust side: `State` is a compact fixed-size struct (bit masks, small arrays); 17 action kinds (0-16, including offer/accept/reject/confirm/cancel trade). — [rust/src/state.rs](C:/Users/roelb/catan-review/rust/src/state.rs), [rust/src/actions.rs](C:/Users/roelb/catan-review/rust/src/actions.rs)
- [MEASURED] Gym action space for 2 players, BASE map: 332 actions. Feature vector (`get_feature_ordering(2,"BASE")`): 614 features (360 node/edge, 152 tile, 54 port, 48 other). `create_sample_vector` costs 0.21 ms per position in Python. — [action_space.py](C:/Users/roelb/catan-review/catanatron/catanatron/catanatron/gym/envs/action_space.py), [features.py](C:/Users/roelb/catan-review/catanatron/catanatron/catanatron/features.py), [speed_measure.json](C:/Users/roelb/catan-review/experiments/bot-onderzoek/speed_measure.json)
- [FILE] `create_sample` gives own resources and dev cards only for P0; for opponents only public counts, played cards, VPs; plus bank counts and dev deck size. — [features.py](C:/Users/roelb/catan-review/catanatron/catanatron/catanatron/features.py)
- [FILE] `sample_world` pools deck + opponents' unplayed dev cards and redeals (the uncommitted change also re-deals until no opponent would already have won), pools opponents' resources and redistributes with the same counts (respecting open trades), replaces the game's RNG, and strips hidden results from the action log. It does no card tracking. — [review/infoset.py](C:/Users/roelb/catan-review/review/infoset.py)
- [DERIVED from code] With one opponent, the pooled resources are exactly that opponent's hand, so in 1v1 (bank visible) the resource hand is not hidden at all; only dev card identities, deck order and future dice/steals are. — [review/infoset.py](C:/Users/roelb/catan-review/review/infoset.py)
- [FILE] `Game.copy()` / `State.copy()` share the RNG and keep the real deck order and opponent hands. — [game.py](C:/Users/roelb/catan-review/catanatron/catanatron/catanatron/game.py), [state.py](C:/Users/roelb/catan-review/catanatron/catanatron/catanatron/state.py)
- [FILE] Value bot in a real game: executes each action on a copy. A looked-ahead ROLL or steal consumes the shared RNG (so it sees a sample, not the outcome the real move will get); a steal is sampled from the opponent's true hand; `base_fn` uses public VPs and dev card count, so the identity of a looked-ahead dev draw does not enter the score. — [players/value.py](C:/Users/roelb/catan-review/catanatron/catanatron/catanatron/players/value.py)
- [FILE] AlphaBeta: dev purchases are averaged over deck + enemy cards (a legal view), but at opponent nodes it enumerates the opponent's legal actions from the real hand (includes real dev cards), and robber spectra use the real hand size. — [players/minimax.py](C:/Users/roelb/catan-review/catanatron/catanatron/catanatron/players/minimax.py), [tree_search_utils.py](C:/Users/roelb/catan-review/catanatron/catanatron/catanatron/players/tree_search_utils.py)
- [FILE] `GreedyPlayoutsPlayer` and `MCTSPlayer` play random playouts from `game.copy()`, i.e. with the true dev deck order and opponent dev cards: they peek unless wrapped. — [players/playouts.py](C:/Users/roelb/catan-review/catanatron/catanatron/catanatron/players/playouts.py), [players/mcts.py](C:/Users/roelb/catan-review/catanatron/catanatron/catanatron/players/mcts.py)
- [MEASURED] AlphaBeta depth 2 against value bot: unwrapped 55.8% ±4.9; wrapped to decide on a `sample_world` copy 57.5% ±4.8 (400 games each). — [duel_ab2_vs_waardebot.json](C:/Users/roelb/catan-review/experiments/bot-onderzoek/duel_ab2_vs_waardebot.json), [duel_ab2_legal_vs_waardebot.json](C:/Users/roelb/catan-review/experiments/bot-onderzoek/duel_ab2_legal_vs_waardebot.json)
- [FILE] Catanatron's AlphaBeta search cannot expand trade answers (`execute_spectrum` raises on unknown action types); the demo generator routes trade prompts to the value bot. Saved reviewed games contain player trades (e.g. 26 offers in game 121). — [review/generate.py](C:/Users/roelb/catan-review/review/generate.py), [tree_search_utils.py](C:/Users/roelb/catan-review/catanatron/catanatron/catanatron/players/tree_search_utils.py)

### Inferences
- A candidate bot must handle trade prompts (or delegate them to the value bot), or it will fail inside review playouts that start mid-trade.
- A bot used inside a sampled world sees that world's opponent dev cards and deck order if it reads them. This leaks nothing real, but both seats then play each world with perfect information (determinization bias). A network trained on `create_sample`-style public features avoids it.
- External candidates built on another engine need a state/action converter plus either the stdio protocol (botmatch only) or a Rust port (reviews). Rules must match: 15 VP, 2 players, discard limit and robber settings of this engine.

### Gaps
- Value of card tracking or a smarter dev-card belief (instead of uniform redeal) was not measured.

## 3. Which bots exist in the vendored Catanatron, and which are unmeasured

### Takeaway
The vendored Catanatron (3.3.0, commit ecf9311) ships only heuristic and search bots with working code; its TensorFlow ML players have no weights in the repo. Apart from the value bot, contender and AlphaBeta nothing had been measured in this project before today.

### Cited Findings
- [FILE] Submodule commit `ecf931181b9a65bb4116a2153fb78c16f1438e00` (2026-09-08, "Rework custom bots: shared registry, one lifecycle, bots in any language (#386)"), package version 3.3.0, GPL-3.0-or-later. — [catanatron/pyproject.toml](C:/Users/roelb/catan-review/catanatron/catanatron/pyproject.toml)
- [FILE] Registered builtins: H (human), R random, W weighted random, VP victory point, F value function (base/contender), G greedy playouts (25 per action), M MCTS (10 simulations), AB AlphaBeta (depth 2, `prunning`, value_fn), SAB same-turn AlphaBeta. The web "CATANATRON" bot is AlphaBeta with pruning. — [players/__init__.py](C:/Users/roelb/catan-review/catanatron/catanatron/catanatron/players/__init__.py), [web/players.py](C:/Users/roelb/catan-review/catanatron/catanatron/catanatron/web/players.py)
- [FILE] Experimental: `OnlineMCTSDQNPlayer`, `PRLPlayer`, `QRLPlayer`, `VRLPlayer`, `TensorRLPlayer` (need TensorFlow and a model path), `MCTSScoreCollector`, `MCTSPredictor`. A file search for model files (*.pt, *.pth, *.h5, *.keras, *.onnx, *.zip, saved_model.pb) in the submodule returned nothing. — [machine_learning/players](C:/Users/roelb/catan-review/catanatron/catanatron_experimental/catanatron_experimental/machine_learning/players)
- [FILE] Existing botmatch (400 games per duel): contender vs value 47.75% ±4.9; AlphaBeta vs value 53.75% ±4.9 (93.7 vs 5.1 ms/decision); AlphaBeta vs contender 58.0% ±4.8 (90 vs 5 ms). — [review/botmatch.json](C:/Users/roelb/catan-review/review/botmatch.json)
- [FILE] Catanatron author's own claims (older versions, game settings not verified): AlphaBeta depth 2 beat the value bot 53 to 47; depth 3 played worse than depth 2; value function beat Greedy(25) and MCTS(100); an NN with layers 32 and 8 trained on 7 million samples still did not beat the hand-written value function. — [docs/BLOG_POST.md](C:/Users/roelb/catan-review/catanatron/docs/BLOG_POST.md), [docs/RESULTS_LOG.md](C:/Users/roelb/catan-review/catanatron/docs/RESULTS_LOG.md)
- Unmeasured after this research: AlphaBeta depth 3 (pruned or not), same-turn AlphaBeta, GreedyPlayouts, MCTS, VictoryPoint, Random, WeightedRandom, and all ML players. Newly measured: AlphaBeta depth 1, depth 2 pruned, depth 2 legal-wrapped, and a new rollout player (section 5). — [duel.py](C:/Users/roelb/catan-review/experiments/bot-onderzoek/duel.py)

### Inferences
- GreedyPlayouts and MCTS in pure Python with uniformly random playouts are very unlikely to be both strong and fast enough (GreedyPlayouts also opens a multiprocessing pool per action). The Rust value-bot rollout player in section 5 is a much better version of the same idea.

### Gaps
- Depth 3 and same-turn variants were not run (measurement budget). VictoryPoint/Random were skipped as clearly weak by design.

## 4. Speed on this PC and installed software (self-play data generation)

### Takeaway
The Rust value bot plays about 7,100 full 1v1-to-15 games per second on 16 threads (about 940 on one), roughly 25 million games per hour, versus about 1.5 games per second per Python process; generating self-play data is not the bottleneck. No torch is installed, but Rust/cargo and an RTX 3060 Ti with a recent driver are present.

### Cited Findings
- [MEASURED] Rust value bot, full games from the opening position (candidate = one first move, cap 1000 turns, median of 3 repetitions): 1 thread 940 games/s, 327,000 moves/s (1,000 games); 8 threads 4,900 games/s, 1.70 M moves/s (4,000 games); 16 threads 7,120 games/s (range 6,600-7,600), 2.48 M moves/s; 348 moves per game; 0 unfinished. Command: `PYTHONHASHSEED=0 ../../.venv/Scripts/python.exe speed_measure.py`. — [speed_measure.py](C:/Users/roelb/catan-review/experiments/bot-onderzoek/speed_measure.py), [speed_measure.json](C:/Users/roelb/catan-review/experiments/bot-onderzoek/speed_measure.json)
- [MEASURED] Python value bot, single process: 0.69 s per full game (12 games), 352 ticks and 211 decisions with more than one option per game, 3.16 ms per such decision. — [speed_measure.json](C:/Users/roelb/catan-review/experiments/bot-onderzoek/speed_measure.json)
- [MEASURED] Single-process Python decision time on the same 56 mid-game positions: value bot mean 3.8 ms (median 1.9); AlphaBeta depth 2 mean 48.5 ms (median 9.9); AlphaBeta depth 2 pruned mean 18.9 ms (median 7.8). — [speed_measure.json](C:/Users/roelb/catan-review/experiments/bot-onderzoek/speed_measure.json)
- [MEASURED] A value-bot game averages 213 real decisions and 1,984 candidate evaluations (9.3 candidates per real decision; 359 ticks; 6 Python games, inline command). A Rust `value()` call from Python costs about 0.19 µs including call overhead; preparing one world in Python about 0.25 ms on mid-game positions. — [speed_measure.json](C:/Users/roelb/catan-review/experiments/bot-onderzoek/speed_measure.json)
- [DERIVED] Rust: 1.06 ms per game on one thread / 1,984 candidate evaluations = at most about 0.5 µs per candidate (clone + apply + evaluate, including all other work); about 5 µs per real decision.
- [FILE] Earlier reference (machine at 100% load): mid-game positions Rust 16 threads 7,800 games/s; speed-up 706x per core; 0.33 ms to prepare a world. — [review/reference/speed.json](C:/Users/roelb/catan-review/review/reference/speed.json)
- [MEASURED] Environment: Ryzen 7 3700X 8c/16t; 15.9 GB RAM (about 4.3 GB free when checked); RTX 3060 Ti 8 GB, driver 591.86, `nvidia-smi` reports CUDA 13.1 capability, about 1.5 GB in use by the desktop; project venv Python 3.14.10 with catanatron 3.3.0, networkx 3.7, pytest (no numpy, torch, gymnasium); system Python 3.10.5 with numpy 1.22.4 and no torch/tensorflow/onnx/jax found in `pip list`; cargo 1.100.1 and rustc present. `review/catan_rs.pyd` already built (21:59, 534 KB).
- [FILE] `catan_rs` exposes no data export: `playouts` returns only winner and move count; `Game` offers snapshot, actions, execute, value, decide. — [rust/src/lib.rs](C:/Users/roelb/catan-review/rust/src/lib.rs)

### Inferences
- Theoretical value-bot self-play: 7,120 × 3,600 ≈ 25 million games ≈ 8.9 billion moves per hour (estimate from measured rate; excludes recording, exploration noise and disk writes). With a Rust recorder, 1-5 million games (10-50 million sampled positions) is a matter of minutes.
- Python-only self-play: about 1.45 games/s per process; with 16 processes perhaps 8-10x, about 40,000-50,000 games per hour (estimate; parallel scaling not measured for this case).
- Python 3.14 venv: whether the desired torch/CUDA wheels support it was not checked; a separate training venv may be needed.

### Gaps
- Free disk space and thermal behaviour over multi-hour runs were not checked.

## 5. Extra duels: cheap strength options without training

### Takeaway
A legal "rollout player" (top-5 moves by value function, each played out in N sampled worlds by the Rust value bot) wins 72.5% ±4.4 against the value bot over 400 games at N=32, meeting the 65% requirement, and 82% ±7.5 at N=128 (100 games). It is far too slow to be the playout policy itself; the AlphaBeta variants all stay below 60%.

### Cited Findings
Setup: [MEASURED] 1v1 to 15, no player trades, maps 20000+m, each map twice with colors swapped (same logic as botmatch.py, importing its `timed`), 16 processes, Rust playouts 1 thread per process, `PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1`; command `../../.venv/Scripts/python.exe duel.py <bot> [--opponent X] --maps M`. Margins are 95% normal intervals; the per-map paired margin is in brackets. 0 unfinished games in all duels. ms = mean per decision with more than one option **under 16-process load**. — [duel.py](C:/Users/roelb/catan-review/experiments/bot-onderzoek/duel.py)

| First bot | Opponent | Games | Win rate first bot | ms/decision first / opponent | File |
|---|---|---|---|---|---|
| AlphaBeta depth 1 | value | 400 | 42.2% ±4.8 (±4.3) | 8.3 / 5.4 | duel_ab1_vs_waardebot.json |
| AlphaBeta depth 2, pruned | value | 400 | 44.2% ±4.9 (±4.7) | 40 / 5.2 | duel_ab2_prune_vs_waardebot.json |
| AlphaBeta depth 2 (replication) | value | 400 | 55.8% ±4.9 (±4.8) | 96 / 5.1 | duel_ab2_vs_waardebot.json |
| AlphaBeta depth 2, legal wrapper | value | 400 | 57.5% ±4.8 (±4.7) | 89 / 4.8 | duel_ab2_legal_vs_waardebot.json |
| Rollout N=8 | value | 200 | 58.0% ±6.8 (±6.8) | 40 / 4.3 | duel_rollout8_vs_waardebot.json |
| **Rollout N=32** | value | **400** | **72.5% ±4.4 (±4.5)** | 133 / 3.9 | duel_rollout32_vs_waardebot.json |
| Rollout N=128 | value | 100 | 82.0% ±7.5 (±7.8) | 507 / 4.1 | duel_rollout128_vs_waardebot.json |
| Rollout N=32 | AlphaBeta depth 2 | 200 | 67.5% ±6.5 (±6.6) | 141 / 82 | duel_rollout32_vs_ab2.json |

(All files in [experiments/bot-onderzoek](C:/Users/roelb/catan-review/experiments/bot-onderzoek).)

- [MEASURED] Rollout player N=32, single process, 1 Rust thread, 30 mid-game positions: mean 97 ms, median 81 ms per decision (Python preparation included; some competing load possible). — [rollout_time.json](C:/Users/roelb/catan-review/experiments/bot-onderzoek/rollout_time.json)
- [FILE] Rollout player definition: candidates ranked by `base_fn` on one sampled world; each of N jobs uses a fresh `sample_world` and seed, shared across candidates; picks most wins, ties to higher value rank; playout cap 250 turns. It uses only `sample_world` copies for lookahead, so no hidden information. — [duel.py](C:/Users/roelb/catan-review/experiments/bot-onderzoek/duel.py)

### Inferences
- Against the requirement (>=65% over >=400 games): only rollout N=32 is demonstrated (lower bound about 68%). N=128 looks stronger but has only 100 games. No other tested option comes close.
- The rollout player's opponent model against the value bot is exact, which flatters it; the 67.5% against AlphaBeta (which itself is about 56% against the value bot) suggests the strength is largely real, not only exploitation.
- As a review playout policy it is infeasible: about 100 ms vs about 5 µs per decision in Rust is N ≈ 20,000 (estimate; a native Rust version would save the Python overhead but not the playouts). Game 113 would take days at 1024 worlds and hours even at 64.
- Useful roles instead: (a) benchmark/teacher showing at least about +20-30 percentage points of headroom above the value bot with legal information; (b) a "stronger suggested move" at selected decisions; (c) a source of training targets for a network, which could then be iterated.
- Rollout teacher data rate (estimate): the 400-game duel against the value bot took 294 s on 16 processes (about 4,900 games/h); with both seats using N=32, about 2,500 games/h; N=128 about a quarter of that. A full Rust implementation would remove Python overhead.
- The web bot's pruned AlphaBeta is weaker here (44% vs 56% unpruned; both 400 games), so `prunning=True` should not be assumed to be a free speed-up in 1v1 to 15.
- AlphaBeta depth 2 would be about N≈13-19 if a Rust port kept the Python cost ratio (13x single-process mean, 19x in botmatch under load): about 8-12 min per average 1024-world review, for only about 56% strength.

### Gaps
- Not run: AlphaBeta depth 3, same-turn AlphaBeta, rollout with a significance threshold (`rollout32_z1`, `rollout128_z1` are defined in duel.py but unrun), other candidate counts k, N=64, rollout N=128 over 400 games.
- No duels with player trading; no games against humans.
- Whether win-chance estimates or move labels would differ materially with a stronger playout policy was not tested.

## 6. Estimate: training our own neural value function

### Takeaway
Data generation and a feature definition (614 features) are largely available, and a small network can run inside the Rust playouts without GPU, probably costing about 5-10x the value bot per move (roughly 4-6 minutes per average 1024-world review). Whether it reaches 65% is unproven; Catanatron's own earlier small NN did not beat the hand-written value function.

### Cited Findings
- [MEASURED] 614-feature vector for 2 players; 0.21 ms per vector in Python; Rust value-bot self-play 7,120 games/s on 16 threads; 348 moves, about 213 real decisions and 1,984 candidate evaluations per game. — [speed_measure.json](C:/Users/roelb/catan-review/experiments/bot-onderzoek/speed_measure.json)
- [FILE] Gym environment (vector or "mixed" board tensor observation) and board tensor code exist (width 21, height 11); needs gymnasium and numpy, not installed in the venv. — [gym](C:/Users/roelb/catan-review/catanatron/catanatron/catanatron/gym)
- [FILE] The Rust port has no feature extraction and no data export; only `base_fn`. — [rust/src](C:/Users/roelb/catan-review/rust/src)
- [FILE] Catanatron author: 2-layer (32, 8) network on 7,000,000 samples with discounted-return labels did not beat the value function; random forest and scikit regression attempts also failed. — [docs/RESULTS_LOG.md](C:/Users/roelb/catan-review/catanatron/docs/RESULTS_LOG.md)
- [FILE] PLAN.md lists a neural network/GPU as "only if Rust is not enough". PROMPT-betere-bot.md requires permission before large installs or long trainings. — [PLAN.md](C:/Users/roelb/catan-review/PLAN.md), [PROMPT-betere-bot.md](C:/Users/roelb/catan-review/PROMPT-betere-bot.md)

### Inferences
(All estimates; nothing here was trained or benchmarked.)
- Data volume: value-bot self-play with some randomness, 10 positions per game: 7,120 games/s would give about 250 million positions/h in theory. At one byte per feature, 614 B per position: 100 million positions ≈ 61 GB; on a 16 GB machine this needs streaming or compact state records with features computed on the fly. Practical first set: 2-5 million games, 20-50 million positions, well under an hour of generation including recording overhead.
- Labels: game outcome per position (win probability); optionally rollout-player win rates as lower-noise targets (much slower, see section 5, about 2,500 games/h).
- Iteration cost: self-play with an NN bot at N=7 would be about 3.7 million games/h; at N=30 about 850,000 games/h. Several generations fit in days, not weeks.
- Running in Rust: MLP 614-64-32-1 has about 41,500 weights. Hand-written forward pass in Rust (f32 arrays loaded from a plain weights file, no new heavy dependency), compiled for AVX2; the input is sparse and changes little between candidate moves, so incremental first-layer updates (NNUE style) help. Rough per-candidate cost 1-4 µs versus at most about 0.5 µs now, giving N≈5-10 for a 1-ply greedy NN bot including feature updates; a 256-wide net perhaps N≈20-50. With T ≈ 35 + 35·N s: about 3.5-6.5 min (N=5-10) or 12-30 min (N=20-50) per average 1024-world review.
- GPU is not suited to the current one-evaluation-at-a-time playout design (transfer latency dominates); it would require batching thousands of concurrent games. Use the GPU (or even CPU for a very small net) only for training. Training an MLP of this size on tens of millions of samples on a 3060 Ti would likely take under a few hours; data loading is the likely limit. Requires installing PyTorch (several GB; needs user permission) and probably numpy.
- Engineering effort: Rust feature extractor (with a test against `create_sample`), data recorder, training script, weight export, Rust inference, `engine`/policy option in the review, botmatch against the Rust bot. Roughly several days to a couple of weeks of work.
- Success chance: the rollout results show that a one-step improvement over the value bot's own playout estimates is worth about 72-82% wins, so a network that approximates those win probabilities well has real headroom. A network trained only on value-bot outcomes and used greedily may still fall short, because outcome labels are noisy and move-to-move differences are small. I would rate reaching >=65% as plausible but not likely on the first iteration; this is judgement, not data.
- Cheap alternative or first step: keep the value-function form and tune its weights, or learn a linear/small model on richer features, measured with the same botmatch (the existing alternative "contender" weights gave no gain here: 47.8%).

### Gaps
- No measurement of NN inference speed in Rust, training time, or achievable playing strength.
- PyTorch compatibility with Python 3.14 and download sizes were not verified (no web access used for this task).
- Whether board-tensor/CNN or graph networks would be needed for placement strength is unknown from local sources.
