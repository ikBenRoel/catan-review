# Catanatron ecosystem: bots stronger than the value-function bot (researched 2026-12-03)

## Which bots exist upstream, how strong and how fast are they?

### Takeaway
Upstream ships no bot with credible evidence of clearly beating the value-function bot ("F"): the documented 80% for AlphaBeta(2) rests on 25 games, and newer measurements put AlphaBeta at or below parity. The upstream search bots also have a live chance-node bug (open PR #408) that is present in the locally vendored commit.

All figures below are REPORTED by the sources, not verified by us. Bot code was read, not executed.

### Cited Findings

Version status
- Upstream `main` head is `ecf9311` (2026-09-08, "Rework custom bots: shared registry, one lifecycle, bots in any language", #386); repo pushed 2026-09-16, about 450 stars, 159 forks, GPL-3.0, no GitHub release. The locally vendored submodule is at the same commit `ecf9311`, so there is no newer upstream main — [repo](https://github.com/bcollazo/catanatron), [commits](https://github.com/bcollazo/catanatron/commits/main)
- PyPI's newest release is 3.2.1, uploaded 2022-07-17, far behind GitHub main — [PyPI](https://pypi.org/project/catanatron/). A third party notes that 3.2.1 has a different action space from current main — [Team Blanc requirements.txt](https://github.com/AaravG42/catan-bot/blob/main/requirements.txt)

Official leaderboard (1v1; VP target not stated)
| Player | Reported | Games |
|---|---|---|
| AlphaBeta(n=2) | 80% vs ValueFunction | 25 |
| ValueFunction | 90% vs GreedyPlayouts(25) | 25 |
| GreedyPlayouts(25) | 100% vs MCTS(100) | 25 |
| MCTS(100) | 60% vs WeightedRandom | 15 |
| WeightedRandom | 60% vs Random, 50% vs VictoryPoint | 1000 |
| VictoryPoint | 60% vs Random | 1000 |
— [Making Catanatron Stronger](https://docs.catanatron.com/advanced/making-catanatron-stronger) ([source file](https://github.com/bcollazo/catanatron/blob/main/documentation/advanced/making-catanatron-stronger.md))

Contradicting measurements
- Issue #381 (open, 2026-07-30), 1v1 base map, VP target not stated: AlphaBeta(2, pruning) won 35% vs ValueFunction (53-97; 95% CI 28-43%); SameTurnAlphaBeta(2, pruning) 37% (150 games); AlphaBeta(2, no pruning) 43% (60 games); AlphaBeta(1, pruning) 38% (60 games). In 4-player games the two were equal (101 vs 99 of 200). Median decision time 16 ms (AlphaBeta) vs 0.9 ms (value bot) — [issue #381](https://github.com/bcollazo/catanatron/issues/381)
- A fork's JAX-RL study (1v1, base map, Python engine with rule fixes, 10 VP per code default): `F` vs `AB:2` 49.9% (46.8-53.0%), about 1000 games — [CarterLagasse RESULTS.md](https://github.com/CarterLagasse/catanatron-agents/blob/main/catanatron/catanatron/jax_rl/RESULTS.md)
- The author's blog: AlphaBeta(2) vs ValueFunction 53-47 (100 games) — [BLOG_POST.md](https://github.com/bcollazo/catanatron/blob/main/docs/BLOG_POST.md) ([Medium](https://medium.com/@bcollazo2010/5-ways-not-to-build-a-catan-ai-e01bc491af17))

Per-bot notes (all: Python, GPL-3.0, code in repo, no weights files; no domestic trading by built-in bots)
- ValueFunctionPlayer (`F`): 1-ply; tries every action on a copy and scores with 13 hand-set weights. `base` and `contender` weight sets. Source comment: "For now, the base value function only considers 1 enemy player" — [value.py](https://github.com/bcollazo/catanatron/blob/main/catanatron/catanatron/players/value.py)
- Contender weights origin: the author says all weights were trial and error / intuition and he does not remember exactly how contender was obtained (SPSA or Bayesian optimization are the candidates he names) — [discussion #256](https://github.com/bcollazo/catanatron/discussions/256). Optimizer scripts exist: [spsa.py](https://github.com/bcollazo/catanatron/blob/main/catanatron_experimental/catanatron_experimental/spsa.py) (docstring "This seems to work! - November 7, 2021"), [rayopt.py](https://github.com/bcollazo/catanatron/blob/main/catanatron_experimental/catanatron_experimental/rayopt.py), `optunation.py`. No strength figure for them found.
- AlphaBetaPlayer (`AB`): expectimax-style alpha-beta, depth 2, expected value over chance outcomes, value-function leaves, optional pruning (`list_prunned_actions`: drops 1-tile initial spots, 4:1 trades when 3:1 is available, all but the most impactful robber move), 20 s time cap — [minimax.py](https://github.com/bcollazo/catanatron/blob/main/catanatron/catanatron/players/minimax.py), [tree_search_utils.py](https://github.com/bcollazo/catanatron/blob/main/catanatron/catanatron/players/tree_search_utils.py)
- SameTurnAlphaBetaPlayer: same search, stops when the turn passes — [minimax.py](https://github.com/bcollazo/catanatron/blob/main/catanatron/catanatron/players/minimax.py)
- MCTSPlayer: UCB tree with random playouts, default 10 simulations — [mcts.py](https://github.com/bcollazo/catanatron/blob/main/catanatron/catanatron/players/mcts.py). Blog: 100 simulations took about 3 s per turn and did not beat ValueFunction — [BLOG_POST.md](https://github.com/bcollazo/catanatron/blob/main/docs/BLOG_POST.md)
- GreedyPlayoutsPlayer: N=25 random playouts per action, multiprocessing — [playouts.py](https://github.com/bcollazo/catanatron/blob/main/catanatron/catanatron/players/playouts.py)
- WeightedRandom, Random, VictoryPoint: baselines only; blog reports WeightedRandom 6120 vs Random 3834 over 10,000 1v1 games — [BLOG_POST.md](https://github.com/bcollazo/catanatron/blob/main/docs/BLOG_POST.md)
- Gym/Gymnasium environment: an RL interface, not a bot — [gym README](https://github.com/bcollazo/catanatron/blob/main/catanatron/catanatron/gym/README.md)
- `catanatron_experimental` ML players (`reinforcement.py`, `online_mcts_dqn.py`, `dqn_utils.py`): research code — [folder](https://github.com/bcollazo/catanatron/tree/main/catanatron_experimental/catanatron_experimental/machine_learning/players)

Chance-node bug
- Open PR #408 (2026-12-02): since the Action Record rework (#336, Dec 2025), `execute_spectrum` (used by AlphaBeta and MCTS) puts the imagined outcome in `action.value`, which `apply_roll` and `apply_buy_development_card` ignore. So every dev-card branch draws the real top card (the bot effectively sees its next card), and the 2..12 roll branches are random samples that also consume the live game's RNG. The robber branch is unaffected. The PR author reports a depth-3 fork bot with exact chance nodes won 28.7% of 1200 four-player games vs three copies using the old behaviour (25% = equal) — [PR #408](https://github.com/bcollazo/catanatron/pull/408)
- Verified by us by reading the vendored code (not by running): `apply_roll` uses dice only from `action_record`, and `tree_search_utils.py` lines 66 and 81 execute the dev-card and roll branches without a record — [tree_search_utils.py](https://github.com/bcollazo/catanatron/blob/main/catanatron/catanatron/players/tree_search_utils.py), [apply_action.py](https://github.com/bcollazo/catanatron/blob/main/catanatron/catanatron/apply_action.py)

Other open upstream work
- PR #399: AlphaBeta crashes when offered a domestic trade; after fix it accepted 1 of 435 random 1-for-1 offers — [PR #399](https://github.com/bcollazo/catanatron/pull/399)
- PR #371: about 2.4x faster MCTS playouts (357 s to 150 s on a 2-game, 15 VP, discard 9 profile), open — [PR #371](https://github.com/bcollazo/catanatron/pull/371)
- PR #402: per-player card counting from public info only, open — [PR #402](https://github.com/bcollazo/catanatron/pull/402)
- PR #407 (2026-11-27): "tactical player" challenging AlphaBeta (details under third-party section) — [PR #407](https://github.com/bcollazo/catanatron/pull/407)
- Issues #378 (longest-road enumeration) and #376 (road through enemy settlement) are open rules-bug reports — [#378](https://github.com/bcollazo/catanatron/issues/378), [#376](https://github.com/bcollazo/catanatron/issues/376)

### Inferences
- Our own AlphaBeta-vs-F measurement (53.8% +/- 4.9, 400 games, 15 VP) was made on code containing the #408 bug, so our AlphaBeta both "peeked" at dev cards (not information-legal) and used noisy roll expectations. It should be re-measured after fixing; the sign of the change in strength is not known (peeking helps, noisy dice hurts).
- Independently of #408, upstream AlphaBeta expands opponent turns and steals from the true opponent hand and dev cards, so it needs the local `infoset` world sampling to be legal.
- The botmatch uses `Game(..., vps_to_win=15)` with engine defaults discard limit 7, friendly robber off ([game.py](https://github.com/bcollazo/catanatron/blob/main/catanatron/catanatron/game.py)). Many third-party 1v1 results use discard 9 and some use friendly robber / balanced dice.

### Gaps
- VP target and trading settings of the leaderboard and issue #381 are not stated.
- Issue #381 has no maintainer reply; its harness was not published in the issue.
- I did not read the full UI/web code or every closed PR.

## Are there trained neural networks or published weights, where, and under which license?

### Takeaway
Upstream publishes no usable trained weights. Third parties do, and several report 75-97% against F in 1v1; the most relevant downloadable ones are in mcrco/catanrl-v2 (GitHub releases, no license file), PeterLP123/catanatron-1v1 (JSON, GPL-3.0), CarterLagasse (npz, GPL-3.0) and two hackathon repos (npz).

### Cited Findings
Upstream
- No model/weight files (`.pt .pth .h5 .onnx .zip .pkl .pb .safetensors`) found in a shallow clone of main — [repo](https://github.com/bcollazo/catanatron)
- Author's attempts: cross-entropy method, DQN, supervised value nets, TensorForce (beat Random 80% after about 8 h, still clearly below ValueFunction) — [BLOG_POST.md](https://github.com/bcollazo/catanatron/blob/main/docs/BLOG_POST.md); a 7M-sample 2-layer NN value function "still doesnt beat hand-heuristic" — [RESULTS_LOG.md](https://github.com/bcollazo/catanatron/blob/main/docs/RESULTS_LOG.md)
- PR #297 (MaskablePPO): 100M steps over 4.96 days on an RTX 4070; 8% vs AB, 11% vs ValueFunction; 1525 MB model not uploaded — [PR #297](https://github.com/bcollazo/catanatron/pull/297). PR #287: 80% vs random after 10M steps — [PR #287](https://github.com/bcollazo/catanatron/pull/287)

Third party weights
- mcrco/catanrl-v2 releases: `puffer-graph2/full@e3350` and `ppo-2p-fr3/full@e4350` (1v1) attached to releases openhex-1v1-v2 through v3.1; `az-2p-kata` (v3, v3.1) and `az-2p-graph-m-uniform@e900` (v4, about 13 MB, 2026-11-21) — [releases](https://github.com/mcrco/catanrl-v2/releases). Format is PyTorch `.pt` in tar.gz with sha256 manifest. No license file in the repo (GitHub reports license null) — [repo](https://github.com/mcrco/catanrl-v2)
- mcrco/catanrl (v1): checkpoints are gitignored (not published); no license file. Its network is a port of Canopy's Nexus-v3, and "Canopy has no license file" — [report source](https://github.com/mcrco/catanrl/blob/main/report/report.typ). Its C++ engine cppanatron is GPL-3.0-or-later — [cppanatron](https://github.com/mcrco/cppanatron)
- Canopy (cullback/canopy, Rust AlphaZero, claims strongest public 1v1 bot without published win rates, per catanrl-v2): the GitHub repo returned 404 on 2026-12-03 — [catanrl-v2 canopy section](https://github.com/mcrco/catanrl-v2/blob/main/report/sections/canopy.typ)
- PeterLP123/catanatron-1v1: `nnue_mid_v2_ens5.json` (2.3 MB), `nnue_open_v2_ens5.json` (1.3 MB), v1 variants and `spsa_leaf_params_v1.json`, in repo, GPL-3.0 — [players folder](https://github.com/PeterLP123/catanatron-1v1/tree/main/catanatron/catanatron/players)
- CarterLagasse/catanatron-agents: PPO and PSRO checkpoints `agents/*.npz` (about 150 KB each), GPL-3.0 — [agents](https://github.com/CarterLagasse/catanatron-agents/tree/main/agents)
- AaravG42/catan-bot: `value_v2r1.npz`, `value_v5.npz`, `value_123.npz` (60-85 KB), GPL-3.0-or-later — [repo](https://github.com/AaravG42/catan-bot)
- OwenChen07/colonist-ai: docs mention `models/ab2_40k/net.npz`, but I found no `.npz/.pt/.onnx` file in the git tree of either branch — [repo](https://github.com/OwenChen07/colonist-ai)

### Inferences
- Without a license, catanrl-v2 code and weights are all-rights-reserved by default; ask the author (reachable via the Catanatron Discord / GitHub) before reusing them in anything distributed.
- `.pt` files are pickle-based; if ever loaded use `torch.load(weights_only=True)` or convert in isolation. `.npz` (with `allow_pickle=False`) and JSON are safer. Nothing was downloaded or loaded in this research.

### Gaps
- I did not inspect the contents of any weight file or release archive.
- Hugging Face was not searched (other researchers may cover it).

## Are there forks or third-party projects that clearly beat the value bot or AlphaBeta (especially 1v1), and is there 1v1-to-15 work?

### Takeaway
Yes, many, mostly from Oct-Dec 2026. Several report far above our 65% bar, including three lines of work in 1v1 to 15 VP: mcrco's catanrl / catanrl-v2 (89.7% and about 95% vs F, no trading), PeterLP123's catanatron-1v1 (97% vs F, Colonist-style rules) and OwenChen07's colonist-ai (91% vs AlphaBeta, Colonist rules, weights not found). None is verified by us.

### Cited Findings

#### A. mcrco/catanrl (v1) — 1v1, 15 VP, closest rules match
- Approach: 0.5M-parameter graph network (port of Canopy Nexus-v3), DAgger imitation of F, then self-play PPO (about 74M env steps), optional PUCT MCTS. Rules: BASE, 2 players, 15 VP, discard limit 9, official-spiral numbers, no player trades, truncate at 1000 turns — [report](https://github.com/mcrco/catanrl/blob/main/report/report.typ)
- Reported vs F: raw policy 89.58% (10,000 games, sees hidden cards); raw belief-averaged 89.65% (2,000, fair); MCTS 256 determinized 90.5% (1,000, fair); MCTS 1024 on true game 92.7% (1,000, not fair). Seat-balanced, Wilson CIs — [report](https://github.com/mcrco/catanrl/blob/main/report/report.typ)
- "Hidden information is worth under a point" (in 1v1 only the opponent's dev cards are hidden; exact belief) — same [report](https://github.com/mcrco/catanrl/blob/main/report/report.typ)
- Scale/speed: trained on one RTX 2070 SUPER 8 GB + 31 GB host; 1,000 games raw take 13-16 s (batched native engine); MCTS 64/256/1024: 8-11 min / 40-45 min / 6.8 h per 1,000 games; graph backbone forward about 6 ms for batches up to about 32 rows (about 2 ms with captured CUDA graphs); search uses about 39 MB per 256-sim tree — [report](https://github.com/mcrco/catanrl/blob/main/report/report.typ)
- Language Python + C++20 engine; needs uv, Python 3.11+, C++ compiler; PyTorch. Weights not published; no license. Last push 2026-10-10 — [repo](https://github.com/mcrco/catanrl)

#### B. mcrco/catanrl-v2 — successor, 1v1 15 VP (config `base-2p`: 15 VP, discard 9, BASE)
- Rules config — [base-2p.yaml](https://github.com/mcrco/catanrl-v2/blob/main/configs/games/base-2p.yaml)
- `puffer-graph2` graph-s net (541,540 params), pure self-play PPO from scratch; vs F on held-out boards, 5,000 games each: `public` net raw 94.96% (fair: in 1v1 the resource hands are public knowledge); `full` net belief-averaged over 16 worlds 95.06% (fair); `full` raw 95.16% (sees F's dev cards). Public net training: 7.95 h at 17.8k steps/s — [recipe section](https://github.com/mcrco/catanrl-v2/blob/main/report/sections/recipe.typ)
- `ppo-2p-fr3/full@e4350` (trained with friendly robber): 96.52% (95.98-96.99) vs F, 5,000 games; 55.80% vs the e3350 net — [deploy section](https://github.com/mcrco/catanrl-v2/blob/main/report/sections/deploy.typ)
- Search: on the 95% net, oracle MCTS (64: 94.8%, 256: 95.2%) added nothing vs F; "against F this policy is at its ceiling" — [search section](https://github.com/mcrco/catanrl-v2/blob/main/report/sections/search.typ). Head to head, newer search nets keep improving: 1024-sim search of `az-2p-kata@e1800` scored 62.95% vs the fair raw fr3 bot (2,000 games) — [az section](https://github.com/mcrco/catanrl-v2/blob/main/report/sections/az.typ)
- vs released Canopy (their rules): their 2048-sim search 67%-33% (1,000 games); raw net 69.5% — [canopy section](https://github.com/mcrco/catanrl-v2/blob/main/report/sections/canopy.typ)
- Information modes: `POLICY` at `public` level, `MCTS` with `dets>=1`, `BELIEF` are fair; native engine in lockstep parity with Catanatron — [README](https://github.com/mcrco/catanrl-v2#readme)
- Python pinned to 3.11, PyTorch (CUDA cu130/cu126 extras, CPU possible), compiled C++ engine; very active (pushed 2026-12-03) — [pyproject](https://github.com/mcrco/catanrl-v2/blob/main/pyproject.toml), [repo](https://github.com/mcrco/catanrl-v2)
- The published full-level nets (e3350, e4350) are in releases; I did not see the `public`-level 94.96% net among release assets — [releases](https://github.com/mcrco/catanrl-v2/releases)

#### C. PeterLP123/catanatron-1v1 — 1v1, 15 VP, Colonist-style
- Rules: 2 players, 15 VP, BASE, official spiral, balanced dice, friendly robber (visible VP), discard limit 9 — [RULES.md](https://github.com/PeterLP123/catanatron-1v1/blob/main/docs/RULES.md)
- Best bot `RN` v2: Rust planner (beam search) + 132-feature NNUE-style 5-model ensembles (opening + midgame) + SPSA-tuned leaf. Reported 97.3% vs F (292/300), 20/20 vs AB:2 and vs MCTS(200), 8.55 ms/decision; `RN` v1: 97.0% vs F (291/300), 1.31 ms/decision. Stated hidden-information-safe (no opponent hand, dev cards, hidden VP, discard identities, deck order) — [README](https://github.com/PeterLP123/catanatron-1v1#readme), [RESULTS_LOG.md](https://github.com/PeterLP123/catanatron-1v1/blob/main/docs/RESULTS_LOG.md)
- Other rows: heuristic planner `P` V2 (Python beam) 92.0% vs F (46/50), 6.06 ms; pure PPO MLP 72.0% (144/200), 0.22 ms; RN v2 vs RN v1 54.52% over 4,000 games (Rust engine) — [README](https://github.com/PeterLP123/catanatron-1v1#readme)
- The repo's log documents earlier hidden-information leaks found by audit and invalidated runs (2026-08-31) — [RESULTS_LOG.md](https://github.com/PeterLP123/catanatron-1v1/blob/main/docs/RESULTS_LOG.md)
- GPL-3.0; Python + Rust (`catan_rs`); weights as JSON; 1 star; pushed 2026-12-01 — [repo](https://github.com/PeterLP123/catanatron-1v1)

#### D. OwenChen07/colonist-ai — 1v1 Colonist rules (15 VP, friendly robber, balanced dice, discard 9)
- AlphaZero-style policy+value net trained from 40,000 AlphaBeta-vs-AlphaBeta games, then self-play with MCTS; numpy inference. Reported vs AlphaBeta (200 games): 73.5% +/- 6.1 at 200 sims, 83.0% +/- 5.6 at 800 sims; self-play round 1 78.8% +/- 4.3 at 100 sims; before the 2026-10-09 switch to a graph net, "AlphaBeta benchmark 91.0%". The plan notes 55 ms per move for AlphaBeta on its cloud container, so equal thinking time is about 70 sims; live play at 800 sims takes about 1-6 s per move on a shared machine. Never trades with the opponent — [HANDOFF.md](https://github.com/OwenChen07/colonist-ai/blob/main-9mnmbh/HANDOFF.md), [PLAN.md](https://github.com/OwenChen07/colonist-ai/blob/main/PLAN.md)
- Information: opponent resources deduced from log; unplayed dev cards resampled per search — [PLAN.md](https://github.com/OwenChen07/colonist-ai/blob/main/PLAN.md)
- GPL-3.0; developed on macOS and Linux VMs; pushed 2026-10-29; weights not found in git — [repo](https://github.com/OwenChen07/colonist-ai)
- Its handoff also describes bots playing ranked colonist.io games, contrary to its plan's "never ranked" rule — [HANDOFF.md](https://github.com/OwenChen07/colonist-ai/blob/main-9mnmbh/HANDOFF.md), [PLAN.md](https://github.com/OwenChen07/colonist-ai/blob/main/PLAN.md)

#### E. Hackathon bots (IIT Bombay x Hyde, Oct 2026) — 1v1, 10 VP, no player trades
- Kit: two-player, 10 VP, opponent dev cards redrawn for the agent, per-game CPU cap 300 ms + 12.5 ms/decision (max 1.5 s) — [winner README](https://github.com/divyaanshNarkhede/catan-agent-makenomistakes#readme), [evaluate.py in Team Blanc's copy](https://github.com/AaravG42/catan-bot/blob/main/catan_kit/evaluate.py), [starter kit](https://github.com/ani-hyde/catan-agent-hackathon)
- MakeNoMistakes (1st): 1-ply with exact chance enumeration + ensemble of two learned win-probability models + opening lookahead. 84.3% +/- 2.2 vs F, 72.8% +/- 2.8 vs hidden organiser bot, 1,000 games each, about 128 ms CPU per game; later v8 87.0% on 300 games. No license file; pushed 2026-12-01 — [repo](https://github.com/divyaanshNarkhede/catan-agent-makenomistakes)
- Team Blanc (2nd): hand evaluation + same-turn beam search + two 64-32 MLPs + setup rollouts, numpy, one CPU core. 83.5% +/- 3.0 vs F (600 games, official clock), 85.7% +/- 2.2 (1,000, leaderboard). Ablation: hand evaluation 1-ply alone 71.8% +/- 2.0; learned-only lines 39.1% (v1) to 79.8% (v12). Includes a C engine (move-parity on 100,000 games, about 200x faster per move, 25,900 random games/s/core). Engine pinned to catanatron `d3f4ad05`. GPL-3.0-or-later; pushed 2026-11-19 — [repo](https://github.com/AaravG42/catan-bot), [agent README](https://github.com/AaravG42/catan-bot/blob/main/agent/README.md)
- Findings reported by Team Blanc: more data/bigger nets stopped helping early (29M positions no better than 12M); lower log-loss did not mean stronger play — [README](https://github.com/AaravG42/catan-bot#readme)
- Sai-durga-5 (7th): hand evaluation in VP units, 1-ply with expectation + targeted follow-ups, 77.6% +/- 2.6 vs F and 61.3% +/- 3.0 vs O (1,000 games each), about 113 ms CPU per game. Two-ply search and a logistic-regression eval (320k positions) did not beat the hand eval. GPL-3.0; pushed 2026-11-04 — [repo](https://github.com/Sai-durga-5/Catan-Strategy-Bot)
- Rutvik-294/catan-agent: 1-ply PIMC (K sampled worlds scored with Catanatron's value function). No win rate found in README; no license — [repo](https://github.com/Rutvik-294/catan-agent)

#### F. PR #407 "tactical player" (23zqu) — 1v1, 10 VP, discard 7, normal robber, random dice (our rules except VP target)
- Frozen heuristic policy with weights tuned for 3-player: 75.1% vs ValueFunction (751/1,000, 500 paired boards, CI 72.4-77.7%); 72.1% vs AlphaBeta(2) (721/1,000, CI 69.3-74.9%); initial run 96/128 — [PR #407](https://github.com/bcollazo/catanatron/pull/407), [README](https://github.com/23zqu/catanatron/blob/4cea6a5d9e076b608f17b3124a10f8a8f5005bed/examples/tactical_player/README.md)
- Files: `agent.py` (about 20 KB Python), `weights-3p-tactical.json` (422 bytes), runners and per-game records; open, unmerged, no review; fork of a GPL-3.0 repo — [PR #407](https://github.com/bcollazo/catanatron/pull/407)
- Note: its AlphaBeta opponent is stock `ecf9311`, i.e. with the #408 bug — [README](https://github.com/23zqu/catanatron/blob/4cea6a5d9e076b608f17b3124a10f8a8f5005bed/examples/tactical_player/README.md)

#### G. CarterLagasse/catanatron-agents — 1v1, BASE, 10 VP (env default)
- JAX graph actor-critic (48 hidden, 3 message rounds), PPO + PSRO. GPU PSRO greedy: 74.6% (73.2-75.9) vs F (4,000), 76.6% vs AB:2 (1,000). GPU PPO 69.5% vs F; CPU PPO about 59.7%. Trained on RTX 4050 Laptop 6 GB: 200M PPO steps about 1.6 h + PSRO about 1.3 h. Native Windows JAX is CPU-only (GPU needs WSL2). Observations hide opponent info. Fork changes six rules vs upstream; site agents in `agents/` were trained under the old rules — [RESULTS.md](https://github.com/CarterLagasse/catanatron-agents/blob/main/catanatron/catanatron/jax_rl/RESULTS.md), [jax_rl README](https://github.com/CarterLagasse/catanatron-agents/blob/main/catanatron/catanatron/jax_rl/README.md), [env.py](https://github.com/CarterLagasse/catanatron-agents/blob/main/catanatron/catanatron/jax_rl/env.py), [root README](https://github.com/CarterLagasse/catanatron-agents#readme)
- GPL-3.0; pushed 2026-11-06. Speed per decision not found.

#### H. Weaker or not applicable
- nauqs/rl-catan (Rust + Python, 10 VP, 1v1, 40-500 games per entry): best graph transformer + depth-3 policy-pruned search about 48% vs AB:2; BC of F 43% vs F; learned value functions failed as search leaves; license "NOASSERTION"; pushed 2026-10-25 — [repo](https://github.com/nauqs/rl-catan)
- midori11111111/catan-challenger-research: 4-player; 83.8% vs ValueFunction and 76.8% vs AB:2 (two of their bots vs two external, 600 games each, 50% neutral); GPL-3.0 — [repo](https://github.com/midori11111111/catan-challenger-research)
- JZhou26/CatanBot1v1: 15 VP, AlphaBeta with re-weighted value (ore/wheat/sheep 1.5x), 56% vs AB:2 over 100 games (not significant); no license — [repo](https://github.com/JZhou26/CatanBot1v1)
- Pablo1337PL/catanatron-bobcat-fork (branch `bobcat-fixes`, 14 commits ahead): UI, balanced dice, rule fixes; no stronger bot claim seen in commit titles — [repo](https://github.com/Pablo1337PL/catanatron-bobcat-fork/tree/bobcat-fixes)
- mcrco/catanatron (fork used by catanrl): faster copy, temporal features, fixes — [repo](https://github.com/mcrco/catanatron). scripts-and-tables/catan-arena: bench harness and longest-road fixes — [repo](https://github.com/scripts-and-tables/catan-arena). m561247/catanatron_alphazero: 3 upload commits, 45 behind, 2024; no strength claim seen — [repo](https://github.com/m561247/catanatron_alphazero). charlestang06/colonist-rl: training framework, no strength figure seen — [repo](https://github.com/charlestang06/colonist-rl). Nathan-Roll1/catanatron_c: C engine, no license — [repo](https://github.com/Nathan-Roll1/catanatron_c)

### Inferences
- Candidates most worth testing for our need: (1) PR #407 tactical player or Team Blanc's agent as a cheap CPU heuristic baseline; (2) PeterLP123 RN v1/v2 (fast, 15 VP, GPL, JSON weights, Rust close to our stack); (3) catanrl-v2 graph net (strongest evidence, 5,000-game rows, but no license, PyTorch, 15 VP/discard 9).
- Even the 1-ply hand-evaluation bots reaching 72-78% vs F suggests F is a weak baseline in 1v1 and that 65% is achievable without deep learning, though those figures are at 10 VP.
- PeterLP123's headline rows are small (n=300 vs F, n=20 vs AB), under balanced dice/friendly robber, from a fast-moving single-author agent-assisted repo; treat with more caution until reproduced in our harness (400+ paired games, our rules).
- Results at 10 VP probably transfer in direction to 15 VP, but this is not measured; longer games usually let the stronger player's edge show more, while opening-specific tuning may change.
- Heavily tuned hackathon bots may exploit F specifically (MakeNoMistakes removed an "F detector" lookahead from the final version; check that no opponent-specific code remains).
- Rollout fitness: raw single-forward nets and 1-ply bots are the only options near value-bot cost; MCTS variants are for decision-making, not for thousands of playouts.

### Gaps
- No third-party result was reproduced; no external code was executed.
- Single-CPU per-decision latency for the catanrl graph nets on a Ryzen 7 3700X / RTX 3060 Ti is not reported. The 13-16 s per 1,000 games figure is batched on another machine.
- Windows 11 buildability not confirmed for any (catanrl-v2 CUDA kernels/PufferLib and midori's runner point to Linux/WSL; midori's explicitly does not support native Windows).
- PR #407 and CarterLagasse speed per decision: not found.
- None of the 1v1-to-15 projects reports a result under exactly our rules (15 VP, discard 7, normal robber, random dice).
- I did not read most of the 159 forks or non-default branches; GitHub search was keyword-based. The Catanatron Discord (where more bots are likely discussed) was not accessed (needs an account).
- Non-Catanatron projects (Eli6th/catan-rl, carla, JSettlers papers) were outside this scope.

## What does the author say about the ceiling, and about AlphaBeta variants (deeper search, pruning, expectimax)?

### Takeaway
The author considers the bots strong but not superhuman, reports that depth 3 played worse than depth 2 in Python, and sees speed (Rust) and ML at scale as the way forward; a later Rust study found diminishing returns beyond depth 3-4.

### Cited Findings
- "This bot plays pretty well, but is definitely not superhuman and seems to suffer a lack of long-term planning (e.g. it plays monopolies promptly)." Alpha-beta takes the expected value of chance children; "increasing the search to 3-layers deep made the bot play worse than when searching 2-layers deep. I think its either a bug in the implementation or ... high-risk-high-reward plays" — [BLOG_POST.md](https://github.com/bcollazo/catanatron/blob/main/docs/BLOG_POST.md) (written before the #408 regression)
- MCTS with random playouts is not a way to superhuman play (cites a paper where 10,000 simulations were still easily beaten) — [BLOG_POST.md](https://github.com/bcollazo/catanatron/blob/main/docs/BLOG_POST.md)
- ML: he "has given up" for scope reasons but still sees possibility in self-play RL (AlphaZero/MuZero) — [BLOG_POST.md](https://github.com/bcollazo/catanatron/blob/main/docs/BLOG_POST.md)
- 2024-07: "even in the 'simpler version' of the game without trade offers we haven't achieved superhuman play in my opinion" — [discussion #255](https://github.com/bcollazo/catanatron/discussions/255)
- Recommended improvement path: subclass AlphaBetaPlayer, tune weights, add features — [docs](https://docs.catanatron.com/advanced/making-catanatron-stronger)
- Source comment: "More than 3 levels seems to take much longer, it would be interesting to see this with prunning." — [minimax.py](https://github.com/bcollazo/catanatron/blob/main/catanatron/catanatron/players/minimax.py)
- Early log: greedy playouts beat MCTS at equal budget; ValueFunction 2.0 beats Greedy(25) and MCTS(100); AlphaBeta(2) beats it — [RESULTS_LOG.md](https://github.com/bcollazo/catanatron/blob/main/docs/RESULTS_LOG.md)
- PR #288 (author, Rust rewrite, 2024): at least 20x faster; wants to see MCTS with far more rollouts and deeper expectiminimax; ML "will need scale" — [PR #288](https://github.com/bcollazo/catanatron/pull/288)
- PR #387 (open, 2026-09): matched 100 ms alpha-beta reaches depth 7 in Rust vs 2 in Python (VP evaluator); at 20 ms budget, 3,206 four-player games: depth 1 1.5%, 2 22.5%, 3 37.1%, 4 38.9% in one field; depths 3-6 not significantly different (806 games) — [PR #387](https://github.com/bcollazo/catanatron/pull/387), `rust/ALPHABETA_DEPTH_RESULTS.md` on that branch. PR #390 rebases it with determinization for hidden information — [PR #390](https://github.com/bcollazo/catanatron/pull/390)
- Third-party evidence on search: nauqs, depth-3 policy-pruned search lifts win rates 1.5-2.5x over raw policy — [rl-catan](https://github.com/nauqs/rl-catan); catanrl v1, MCTS adds +0.7/+2.1/+3.5 points at 64/256/1024 sims — [report](https://github.com/mcrco/catanrl/blob/main/report/report.typ); Sai-durga, two-ply did not help a good hand eval — [repo](https://github.com/Sai-durga-5/Catan-Strategy-Bot); PeterLP123, a variant with one opponent turn of lookahead won only 44/100 against the version without — [RESULTS_LOG.md](https://github.com/PeterLP123/catanatron-1v1/blob/main/docs/RESULTS_LOG.md)

### How the bots could be strengthened (summary of evidence)
- Fix chance nodes (PR #408) — [link](https://github.com/bcollazo/catanatron/pull/408)
- Better hand evaluation with tactical terms, same-turn beam search, exact chance enumeration, opening lookahead (Team Blanc ablation 71.8 to 85.7% vs F) — [link](https://github.com/AaravG42/catan-bot)
- Learned win-probability correction added to a heuristic; dedicated setup model (MakeNoMistakes v1 to v2: 0.640 to 0.763) — [link](https://github.com/divyaanshNarkhede/catan-agent-makenomistakes)
- Graph networks + DAgger from F + self-play PPO on a native engine (about 90-95% vs F) — [link](https://github.com/mcrco/catanrl)

### Inferences
- The "ceiling" of depth/weight tweaks to upstream AlphaBeta looks low compared with what evaluation redesign and learned nets reportedly achieve.
- For training our own: the strongest recipes needed a fast native engine (we already have a Rust port) and a few to about 8 hours on a consumer GPU (RTX 2070S / 4050 class), which suggests an RTX 3060 Ti is adequate; 16 GB RAM is half of catanrl's 31 GB host.

### Gaps
- No recent (2025-2026) explicit author statement on a strength ceiling was found beyond the above.
- Contender-weight strength against base is not documented upstream (our own: 47.8% +/- 4.9 vs F).

## Last activity dates and integration effort

### Takeaway
Upstream main has been quiet since September 2026 (PRs still arriving, last 2026-12-02); third-party work is very active. Easiest integrations are Python `Player` bots on the same commit; the neural options need an adapter or a Rust/numpy port for fast rollouts.

### Cited Findings and effort estimates (effort = our inference)
| Candidate | Last activity | License | Language | Rules vs ours | Effort (inference) |
|---|---|---|---|---|---|
| [upstream AB with #408 fix](https://github.com/bcollazo/catanatron/pull/408) | 2026-12-02 | GPL-3.0 | Python | same | hours |
| [PR #407 tactical](https://github.com/bcollazo/catanatron/pull/407) | 2026-11-27 | GPL repo fork | Python + JSON | 10 VP; else same; pinned `ecf9311` = ours | hours to measure; days to port to Rust |
| [Team Blanc](https://github.com/AaravG42/catan-bot) | 2026-11-19 | GPL-3.0+ | Python/numpy (+C engine) | 10 VP; pinned `d3f4ad05` (before #380, #386) | 1-3 days (obs/sample_world adapter; shipped clock logic) |
| [MakeNoMistakes](https://github.com/divyaanshNarkhede/catan-agent-makenomistakes) | 2026-12-01 | none | Python | 10 VP, patched engine | 1-3 days; permission needed |
| [PeterLP123 RN](https://github.com/PeterLP123/catanatron-1v1) | 2026-12-01 | GPL-3.0 | Rust + Python, JSON weights | 15 VP, but balanced dice, friendly robber, discard 9 | 3-7 days (build `catan_rs`, state/action mapping to our fork); retuning may be needed under our rules |
| [catanrl-v2](https://github.com/mcrco/catanrl-v2) | 2026-12-03 | none | Python 3.11 + C++ + PyTorch | 15 VP, discard 9 | several days to 2 weeks; large PyTorch/CUDA install; likely WSL2; permission needed |
| [catanrl v1](https://github.com/mcrco/catanrl) | 2026-10-10 | none | Python + C++ | 15 VP, discard 9 | weights unpublished: retrain only |
| [CarterLagasse JAX](https://github.com/CarterLagasse/catanatron-agents) | 2026-11-06 | GPL-3.0 | JAX, npz | 10 VP, rule fixes | 2-5 days; CPU JAX on Windows, or reimplement small net in numpy/Rust |
| [colonist-ai](https://github.com/OwenChen07/colonist-ai) | 2026-10-29 | GPL-3.0 | Python/numpy | 15 VP Colonist rules | weights unavailable in git: retrain |

- Upstream's new bot interface (#386) allows bots in any language through a stdio protocol (`--bot NAME=exec:...`), with opponent hands redacted to counts in `client_view()` — [PR #386](https://github.com/bcollazo/catanatron/pull/386), [PR #390](https://github.com/bcollazo/catanatron/pull/390)

### Inferences
- GPL-3.0 candidates are compatible with our GPL-3.0 engine dependency; distributing a combined work keeps GPL obligations.
- First practical step: run PR #407 and Team Blanc style agents plus fixed AlphaBeta in our own paired 400-game harness at 15 VP; they need no PyTorch. If a neural option is wanted, either ask mcrco for permission to use catanrl-v2 weights or train our own with the published recipe (DAgger/self-play PPO, small graph net).
- All trained nets assume specific rules (discard limit especially, since 15 VP / discard 9 differs from our default 7); games imported from sources with other settings should be checked.

### Gaps
- Effort estimates are unverified judgments; nothing was built or run.
- Which discard limit / robber / dice rules the user's reviewed real games use was not determined (only that `review/botmatch.py` sets just `vps_to_win=15`).
