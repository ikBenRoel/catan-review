# Open-source Catan AI projects outside the Catanatron repository (researched 2026-12-03)

All strength figures below are **reported by the project authors, not verified by us**. No external code was executed and no model or pickle file was loaded. Repos were read through `gh` (read-only) and shallow clones in `C:\Users\roelb\AppData\Local\Temp\claude\s\438137882906\scratchpad\ext_repos`. "F" = Catanatron `ValueFunctionPlayer` (our value bot). "AB:2" = `AlphaBetaPlayer` depth 2.

## What exists per project (approach, rules, strength, code/weights, license, speed, activity, coupling)

### Takeaway
Several very recent (Oct-Dec 2026) public projects target exactly 1v1 to 15 VP on Catanatron-derived engines and report 89-98% against F; the two most usable are `mcrco/catanrl` (graph net, no weights published, no license on the main repo) and `PeterLP123/catanatron-1v1` (Rust NNUE planner, weights in repo, GPL-3.0). The two projects named in the brief (`Eli6th/catan-rl`, `rafxrs/carla`) are 4-player and are not useful as a stronger 1v1 bot.

### Cited Findings

#### Comparison table (details and sources in the subsections)

| Project | Players / VP | Reported strength | Weights public | License | Language | Last activity |
|---|---|---|---|---|---|---|
| mcrco/catanrl | 2 / 15 | 89.65% vs F, 2,000 games, fair | No (not found) | none on main repo; engine GPL-3 | Python + C++20 | 2026-10-10 |
| PeterLP123/catanatron-1v1 | 2 / 15 | 97.3% vs F, 292/300 | Yes (JSON NNUE) | GPL-3.0-or-later | Python + Rust | 2026-12-01 |
| OwenChen07/colonist-ai | 2 / 15 | about 95-97% vs AB:2 (400 games each) | No (not found) | GPL-3.0 | Python | 2026-10-29 |
| CarterLagasse/catanatron-agents | 2 / 10 | 74.6% vs F, 4,000 games | Yes (.npz) | GPL-3.0 | Python / JAX | 2026-11-06 |
| AaravG42/catan-bot | 2 / 10 | 83.5% vs F, 600 games | Yes (.npz) | GPL-3.0 | Python + C | 2026-11 |
| Sai-durga-5/Catan-Strategy-Bot | 2 / hackathon (10) | 77.6% vs F, 1,000 games | n/a (hand eval) | GPL-3.0 | Python | 2026-11-04 |
| nauqs/rl-catan | 2 / 10 | 48% vs AB:2; 30-43% vs F | not checked | MIT | Python + Rust | 2026-10-25 |
| Eli6th/catan-rl | 4 / 7 | 82% vs 3 heuristics (leaky) | Yes (.pt, .ctnn) | MIT | Rust + Python | commits 2026-06-11 |
| rafxrs/carla | 4 / 10 | no trained-agent result found | No | none (GPL-3 for ported bots) | Python | 2026-11-29 |
| henrycharlesworth/settlers_of_catan_RL | 4 / not stated | 47/100 search vs 3 copies of own policy | Yes (.pt) | none | Python | 2022-04-06 |
| seanpatrickmay/AlphaSettler | 4 / not checked | 58.5% vs 3 AB bots, 800 games | not checked | none | Rust + Python | 2026-10-12 |

#### mcrco/catanrl (best match to our rules)
- Two-player Catan, Catanatron rules: BASE map, 15 VP, discard limit 9, official-spiral number placement; no player trading (not in the 313-action table); 1000-turn truncation counts as draw. — [report.typ](https://github.com/mcrco/catanrl/blob/HEAD/report/report.typ), [README](https://github.com/mcrco/catanrl/blob/HEAD/README.md)
- Approach: 0.5M-parameter graph network, DAgger imitation of F, then self-play multi-agent PPO, optional PUCT MCTS with exact chance nodes. — [README](https://github.com/mcrco/catanrl/blob/HEAD/README.md)
- Reported vs F: raw policy belief-averaged (fair) 89.65% (95% CI 88.2-90.9), 2,000 games on the Python Catanatron engine; MCTS 256 determinized (fair) 90.5% (88.5-92.2), 1,000 games; MCTS 1024 seeing hidden cards 92.7%. Native C++ engine, 10,000 games: 89.58% (first seat 91.2%, second 88.0%). — [README](https://github.com/mcrco/catanrl/blob/HEAD/README.md), [report.typ](https://github.com/mcrco/catanrl/blob/HEAD/report/report.typ)
- From-scratch self-play runs reach about 85-87% vs F after 94-98M environment steps, taking 8.75 h on one RTX 2070 SUPER (8 GB) with 31 GB host RAM (graph-s, about 3.1k steps/s). The best reference used 73.7M PPO steps after a short DAgger stage. — [report.typ](https://github.com/mcrco/catanrl/blob/HEAD/report/report.typ)
- Speed: native evaluation takes 13-16 s per 1,000 games with the raw policy (batched GPU), 40-45 min with MCTS-256, 6.8 h with MCTS-1024. The graph backbone forward costs about 6 ms for any batch up to about 32 rows, about 2 ms with CUDA graphs. Native search uses about 300 us per simulation and about 39 MB per 256-sim tree. — [report.typ](https://github.com/mcrco/catanrl/blob/HEAD/report/report.typ)
- Hidden information: the only hidden item in 1v1 without trading is the opponent's development-card hand; the project enumerates its exact belief and averages the policy over hypotheses; determinized MCTS also rebuilds the deck. Knowing the true cards was worth under 1.1 points. — [report.typ](https://github.com/mcrco/catanrl/blob/HEAD/report/report.typ)
- The network input in the default "full" mode includes opponent dev cards and hidden VP; fairness therefore depends on the belief-averaging wrapper. — [report.typ](https://github.com/mcrco/catanrl/blob/HEAD/report/report.typ), [preset yaml](https://github.com/mcrco/catanrl/blob/HEAD/configs/models/catan-graph-s-flat-2p-full-sep.yaml)
- Runs are saved under `experiments/` which is gitignored; I found no model files in the repo, no release assets, and no Hugging Face models under author `mcrco` or search "catanrl". — [README](https://github.com/mcrco/catanrl/blob/HEAD/README.md), [HF API](https://huggingface.co/api/models?author=mcrco)
- License: GitHub reports no license for catanrl. Engines: [cppanatron](https://github.com/mcrco/cppanatron) is GPL-3.0-or-later; [mcrco/catanatron](https://github.com/mcrco/catanatron) fork is GPL-3.0. The graph backbone is a port of "Canopy" by cullback, which the author states has no license file. — [README](https://github.com/mcrco/catanrl/blob/HEAD/README.md). `github.com/cullback/canopy` returned 404 on 2026-12-03.
- cppanatron is a C++20 port of Catanatron (including F) with PUCT; native search is perfect-information only, determinization is Python-side. Described by its author as completely written with Codex. — [cppanatron README](https://github.com/mcrco/cppanatron/blob/HEAD/README.md)
- Setup requires uv, Python 3.11+, a C++20 compiler; PyTorch CUDA extra. — [README](https://github.com/mcrco/catanrl/blob/HEAD/README.md)
- Repo created 2025-10-26, latest commit 2026-10-10. — [commits](https://github.com/mcrco/catanrl/commits)

#### PeterLP123/catanatron-1v1
- GPL-3.0-or-later fork of Catanatron. Preset: exactly 2 players, 15 VP, BASE map, official spiral, **balanced dice** (36-card deck style with streak adjustments), **friendly robber** (protects at 2 visible VP), discard limit 9. Author notes "Colonist-style" is not independently verified against the real service. — [RULES.md](https://github.com/PeterLP123/catanatron-1v1/blob/HEAD/docs/RULES.md)
- Best agent "RN v2": Rust engine `catan_rs`, 132 hidden-info-safe features, ensemble of 5 midgame + 5 opening NNUE-style MLPs plus SPSA-tuned beam planner. Reported vs F: 292/300 (97.3%, CI 94.8-98.6) in two "locked final" runs of 100 and 200 games; AB:2 20/20; 8.55 ms per decision. Against its own earlier planner in Rust: 3,110/4,000. — [README](https://github.com/PeterLP123/catanatron-1v1/blob/HEAD/README.md), [RESULTS_LOG](https://github.com/PeterLP123/catanatron-1v1/blob/HEAD/docs/RESULTS_LOG.md)
- Lighter variants: "RN v1" 97.0% (291/300) at 1.31 ms per decision; "RS" (Rust SPSA beam + opening net) 93.3% (280/300) at 1.5 ms; pure-Python planner "P" 92.0% (46/50) at 6.06 ms; pure neural PPO 72.0% (144/200) at 0.22 ms. — [README](https://github.com/PeterLP123/catanatron-1v1/blob/HEAD/README.md)
- Weights are committed: `nnue_mid_v2_ens5.json` (2.3 MB), `nnue_open_v2_ens5.json` (1.3 MB), v1 versions, `spsa_leaf_params_v1.json`, in [catanatron/catanatron/players](https://github.com/PeterLP123/catanatron-1v1/tree/HEAD/catanatron/catanatron/players). JSON, so loadable without pickle. Rust source about 8,100 lines in [catan_rs/src](https://github.com/PeterLP123/catanatron-1v1/tree/HEAD/catan_rs/src).
- Coupling hook exists: `RustGame.from_python_game(py_game)` reads a live Python Catanatron game, including `vps_to_win`, `discard_limit`, `friendly_robber`, `dice_mode`, and syncs the public belief via the fork's `catanatron.players.public_belief.estimate_opponent_hand_belief`. — [lib.rs](https://github.com/PeterLP123/catanatron-1v1/blob/HEAD/catan_rs/src/lib.rs)
- Tests scramble opponent hand mix, dev-card types, hidden VP and deck order (totals kept equal) and require identical planner/rollout output. — [test_catan_rs_parity.py](https://github.com/PeterLP123/catanatron-1v1/blob/HEAD/tests/test_catan_rs_parity.py)
- The log states that numbers before a 2026-07-12 evaluation-accounting fix are provisional, and that one earlier wrapper result was invalidated after a hidden-information leak was found in audit. — [RESULTS_LOG](https://github.com/PeterLP123/catanatron-1v1/blob/HEAD/docs/RESULTS_LOG.md)
- Repo created 2026-05-20, last push 2026-12-01 (Runs 70-73 all committed that day). — [commits](https://github.com/PeterLP123/catanatron-1v1/commits)

#### OwenChen07/colonist-ai
- Fork-based (Catanatron) AlphaZero-style bot for Colonist 1v1: 15 VP, balanced dice, friendly robber, 9-card discard limit; never trades with the opponent. Graph network over the board, Gumbel MCTS with chance nodes, self-play with promotion gate, later a PPO line with KL penalty. — [PROJECT_SUMMARY](https://github.com/OwenChen07/colonist-ai/blob/HEAD/docs/PROJECT_SUMMARY.md)
- Reported vs AB:2: 92.5-97.25% over 400-game benchmarks for promoted nets (e.g. round 150: 97.25%; round 189: 96.5%). Their ladder: AB:2 vs F 53.7% +/- 2.8 under these rules. — [experiments.md](https://github.com/OwenChen07/colonist-ai/blob/HEAD/archive/records-2026-10-22/experiments.md), [PLAN.md](https://github.com/OwenChen07/colonist-ai/blob/HEAD/PLAN.md)
- Reported against humans: about 6,000 ranked colonist.io 1v1 games over two weeks, 59% wins overall (about 1,500 of the wins by resignation), top account rating 2519, global rank 8. Project paused 2026-10-22 when cloud credits ran out. — [PROJECT_SUMMARY](https://github.com/OwenChen07/colonist-ai/blob/HEAD/docs/PROJECT_SUMMARY.md)
- Before each search the opponent's hidden development cards are re-dealt from unseen cards, so the search cannot use them or the deck order. — [mcts.py](https://github.com/OwenChen07/colonist-ai/blob/HEAD/catanatron/catanatron/colonist/mcts.py)
- No net weights found in HEAD or branch `main-9mnmbh`; `/models/` and `/runs/` are gitignored; no release assets. — [.gitignore](https://github.com/OwenChen07/colonist-ai/blob/HEAD/.gitignore)
- Their notes report that upstream Catanatron look-ahead chance branches never applied their outcome (dev-card branches drew the real next card, so AlphaBeta saw the deck); upstream [PR #385](https://github.com/bcollazo/catanatron/pull/385) "chance-node branches never produce the outcome they were built for" was open on 2026-12-03. Fixing it did not measurably change AB strength in their 200-game checks. — [PLAN.md](https://github.com/OwenChen07/colonist-ai/blob/HEAD/PLAN.md)
- The repo includes a bridge that played live ranked games on colonist.io; its own plan warns colonist's terms may forbid automation. — [PLAN.md](https://github.com/OwenChen07/colonist-ai/blob/HEAD/PLAN.md), [HANDOFF.md](https://github.com/OwenChen07/colonist-ai/blob/HEAD/HANDOFF.md)

#### CarterLagasse/catanatron-agents
- GPL-3.0 fork with a JAX simulator, PPO and PSRO; 1v1 BASE map, `vps_to_win` default 10 (configurable parameter). Observations remove hidden information (tested). — [jax_rl README](https://github.com/CarterLagasse/catanatron-agents/blob/HEAD/catanatron/catanatron/jax_rl/README.md), [env.py](https://github.com/CarterLagasse/catanatron-agents/blob/HEAD/catanatron/catanatron/jax_rl/env.py)
- Reported on the real Python engine: GPU PSRO greedy 74.6% vs F (73.2-75.9, 4,000 games) and 76.6% vs AB:2 (1,000 games); GPU PPO 69.5% vs F. Mirror controls about 48-50%. — [RESULTS.md](https://github.com/CarterLagasse/catanatron-agents/blob/HEAD/catanatron/catanatron/jax_rl/RESULTS.md)
- `.npz` agents committed under [agents/](https://github.com/CarterLagasse/catanatron-agents/tree/HEAD/agents) (ppo-easy/medium/hard, psro-easy/medium/hard). The README says the site's 1v1 agents were trained under the old (pre-fix) rules. Their fork changes six rules versus upstream (longest road, win only on own turn, bank shortage, etc.). — [README](https://github.com/CarterLagasse/catanatron-agents/blob/HEAD/README.md)

#### Hackathon bots (2-player Catanatron, Oct 2026)
- AaravG42/catan-bot: expected-value over chance outcomes, small own-turn search, hand evaluation plus two 64-32 MLPs, setup rollouts; 83.5% +/- 3.0 vs F over 600 games, 85.7% +/- 2.2 on the 1,000-game event leaderboard; one CPU core, about 12.5 ms per decision clock; C engine claimed move-identical to catanatron on 100,000 games; `.npz` weights; GPL-3.0. Engine README: 2 players, 10 VP, no player trade, no friendly robber. — [README](https://github.com/AaravG42/catan-bot/blob/HEAD/README.md), [engine README](https://github.com/AaravG42/catan-bot/blob/HEAD/engine/README.md)
- Sai-durga-5/Catan-Strategy-Bot: hand-written evaluation with expectation over chance; 77.6% +/- 2.6 vs F over 1,000 games; about 113 ms CPU per game; a learned evaluation and 2-ply search did not beat it; GPL-3.0. — [README](https://github.com/Sai-durga-5/Catan-Strategy-Bot/blob/HEAD/README.md)
- Rutvik-294/catan-agent: PIMC over K sampled worlds with the value function; no win rate in README; no license. — [README](https://github.com/Rutvik-294/catan-agent/blob/HEAD/README.md)

#### nauqs/rl-catan
- 1v1 to **10 VP** vs Catanatron, 40-500 games per entry: behaviour clone of F 43% vs F; PPO about 9% vs F; best (Rust-engine graph transformer + depth-3 policy-pruned search) 48% vs AB:2. Plain PPO plateaued near 5% vs F across about ten runs. MIT license; builds on a vendored copy of the catan-rl Rust engine. — [README](https://github.com/nauqs/rl-catan/blob/HEAD/README.md), [EXPERIMENTS.md](https://github.com/nauqs/rl-catan/blob/HEAD/docs/EXPERIMENTS.md)

#### Eli6th/catan-rl
- Rust engine (about 88 ns/step), PyO3 env, PPO self-play, "AlphaZero-lite" (policy prior + random rollouts, 512-wide MLP). **4 players, first to 7 VP**; headline 82% vs three frozen scripted heuristics (fair share 25%). Engine supports 2 players and a configurable target (3-20), and bounded 1-2-for-1 player trading. — [README](https://github.com/Eli6th/catan-rl/blob/HEAD/README.md), [rust README](https://github.com/Eli6th/catan-rl/blob/HEAD/rust/README.md), [game.rs](https://github.com/Eli6th/catan-rl/blob/HEAD/rust/catan-core/src/game.rs)
- The 82% comes from 120-150 games per variant; the ledger states "4-player, first-to-7 VP, perfect information". No 1v1, no Catanatron comparison. — [EXPERIMENTS.md](https://github.com/Eli6th/catan-rl/blob/HEAD/training/results/EXPERIMENTS.md)
- Weights committed (`models/catan-512-best.pt`, `catan-512.ctnn`); MIT license; 11 commits, all dated 2026-06-11 (GitHub `pushed_at` 2026-11-11); 1 star. — [repo](https://github.com/Eli6th/catan-rl)

#### rafxrs/carla
- 4-player (`NUM_PLAYERS = 4`), 10 VP, domestic trading including counteroffers; own Python rules engine; PPO with MLP/GNN, set attention, GRU belief over opponents' cards; league training. — [README](https://github.com/rafxrs/carla/blob/HEAD/README.md), [constants.py](https://github.com/rafxrs/carla/blob/HEAD/src/carla/engine/constants.py), [config.py](https://github.com/rafxrs/carla/blob/HEAD/src/carla/engine/config.py)
- Published numbers are for its **hand heuristic**, not a trained network: 31.6% vs three Catanatron F and 29.1% vs three AB:2 (320 boards x 4 seats = 1,280 games; 25% is parity). — [benchmarks README](https://github.com/rafxrs/carla/blob/HEAD/docs/benchmarks/README.md), [strength_parity.json](https://github.com/rafxrs/carla/blob/HEAD/docs/benchmarks/results/strength_parity.json)
- No checkpoint files in the repo; no repo license (README claims the original code as the four authors' intellectual property; ported/reused Catanatron and JSettlers code is GPL-3.0-or-later). Active: commits through 2026-11-28, pushed 2026-11-29. — [README](https://github.com/rafxrs/carla/blob/HEAD/README.md), [benchmarks README](https://github.com/rafxrs/carla/blob/HEAD/docs/benchmarks/README.md)
- Engine speed on one cloud core: about 95 heuristic games/s, about 3.8k learner steps/s. It does contain native ports of F and AB:2 and a mirror that runs CARLA agents inside Catanatron. — [README](https://github.com/rafxrs/carla/blob/HEAD/README.md), [benchmarks README](https://github.com/rafxrs/carla/blob/HEAD/docs/benchmarks/README.md)

#### Henry Charlesworth, settlers_of_catan_RL
- PPO + root-only sampled forward search; 4 players with player trading; about 1 month on a 32-core, 128 GB, RTX 3090 machine, about 450M decisions. Forward search won 47 of 100 games against three copies of the final policy; base thinking time 10 s per decision. Hidden info: min/max bounds on opponents' resources; search resamples unknown cards. Author reports trading was not mastered. — [writeup](https://settlers-rl.github.io/)
- Pretrained agent in `RL/results/default_after_update_3825.pt`; author: "not quite at the level of a good human"; no license on GitHub; last push 2022-04-06; pins numpy 1.20.3 / torch 1.10.2. — [repo](https://github.com/henrycharlesworth/settlers_of_catan_RL)

#### Other finds
- seanpatrickmay/AlphaSettler: Rust engine, information-set MCTS with exact belief over hands, GNN; 4 players; network bot 0.585 of 800 games against three Catanatron AB bots; no license; Apple M1 Pro; about 28,000 net-evaluated sims/s per core. — [README](https://github.com/seanpatrickmay/AlphaSettler/blob/HEAD/README.md). (A copy at `repowiki-app/AlphaSettler` describes itself as a sample with fictional authors.)
- midori11111111/catan-challenger-research: human-informed policy + opening ranker; 503/600 (83.8%) vs F, but in a **4-player** table with two challengers vs two opponents; runner targets macOS/Linux; GPL-3.0. — [README](https://github.com/midori11111111/catan-challenger-research/blob/HEAD/README.md)
- charlestang06/colonist-rl: public-information heuristic "planner" (default 4-player), PPO deferred; GPL-3.0; active 2026-12-03. — [README](https://github.com/charlestang06/colonist-rl/blob/HEAD/README.md)
- NoahLaforet/CatanBot: Colonist advisor on Catanatron; GPL-3.0; last push 2026-07-07. — [repo](https://github.com/NoahLaforet/CatanBot)
- johngpuma/catan-1v1-arena: MIT browser UI for 1v1 to 15 (balanced dice, friendly robber) on Catanatron. — [repo](https://github.com/johngpuma/catan-1v1-arena)
- A web search summary describes `pattssun/catan-rl` as 4-player focused with a learned policy that stayed weak, but the repo returned 404 through the GitHub API when checked (unconfirmed). — [link](https://github.com/pattssun/catan-rl)
- kvombatkere/Catan-AI (MIT, last push 2022-07-07) and BlockCat/catzero2 (generic AlphaZero in Rust, no license): no usable 1v1 strength figure seen. — [Catan-AI](https://github.com/kvombatkere/Catan-AI), [catzero2](https://github.com/BlockCat/catzero2)
- Hugging Face API searches ("catan", "catanatron", "settlers of catan" for models, datasets, spaces) showed no game-playing Catan policy with weights apart from LLM fine-tunes by name (e.g. `g8967/Qwen2.5-3B-Instruct-Catan-SFT`, `mtfum/catan-lfm2-vm`, not inspected in depth); `nithinmanoj10/CataNET-*` are MIT computer-vision board detectors, not players. — [HF search](https://huggingface.co/api/models?search=catan), [CataNET](https://huggingface.co/nithinmanoj10/CataNET-Meridian-v1.0-Small)

### Inferences
- Local context: `review/botmatch.py` creates games with only `vps_to_win=15`, so friendly robber and balanced dice are presumably off and the discard limit is the engine default (7 in the local CLI config). None of the strong 15-VP projects measured exactly that setting: mcrco uses discard 9; PeterLP123 and OwenChen07 add balanced dice and friendly robber. Whichever rules the real reviewed games use (Colonist 1v1?) should be fixed first.
- Coupling effort estimates (our judgment, not tested):
  - PeterLP123 RN/RS: **low to medium**. Python-to-Rust state sync already exists; needs their fork's `dice_mode` attribute and `public_belief` module (our `catanatron/` tree showed no `dice_mode` in a grep), a maturin build on Windows, and a check of rule differences. For rollouts the cleanest route is to merge `catan_rs` evaluator/NNUE into our Rust port. Weights were trained under balanced dice + friendly robber + discard 9, so retraining or revalidation is needed for other rules.
  - mcrco: **medium**. Same action table family as Catanatron and a Catanatron-compatible C++ engine, but no weights: we would train ourselves (about 9 h on a 2070 SUPER, so plausibly similar or faster on an RTX 3060 Ti; the 3700X and 16 GB RAM are weaker than their host, so unverified). Re-implementing the method (DAgger from F + PPO) is possible without copying unlicensed code. For rollouts, a GPU net is a poor fit for our CPU-threaded Rust playouts unless batched; a 0.5M-parameter graph net on CPU per decision is likely much slower than our Rust value bot.
  - AaravG42 / Sai-durga: **low** for Python catanatron (hackathon kit interface, small adapter), but tuned for 10 VP.
  - CarterLagasse: **medium** (flat observation tied to their fork and 10 VP; numpy inference path imports jax optionally, not verified).
  - OwenChen07: code reusable (GPL-3) but **needs training from scratch**; it used a cloud fleet over two weeks.
  - Eli6th, carla, Charlesworth, AlphaSettler: **high** (own engines, 4-player observations/action codecs); weights would not transfer to 1v1 to 15.
- GPL-3.0 code can be combined with our Catanatron-derived (GPL-3.0) code. Repos with no license (mcrco/catanrl main repo, carla, Charlesworth, Rutvik-294, AlphaSettler) grant no reuse rights by default; ask the author before copying code.
- Avoid reusing any live colonist.io automation; it is irrelevant to the review and carries terms-of-service risk.

### Gaps
- No per-decision single-thread CPU latency found for mcrco, CarterLagasse, Eli6th AlphaBot, nauqs, or the final colonist-ai net on comparable hardware. PeterLP123's hardware for the ms figures was not identified.
- Windows 11 buildability was not tested for any project (nothing was built or run). midori states native Windows is unsupported.
- Canopy (Nexus-v3) could not be inspected (404).
- Reddit: I did not locate or read any relevant r/Catan or r/reinforcementlearning thread; searches returned none. Blog coverage was thin; `aniaggarwal.github.io/catan-rl` only returned a redirect notice and was not followed. A hobby post (lcmchris "Alpha catan") and student theses surfaced in search but were not read.
- Academic papers (Gendre and Kaneko, DeepCatan, LLM agents) were not read here.
- GitHub search is not exhaustive; many of these repos have 0-3 stars and appeared only in "recently updated" searches.

## Is the reported evidence credible (baseline, sample size, hidden-information leakage)?

### Takeaway
mcrco has the strongest evidence (large samples, mirror/oracle controls, explicit fair belief averaging); PeterLP123 and CarterLagasse also report careful protocols. Eli6th's 82% is not valid as a fair-play figure: the search clones the true game, including opponents' hands, dev deck order and the dice RNG.

### Cited Findings
- **Eli6th, clairvoyance (verified by reading source):** `AlphaBot::rollout_value` does `base.clone()` and simulates without resampling hidden cards or reseeding; both root and leaf observations use `Visibility::Perfect` (opponent hands and dev cards visible). — [alpha.rs](https://github.com/Eli6th/catan-rl/blob/HEAD/rust/catan-env/src/alpha.rs), [obs.rs](https://github.com/Eli6th/catan-rl/blob/HEAD/rust/catan-env/src/obs.rs)
- The game RNG lives inside the cloned state (`GameState.rng`) and dice are drawn from it. — [state.rs](https://github.com/Eli6th/catan-rl/blob/HEAD/rust/catan-core/src/state.rs), [resources.rs](https://github.com/Eli6th/catan-rl/blob/HEAD/rust/catan-core/src/resources.rs)
- The repo's own comment on its greedy bot says cloning the game clones the RNG so simulating a roll "would let the bot peek at the actual dice", and that dev-card and steal simulation reveal the true draw. `RolloutBot` (the 72.5% figure) also clones the full game. — [eval.rs](https://github.com/Eli6th/catan-rl/blob/HEAD/rust/catan-core/src/eval.rs), [players.rs](https://github.com/Eli6th/catan-rl/blob/HEAD/rust/catan-core/src/players.rs)
- The `alpha.rs` header calls the rollouts "determinized", but I saw no resampling step in the file. — [alpha.rs](https://github.com/Eli6th/catan-rl/blob/HEAD/rust/catan-env/src/alpha.rs)
- Eli6th's opponents are its own heuristics, whose baseline seat scores 26% (fair share). "Realistic" (hidden) visibility is listed as future work. — [README](https://github.com/Eli6th/catan-rl/blob/HEAD/README.md), [EXPERIMENTS.md](https://github.com/Eli6th/catan-rl/blob/HEAD/training/results/EXPERIMENTS.md)
- **carla:** states the engine hides other seats' hands/dev cards with a leak test; all benchmark bots see only own cards and public counts; Catanatron search plans in a sampled world. Native F port matched 1381/1381 decisions. But no trained-agent strength found in README, benchmarks README or results folder. — [README](https://github.com/rafxrs/carla/blob/HEAD/README.md), [benchmarks README](https://github.com/rafxrs/carla/blob/HEAD/docs/benchmarks/README.md)
- **mcrco:** Wilson 95% CIs, both seats, paired seeds, McNemar tests; documents winner's-curse bias of up to 2 points from selecting checkpoints on training-time evals; oracle vs fair differ by at most 1.1 points across 20 evaluations. — [report.typ](https://github.com/mcrco/catanrl/blob/HEAD/report/report.typ)
- **mcrco:** the "1024-sim 92.7%" and the main MCTS table use the true game (sees hidden cards); only the belief-averaged and determinized figures are fair. — [report.typ](https://github.com/mcrco/catanrl/blob/HEAD/report/report.typ)
- **PeterLP123:** hidden-information invariance tests; pre-committed held-out seeds; both seats; but only 300 Python-engine games vs F for the champion (below our 400) and 20 vs AB:2; many sequential experiments (73 runs). — [README](https://github.com/PeterLP123/catanatron-1v1/blob/HEAD/README.md), [tests](https://github.com/PeterLP123/catanatron-1v1/blob/HEAD/tests/test_catan_rs_parity.py)
- **PeterLP123 conversion detail:** the Python-to-Rust sync copies the true state and then overwrites the belief from the Python public card counter; safety relies on planner code never reading true opponent fields. — [lib.rs](https://github.com/PeterLP123/catanatron-1v1/blob/HEAD/catan_rs/src/lib.rs)
- **CarterLagasse:** 4,000 games vs F, mirror control F vs F 49.05% over 12,000 games, author flags up to 1-2 points seat/side bias; strength vs humans not measured. — [RESULTS.md](https://github.com/CarterLagasse/catanatron-agents/blob/HEAD/catanatron/catanatron/jax_rl/RESULTS.md)
- **colonist-ai:** paired boards with seats swapped; dev cards re-dealt before search. The AB:2 benchmark is 400 games per net. — [PLAN.md](https://github.com/OwenChen07/colonist-ai/blob/HEAD/PLAN.md), [mcts.py](https://github.com/OwenChen07/colonist-ai/blob/HEAD/catanatron/catanatron/colonist/mcts.py)
- **Charlesworth:** 100-game search result only against copies of itself, so it says nothing about strength vs F. — [writeup](https://settlers-rl.github.io/)

### Inferences
- Eli6th's rollouts effectively know the future dice stream (partly perturbed by how the random actions consume the RNG, e.g. steals), the true deck and opponents' hands. 82% should be treated as an upper bound under cheating, and the weights were trained with perfect information.
- Three independent projects report very high win rates for good 1v1-to-15 bots against F/AB:2 (mcrco about 90% vs F; PeterLP123 about 92-98% vs F; colonist-ai about 95-97% vs AB:2). This mutual consistency makes "F is far from the ceiling at 15 VP" credible, even though each is self-reported.
- In 1v1 without player trading, opponent resource hands are legally deducible (mcrco states this), so bots that track exact resource hands are not leaking. Our `review/infoset.py` has a comment indicating it is deliberately conservative about discards, which is stricter.
- Results measured at 10 VP (CarterLagasse, AaravG42, Sai-durga, nauqs) cannot be assumed to hold at 15 VP.

### Gaps
- None of the figures were reproduced. I did not audit mcrco's belief code, CarterLagasse's observation builder, AaravG42's or Sai-durga's hidden-information handling, or colonist-ai's encoder line by line.
- Independence of the three 15-VP results was not established (all are recent and may share ideas or AI-assisted development).

## Which projects have a realistic chance of beating Catanatron's value bot >= 65% in 1v1 to 15?

### Takeaway
Realistic: PeterLP123/catanatron-1v1 (ready weights, fastest route) and the mcrco/catanrl method (best evidence, but must be retrained); OwenChen07/colonist-ai likely too but without weights. Eli6th, carla and Charlesworth are not realistic candidates.

### Cited Findings
- mcrco: 89.65% vs F, fair, 15 VP, 2,000 games; even from-scratch runs about 85-87% on one 8 GB GPU in under 9 h. — [report.typ](https://github.com/mcrco/catanrl/blob/HEAD/report/report.typ)
- PeterLP123: 93-97% vs F with Rust planners at 1.3-8.6 ms per decision, 15 VP under Colonist preset; even the hand-written Python planner reports 92% (46/50). — [README](https://github.com/PeterLP123/catanatron-1v1/blob/HEAD/README.md)
- colonist-ai: about 95-97% vs AB:2 at 15 VP; AB:2 vs F about 53.7%. — [experiments.md](https://github.com/OwenChen07/colonist-ai/blob/HEAD/archive/records-2026-10-22/experiments.md), [PLAN.md](https://github.com/OwenChen07/colonist-ai/blob/HEAD/PLAN.md)
- CarterLagasse 74.6% and AaravG42 83.5% / Sai-durga 77.6% vs F, all 10 VP. — [RESULTS.md](https://github.com/CarterLagasse/catanatron-agents/blob/HEAD/catanatron/catanatron/jax_rl/RESULTS.md), [AaravG42](https://github.com/AaravG42/catan-bot/blob/HEAD/README.md), [Sai-durga](https://github.com/Sai-durga-5/Catan-Strategy-Bot/blob/HEAD/README.md)
- Negative evidence: plain PPO stalled near 5% vs F in nauqs (10 VP), whereas imitation of F reached 43-47%; learned value functions failed there as search leaves. — [EXPERIMENTS.md](https://github.com/nauqs/rl-catan/blob/HEAD/docs/EXPERIMENTS.md)
- PeterLP123 reports that noisy Monte Carlo multi-turn rollouts lost to its beam planner and that the evaluation function was the main bottleneck. — [RESULTS_LOG](https://github.com/PeterLP123/catanatron-1v1/blob/HEAD/docs/RESULTS_LOG.md)

### Inferences
- Suggested order of attack (our recommendation):
  1. Independently benchmark PeterLP123 `RS`/`RN` (or Python `P`) against our value bot with our harness: 400+ games, same maps, both colors, first under their preset, then under our rules. Even with a large drop from rule changes there is a lot of margin above 65%. Read the code before building it.
  2. If the real review rules differ, or CPU rollout speed matters, retrain a small NNUE-style evaluator on our own rules in our Rust engine (PeterLP123's recipe: self-play data, multi-task win/VP-diff loss, small MLP). This suits CPU rollouts on the 3700X much better than a graph net on the GPU.
  3. As a stronger but heavier option, reproduce mcrco's DAgger-from-F + self-play PPO recipe on the RTX 3060 Ti.
- For rollouts, the NNUE/beam approach (about 1-9 ms per decision) is comparable to or cheaper than the Python value bot's about 5 ms; a faster Rust build of it fits our use best. This comparison crosses different hardware and is unverified.
- Low-cost ideas even without external code: expected value over exact chance outcomes, own-turn search, and setup-phase rollouts, which account for most of AaravG42's reported gain from 71.8% to 83.5% (10 VP).
- Eli6th is useful only as a Rust engine/RL-env design reference (MIT); carla only as a reference for belief modelling and Catanatron/JSettlers ports.

### Gaps
- No project reported results under exactly "1v1, 15 VP, default Catanatron robber/dice/discard 7"; the >= 65% claim for our setting is therefore untested for every candidate.
- No figure found for any candidate's strength inside a rollout-based win-probability estimator (calibration of resulting win chances against real outcomes), which matters for the review as much as raw strength.
- Only colonist-ai reports results against humans; none against strong humans in a controlled test.
