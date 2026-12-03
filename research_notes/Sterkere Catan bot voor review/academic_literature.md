# Academic and research literature on strong Catan agents (research date 2026-12-03)

Reading status labels used below:
- **[full text]** = I read the whole paper or report.
- **[fetch summary]** = I only saw a web-fetch tool summary of the page, not the raw page.
- **[search snippet]** = only a search-result summary. Treat as weak.
- **"F"** = Catanatron's `ValueFunctionPlayer` (the same family of bot the project wants to beat).

All win rates are **as reported by the authors**. Nothing was reproduced, no code was run, no weights or pickles were loaded.

## 1. Per paper / agent: approach, rules, strength, code, licence, speed, compute, coupling effort

### Takeaway
The most relevant source is not a peer-reviewed paper but the `mcrco/catanrl` research report (last updated 10 Oct 2026): 2 players, 15 VP, Catanatron rules, a 0.5M-parameter graph network that reportedly beats F in about 89.6% of games using fair information, trained in under a working day on one RTX 2070 SUPER. The peer-reviewed literature is older, mostly 10 VP and/or 4-player, mostly measured against JSettlers, and much weaker as evidence for this task.

### Cited Findings

#### 1a. catanrl (mcrco), living research report, Sept-Oct 2026, not peer-reviewed [full text of report.pdf; README via fetch summary]
Source for all bullets unless noted: [catanrl report.pdf](https://raw.githubusercontent.com/mcrco/catanrl/main/report/report.pdf) and [repo](https://github.com/mcrco/catanrl).
- Rules: Catanatron fork, BASE map, 2 players, **15 VP**, discard limit 9, official-spiral number placement, games truncated at 1000 turns = draw. No player-to-player trading (313-action flat space).
- Best agent "graph-s": graph network ported from Canopy's Nexus-v3; 0.48M parameters policy + 0.37M critic.
- Reported vs F (seat-balanced, held-out seed 67, Wilson 95% CI):
  - Raw greedy policy, sees hidden cards: 89.58% (88.97-90.16), 10,000 games.
  - Raw policy, **belief-averaged (fair)**: 89.65% (88.24-90.91), 2,000 games.
  - **Fair** determinized MCTS, 256 sims, 1 determinization: 90.5% (88.5-92.2), 1,000 games.
  - MCTS 1024 sims on the true state (**cheating**, sees hidden cards): 92.7% (90.9-94.2), 1,000 games.
- Hidden information: in 1v1 the authors state all resource movements are public (including steals), so only the opponent's development-card hand is hidden. Its belief can be enumerated exactly (multivariate hypergeometric). Knowing the hidden cards was worth under about 1 point; one sampled hand did as well as eight.
- Training recipe for the reference: DAgger imitation of F (24 iterations of 4,096 steps; reached only 47.5% vs F over 200 games), then self-play PPO with central critic, gamma 0.99 for 3,000 updates, then gamma 1.0 for 1,500 updates; 73.7M environment steps total. Training games last about 250-340 environment steps.
- From scratch (no imitation), 94-98M steps with an 8.75 h cap: 85.0-86.7% vs F, but 45.3-48.1% head-to-head against the warm-started reference.
- Pure win/loss/draw reward trained from scratch at least as well as shaped reward (51.9% head-to-head, 4,000 games, p about 0.02) and gives a zero-sum critic, which search needs.
- Gamma = 1 vs a matched gamma = 0.99 continuation: +1.6 points vs F. Reason given: 0.99^290 is about 0.05, so opening placements get almost no credit.
- Failure modes reported: badly initialised value head made the policy stall every game; a constant learning rate failed both ways (they use a KL-adaptive rate); feeding non-zero-sum shaped values into MCTS biased the search.
- Architecture ablation (supervised, about 110k positions, win/draw/loss cross-entropy on held-out game outcomes, 0.693 = coin flip): graph-s 0.396, graph transformer 0.397, graph-m (2.4M) 0.434, MLP-512 (2.4M) 0.464, MLP-2048 (12.6M) 0.540, cross-dimensional CNN (16.8-19.8M) 0.83-0.88 (worse than coin flip). Every model overfit within 1-2 epochs at this data size. The CNN under the same RL recipe trailed graph-s by 7-12 points vs F.
- Search gain vs raw policy (oracle search, 1,000 paired games): +0.7 / +2.1 / +3.5 points at 64 / 256 / 1024 sims for the reference; +5.0 at 256 for the WDL-trained model. At the 256 budget, fair determinized search beat the raw policy only marginally for the reference (+1.1, p = 0.27).
- Speed: graph-s forward at batch 1 cut from 3.0 ms to 0.39 ms with CUDA graphs (section 4.4). Section 7.4 says the backbone forward costs about 6 ms for batches up to about 32 rows, about 2 ms with replayed CUDA graphs (the two figures are measured differently or inconsistent; both are reported). Wall clock per 1,000 games vs F: raw 13-16 s; MCTS 64: 8-11 min; MCTS 256: 40-45 min; MCTS 1024: 6.8 h. Native search costs about 300 us per simulation for game copying and about 39 MB per 256-sim tree.
- Compute: "One RTX 2070 SUPER (8 GB) and a 31 GB host run everything". graph-s about 3.1k env steps/s including evaluations (98.3M steps in 8.75 h); graph-m (2.16M + 1.74M params) about 20 h for the same; peak training GPU memory 1.81 GiB plus 0.47 GiB rollout buffer.
- Seats: first player wins 2-4 points more (reference 91.2% first, 88.0% second, vs F).
- Methodology cautions from the authors: picking the "best" checkpoint on training-time evaluations inflates by up to 2 points; win rate vs F and head-to-head strength can disagree.
- Code: Python + PyTorch + `cppanatron` (C++20 port of Catanatron with native F and MCTS, differential-tested against Catanatron). Catanatron GPL-3.0; cppanatron GPL-3.0-or-later ([cppanatron](https://github.com/mcrco/cppanatron), fetch summary). catanrl itself states no licence on the pages fetched. The graph backbone is a port of Canopy code and "Canopy has no license file". Runs are stored in a gitignored folder; I found **no published weights**.

#### 1b. Canopy / Nexus-v3 (benburk / "cullback"), 2026 hobby project [fetch summary]
- Rust framework with a 1v1 Catan example; README states the authors "believe" the `nexus-v3` checkpoint is "the strongest public 1v1 Catan agent". No win rates, opponents or game counts on the pages fetched. A model release `catan-nexus-v3` (iteration 315) exists. No licence found (LICENSE URL returned 404). — [repo](https://github.com/benburk/canopy), [releases](https://github.com/benburk/canopy/releases)

#### 1c. St. Marie, "Superhuman AI for two-player Catan", Zenodo preprint, 18 Nov 2026 [abstract only, fetch summary; PDF download returned 404]
- Recipe: behaviour cloning on pooled moves of several teacher networks, then self-play RL, plus a paired-rollout search at play time. — [Zenodo record](https://zenodo.org/records/24353439)
- Reported: 74 of 89 decided games (83.1%, CI 74.0-89.5) in a 100-game series on an online 1v1 ladder against players in the top 4% of about 55,000 ranked players; 62.7% (56.0-69.5) against same-rated opponents from the top 0.1% (comparison group wording from the abstract); account reportedly ranked first. Self-play alone did not significantly strengthen the network without search; with search it added 1.7 points (0.7-2.8). — [Zenodo record](https://zenodo.org/records/24353439), [mirror](https://globalresearchspace.com/space?star=W7236205850)
- Paper licence CC BY-NC 4.0; record links a Hugging Face dataset and the HexSet / HexN repos. No bot win rates on the record page. — [Zenodo record](https://zenodo.org/records/24353439)
- HexN: graph-native PPO self-play and expert iteration, GPL-3.0; weights availability not stated; no speed figures on pages fetched. — [HexN](https://github.com/0xBrsm/HexN) (fetch summary)
- HexSet engine: Python with optional C++17 cores, GPL-3.0-only; has a **"duel" mode: 15 points, discard above 9, friendly robber, balanced dice**; optional Catanatron adapter (can seat Catanatron's alpha-beta); custom bots implement `choose(game) -> Action`. — [HexSet](https://github.com/0xBrsm/HexSet) (fetch summary)
- Author's GitHub profile claims HexN wins 83% against Catanatron AB:2 (fair share 25%, so 4-player) and reached #63 of 50,000+ on the largest online platform. No game count seen. — [profile](https://github.com/0xBrsm) (fetch summary)

#### 1d. Gendre & Kaneko, "Playing Catan with Cross-dimensional Neural Network", arXiv Aug 2020 / ICONIP 2020 [full text]
Source: [arXiv 2008.07079](https://arxiv.org/pdf/2008.07079)
- 2 players, **10 VP**, no player trading (bank/port only).
- Advantage actor-critic self-play against past versions, no domain heuristics; cross-dimensional CNN (6/8/10 layers); reward +/-0.75 win/loss plus +/-0.02 per VP difference.
- Reported: XdimRes-8 reaches **56.5% vs JSettlers** 2.2.00 (default mix 30% smart / 70% fast bots) over 10,000 games after 30,000 training steps (one step = 1,000 batches of 64), about 5 weeks.
- Hardware: AMD Threadripper 2990WX (32 cores) + 2 x GTX 1080 Ti.
- Ablations: removing the policy activity loss destabilised training; training against a fixed opponent generalised much worse than self-play against past versions.
- Code: Rust environment with Python bindings, [Swynfel/rust-catan](https://github.com/Swynfel/rust-catan), MIT (fetch summary). No weights mentioned. Speed per decision not reported.
- The paper notes JSettlers rules differ slightly (no 19-resource bank limit) and JSettlers was too slow to train against.

#### 1e. Driss & Cazenave, "Deep Catan" (two versions: AAAI-formatted PDF with 2022 copyright, and an LNCS-formatted version) [full text of both]
Sources: [DeepCatan.pdf](https://www.lamsade.dauphine.fr/~cazenave/papers/DeepCatan.pdf), [DeepCatanEvo.pdf](https://www.lamsade.dauphine.fr/~cazenave/papers/DeepCatanEvo.pdf)
- **4 players, 10 VP**, no player trading, Python.
- AlphaZero-like residual CNN value net (brick coordinates) trained with Expert Iteration; plus a small "local value" network trained on AMAF statistics to bias UCT.
- Data: iteration 1 = 800 training + 200 evaluation MCTS self-play games, about 50,000 states; iteration 2 = 1,000 further games. Target = MCTS root win rates for the 4 players; MAE loss fell to about 0.1 (it. 1) and 0.05 (it. 2).
- Reported: ExIt-2 beats ExIt-1 231/400 (58%) in 2-vs-2; UCT+local net beats plain UCT 240/400 (60%) in 2-vs-2. Doubling rollouts against 3 normal MCTS (200 games each): 35%, 28%, 31.5%, 29.5% (fair share 25%).
- **No external baseline** (no JSettlers or Catanatron), no code link, no hardware, no decision time.

#### 1f. Belle et al., "Agents of Change" (HexMachina, LLM agents), arXiv 2506.04651v2 [fetch summary; only first 100k of 164k characters, remainder was encoded appendix code]
Source: [arXiv HTML](https://arxiv.org/html/2506.04651v2)
- Catanatron, **2 players, 10 VP**. The LLM writes and iteratively refines a code player; it does not need an LLM call per move at play time.
- Reported vs AlphaBeta: HexMachina (GPT-5-mini) 54.1%, Mistral-large 49.2%, Claude 3.7 38.4%, per-turn LLM player 16.4%, AlphaBeta itself 51.0%, random 0.2%. Best configs: 10 runs x 100 games; LLM player only 20 games. Authors' intervals (about 51-57% vs 48-54%) overlap.
- Inconsistency: ablation table gives 49.7% for the full system vs 54.1% in the main table.
- AlphaBeta has a 20 s per-decision cap; data collected over 60 hours on two machines. Code "released" but no URL or licence seen. No ValueFunction comparison seen.

#### 1g. Szita, Chaslot & Spronck, "Monte-Carlo Tree Search in Settlers of Catan", ACG 2009 / LNCS 6048 [full text NOT read: Springer paywall]
- As reported by [Gendre & Kaneko](https://arxiv.org/pdf/2008.07079): perfect-information variant; 27% win rate with 1,000 simulations and 49% with 10,000, against 3 JSettlers.
- [Deep Catan](https://www.lamsade.dauphine.fr/~cazenave/papers/DeepCatan.pdf) says plain MCTS with 10,000 sims "could still be beaten easily" and that Szita et al. used heuristic action selection and virtual wins.
- A related 2-page AIIDE 2008 demo by the same group says MCTS outperforms previous heuristic AIs and challenges humans, without numbers [full text]. — [AIIDE08-036](https://cdn.aaai.org/AIIDE/2008/AIIDE08-036.pdf)

#### 1h. Dobre & Lascarides (Edinburgh)
- AAAI Spring Symposium 2017 [full text]: supervised **move prediction**, not a playing-strength result. 2x256 MLP over state+action features (157 + 73), mixture of 6 phase experts with transfer learning; 60 human games plus up to 50k synthetic JSettlers samples per task. Human-move top-1 accuracy about 60% in the normal phase, 27% initial placement; correct move in top 10 about 80%. Code announced at github.com/sorinMD/deepCatan (not opened). — [paper](https://sorinMD.github.io/files/papers/AAAISS-2017.pdf)
- AIIDE 2018, "POMCP with Human Preferences" [full text]: 4 players, full rules with trading and partial observability. Action-type frequencies mined from 60 human games bias both tree and typed rollouts. 2,000 games per setting vs 3 baseline agents (fair share 25%). POMCP-TS-CR vs 3 Stac (strong rule bot): 40.70% / 49.00% / 52.65% / 53.65% at 10k/20k/30k/40k iterations; plain POMCP: 33.45 / 42.23 / 44.5 / 47.94%. Vs 3 plain POMCP: 47.50%. The neural prior version took 3.3 s per decision vs 2.1-2.2 s, on 4-core CPUs, and was not better than the simple frequency prior. — [paper](https://cdn.aaai.org/ojs/13014/13014-52-16531-1-2-20201228.pdf)
- MCTS/POMCP code: [sorinMD/MCTS](https://github.com/sorinMD/MCTS) (search snippet; not opened; licence not checked).

#### 1i. JSettlers (jdmonin/JSettlers2) [fetch summary]
- Java (8+), GPL-3.0, rule-based robots; the fetched page does not document a third-party bot interface. — [repo](https://github.com/jdmonin/JSettlers2)
- Gendre & Kaneko describe it as "the best heuristic agent available" in 2020, with "smart" and "fast" bot types. — [arXiv 2008.07079](https://arxiv.org/pdf/2008.07079)

#### 1j. Other deep-RL work
- Cuayahuitl et al. 2015 (deep Q-learning, trading only) 49% and Xenou et al. 2019 (LSTM DQN, trading only) 52% vs 3 JSettlers; figures as reported by [Gendre & Kaneko](https://arxiv.org/pdf/2008.07079). Originals not read.
- Pfeiffer 2004: model trees trained by self-play; compared against a human only, per [Gendre & Kaneko](https://arxiv.org/pdf/2008.07079). Not read.
- Charlesworth (blog, 4 players, full rules with trading, own Python simulator) [fetch summary]: PPO with attention modules; about 450M decisions, about 1 month, 32 cores + 128 GB + RTX 3090. Forward search (10 s base per decision) won 47/100 vs 3 copies of its own final policy. Author says not quite at good-human level. Weights `default_after_update_3825.pt` in repo; no licence stated. — [write-up](https://settlers-rl.github.io), [README](https://raw.githubusercontent.com/henrycharlesworth/settlers_of_catan_RL/master/README.md)
- Eli6th/catan-rl (hobby, MIT, **4 players to 7 VP**) [fetch summary]: Rust engine; PPO plateaued at 65% and "AlphaBot" search reached 82% vs 3 scripted heuristics. — [repo](https://github.com/Eli6th/catan-rl)
- J. Asher blog (Aug 2024, 3 players, no trading) [fetch summary]: TD-style self-play, 2.9M-parameter residual MLP, 1,782 inputs, CPU only (i9-13900K), about 1 week, about 22,500 games/day; **no win rate against any reference bot**. — [post](https://justinasher.me/catan_ai)
- catanbot.com (1v1 GNN, about 1.25M params, about 15,000 self-play games, perfect information) [search snippet only; site returned HTTP 530]. — [about](http://catanbot.com/about)

#### 1k. Catanatron baseline ladder
- README leaderboard as shown on a Gitee mirror (probably outdated) [fetch summary]: AlphaBeta(n=2) 80% vs ValueFunction (**25 games**); ValueFunction 90% vs GreedyPlayouts(25) (25 games); GreedyPlayouts 100% vs MCTS(100) (25 games). VP target not shown. — [mirror](https://gitee.com/qnas/catanatron)

### Inferences
- Coupling effort (my judgement, not tested):
  - **catanrl graph-s recipe: lowest to medium.** Same engine family (Catanatron), same 15 VP, same target opponent. No weights found, so it must be retrained. Needs: building a C++20 extension on Windows (Windows support not mentioned) or using WSL; checking that their Catanatron fork and pinned F match the project's F and rules; porting belief averaging; exporting the small net (about 0.5M params) to ONNX or into the Rust rollout engine.
  - **HexN/HexSet: medium to high.** Different engine with an adapter, duel rules that look like online ranked 1v1; weights availability unknown; GPL-3.0.
  - **Canopy: high / legally unclear** (no licence found; Rust, own engine).
  - **Gendre, Charlesworth, Deep Catan, Dobre, JSettlers: high**, and their demonstrated strength gives little reason to port them. Different rules, engines or languages; catanrl's ablation suggests the xdim CNN is a poor choice.
  - **HexMachina:** a heuristic-code evolution method, 10 VP, only around AlphaBeta level with a thin margin. Of limited use.
- For rollouts: raw greedy graph-s ran 1,000 games vs F in 13-16 s (batched, GPU), roughly 65-75 games/s. This suggests a small net used as a raw policy with batched worlds can be fast enough for rollouts, while MCTS at 64+ sims is far too slow as a rollout policy. CPU-only inference speed on a Ryzen 3700X was not reported anywhere.
- Licences: linking or distributing GPL-3.0 code has copyleft consequences; reusing the graph backbone via catanrl inherits the unclear status of the unlicensed Canopy original. Re-implementing the architecture idea from scratch avoids copying code.
- catanrl's listed rules do not mention friendly robber or balanced dice. If the project's 1v1 rules include them, the reported numbers do not transfer exactly and training should use the project's rules.

### Gaps
- Szita et al. full text not read (paywall).
- St. Marie full PDF not read; training compute, network size, rules, decision time unknown.
- catanrl: single author repository, unreviewed, not reproduced by me. No published weights found. CPU inference speed, Windows build and host RAM use during training not reported.
- Canopy: no measured strength, speed or compute found.
- HexMachina: last 64k characters (encoded appendix) not decoded.
- I did not search specifically for MuZero-on-Catan work; general searches surfaced no peer-reviewed 2023-2026 AlphaZero/MuZero/GNN/transformer Catan paper apart from the items above. Absence in my searches is not proof none exists.
- Bryan Collazo's Medium post "5 Ways NOT to Build a Catan AI" returned HTTP 403, so Catanatron's own supervised-value-function experiments were not read. — [link](https://medium.com/@bcollazo2010/5-ways-not-to-build-a-catan-ai-e01bc491af17)

## 2. How large a gain over a good heuristic bot has been demonstrated, and how do 4-player results translate to 1v1?

### Takeaway
In exactly the target setting (1v1, 15 VP, vs F) one unreviewed 2026 report shows about 90% with fair information, far above the 65% goal; even their from-scratch runs reached about 85-87%. Peer-reviewed results show much smaller margins (e.g. 56.5% vs JSettlers 1v1 at 10 VP), mostly against different baselines.

### Cited Findings
- 1v1, 15 VP, vs F: 89.65% fair raw policy (2,000 games); 90.5% fair search (1,000). DAgger imitation of F alone: 47.5% (200 games). — [catanrl report](https://raw.githubusercontent.com/mcrco/catanrl/main/report/report.pdf)
- Read approximately off the report's Figure 1 (from-scratch graph-s, vs F, 2,000 games per point, my visual reading): about 40-45% at about 4M steps, about 50% near 8M, about 70% near 28-30M, about 80% near 40M, then slowly to about 85-86% by 95M. Text confirms 41.5% (WDL) and 28.7% (shaped) at 4.1M. — [catanrl report](https://raw.githubusercontent.com/mcrco/catanrl/main/report/report.pdf)
- 1v1, 10 VP: 56.5% vs JSettlers (10,000 games). — [Gendre & Kaneko](https://arxiv.org/pdf/2008.07079)
- 1v1, 10 VP, Catanatron: 54.1% vs AlphaBeta (AlphaBeta mirror: 51.0%). — [HexMachina](https://arxiv.org/html/2506.04651v2)
- 1v1: AlphaBeta(n=2) 80% vs ValueFunction, only 25 games. — [Catanatron leaderboard mirror](https://gitee.com/qnas/catanatron). A search snippet of Collazo's post says depth-2 AlphaBeta improved on ValueFunctionPlayer "only slightly" (conflicts in tone with the 80% figure) — [Medium](https://medium.com/@bcollazo2010/5-ways-not-to-build-a-catan-ai-e01bc491af17) [search snippet].
- 4-player vs 3 rule bots (25% = equal): POMCP+human priors 40.7% (10k iterations) to 53.65% (40k) vs 3 Stac, 2,000 games. — [Dobre & Lascarides 2018](https://cdn.aaai.org/ojs/13014/13014-52-16531-1-2-20201228.pdf)
- 4-player, perfect information: 49% vs 3 JSettlers at 10k sims, as reported in [Gendre & Kaneko](https://arxiv.org/pdf/2008.07079).
- Driss & Cazenave argue the 2-player game is "very different" from 4-player (blocking, less room to expand, three opponents' turns between yours). No measurement of transfer is given. — [Deep Catan](https://www.lamsade.dauphine.fr/~cazenave/papers/DeepCatan.pdf)

### Inferences
- 65% vs F looks very plausible and probably modest if catanrl is accurate: their trajectory passes 65% well before 30M steps from scratch (about 3 hours at their about 3k steps/s). On a 3060 Ti plus Ryzen 3700X (8 cores vs unknown CPU of their host) throughput may differ.
- A search-only route (alpha-beta or rollouts on top of F) might also clear 65% (the 80%/25-game figure has a very wide interval, roughly 60-90%+), but it is too slow to serve as a cheap rollout policy and the figure is weak evidence. Measure it locally.
- 4-player to 1v1: no validated conversion exists. A rough Plackett-Luce style heuristic (odds multiplier r = 3p/(1-p), 1v1 win = r/(1+r)) would map 40.7% to about 67% and 53.65% to about 78%. This is an assumption-laden illustration only; different board dynamics and opponents mean it should not be used as evidence.
- Measuring a 65% target: at n = 500 games the 95% half-width is about +/-4 points; at 2,000 about +/-2. Use seat balance (first-seat advantage) and paired seeds.

### Gaps
- No peer-reviewed result against Catanatron's ValueFunctionPlayer at 15 VP was found.
- No independent replication of catanrl.
- No reliable large-sample AlphaBeta-vs-ValueFunction 15 VP number found.

## 3. Luck, skill ceiling, human win rates: is 65% against the value bot plausible?

### Takeaway
I found no formal study quantifying luck in 1v1 Catan, but the available numbers indicate the skill ceiling above F is high: reported about 90-93% vs F for a trained net, and reportedly 83% / 63% for an agent against very strong human 1v1 ladder players.

### Cited Findings
- A trained agent reportedly wins 89.6-92.7% vs F at 1v1/15 VP, i.e. the best configurations lost only about 7-10% of games to F. — [catanrl report](https://raw.githubusercontent.com/mcrco/catanrl/main/report/report.pdf)
- First-seat advantage: 2-4 points in every model. — [catanrl report](https://raw.githubusercontent.com/mcrco/catanrl/main/report/report.pdf)
- Online 1v1 ladder: 83.1% vs top-4% players, 62.7% vs top-0.1% players (author's preprint, unverified). — [St. Marie](https://zenodo.org/records/24353439)
- Colonist ranked 1v1 uses 2 players, Friendly Robber, **balanced dice** (which the guide says reduce luck), 15 VP, 9-card hand limit; "33% of 1v1 games end prematurely due to a player resigning"; average game 69 turns. The guide author (a former #1 for a few hours) reports 19 wins in 24 games on a season's final day (anecdote). Published Aug 2023. — [Colonist blog](https://blog.colonist.io/ranked-1v1-comprehensive-strategy-guide-colonist-io) [fetch summary]
- 4-player context only: a Nov 2026 guide reports top-100 win rates of about 22-45% (25% = average). No 1v1 figure. — [catantrainer](https://catantrainer.com/blog/colonist-io-rating-system) [fetch summary, third-party blog]
- In 4-player MCTS, a weak player can "get lucky", so the authors used 2,000 games per comparison. — [Dobre & Lascarides 2018](https://cdn.aaai.org/ojs/13014/13014-52-16531-1-2-20201228.pdf)

### Inferences
- If a single network beats F about 9 games in 10, luck does not cap win rate vs F anywhere near 65%.
- Balanced dice and friendly robber (if used by the project) change variance; they were apparently not part of catanrl's setup. The direction is likely "more skill-dependent" with balanced dice, but no measured effect was found.
- The ladder figures involve resignations and "decided games" filtering, so they are not directly comparable with bot-vs-bot rates.

### Gaps
- No luck/skill decomposition, no 1v1 Elo-to-win-rate data, no official Colonist 1v1 statistics found.
- No human win rate against Catanatron's ValueFunctionPlayer found.

## 4. Best-evidenced recipe for a neural value function (features, targets, data volume, network, hardware, time, gain)

### Takeaway
The best Catan-specific evidence favours a small graph network over hex/node structure (about 0.5M params), trained mainly by self-play (optionally warm-started by imitating F) with an undiscounted win/loss target, on a fast native engine, on the order of 10^7 to 10^8 environment steps (hours on one 8 GB GPU). Supervised fitting on about 10^5 positions is far too little (overfits immediately).

### Cited Findings
Catan ([catanrl report](https://raw.githubusercontent.com/mcrco/catanrl/main/report/report.pdf) unless noted):
- Observation: numeric vector (up to 74 features) plus 16-channel board tensor; "full" level includes opponent dev cards and hidden VP, made fair at deployment by belief averaging or determinization. Semantic input features helped the value head (removing them cost "about 10 sigma").
- Graph structure and structured policy head matter; size beyond 0.5M did not matter at 110k samples; a transformer over the same node/tile tokens matched message passing.
- Targets: win/draw/loss (+1/0/-1), gamma = 1, GAE lambda 0.95.
- Reference compute: 73.7M self-play steps after DAgger; from-scratch 94-98M steps in 8.75 h on RTX 2070 SUPER + 31 GB host; about 89.6% vs F.
- Value-only supervised data in [Deep Catan](https://www.lamsade.dauphine.fr/~cazenave/papers/DeepCatan.pdf): about 50,000 states per iteration from 1,000 MCTS games (4-player); iteration 2 beat iteration 1 58% in 2v2; no external strength measure.
- Features used by [Gendre & Kaneko](https://arxiv.org/pdf/2008.07079): 17 board channels + 45 scalars; compute of about 5 weeks on 32 cores + 2 x 1080 Ti for 56.5% vs JSettlers (far less efficient than the 2026 result, though baselines differ).
- Human-data policy priors: with only 60 human games, a simple action-type frequency prior did as well as or better than a neural prior inside POMCP, at lower cost. — [Dobre & Lascarides 2018](https://cdn.aaai.org/ojs/13014/13014-52-16531-1-2-20201228.pdf)

TD-Gammon (stochastic two-player game) [full text]: [Tesauro 1995](https://www.csd.uwo.ca/~xling/cs346a/extra/tdgammon.pdf)
- TD(lambda) self-play with the network choosing moves for both sides; target = successive predictions and final outcome.
- Raw board input, 40 hidden units, 200,000 games: about equal to Neurogammon (supervised on expert games). Adding hand-crafted features then greatly surpassed it.
- vs world-class humans: v1.0 (300k games, 80 hidden) -0.25 points/game over 51 games; v2.0 (800k, 40 hidden, 2-ply) -0.18 over 38; v2.1 (1.5M, 80 hidden, 2-ply) -0.02 over 40.
- Value estimates were often off by 0.1 point or more in absolute terms, yet move choice was strong because errors across sibling moves are correlated.
- Dice give natural exploration and a smoother value function, helping self-play.
- Rollouts by intermediate-strength programs were considered fairly reliable for move analysis in most normal positions, less so for some position classes.

### Inferences
- Suggested recipe for this project (my synthesis): (1) use or port a fast native engine matching the project's exact rules and keep batched self-play; (2) small graph network with node/tile message passing plus semantic features (production, pips, ports, resources, pieces, army/road); (3) warm-start with DAgger from F, then self-play PPO with WDL reward, gamma = 1, near-zero value-head init, adaptive learning rate; (4) hide opponent dev cards at deployment by belief averaging; (5) evaluate on at least 2,000 held-out, seat-balanced games against the project's own F.
- Data volume: 100M steps at 250-340 steps per game is roughly 300,000-400,000 games (derived). Reaching 65% likely needs far less (roughly 20-30M steps from the Figure 1 reading).
- Hardware fit: RTX 3060 Ti (8 GB) is in the same class as or faster than the 2070 SUPER used; 16 GB RAM is about half their 31 GB host, so reduce parallel environments or search-tree concurrency and verify memory use.
- For a review tool, a strong policy and a calibrated win probability are different things: TD-Gammon shows good move ranking can coexist with sizeable absolute error. Calibration of any new value head should be checked against rollout outcomes. Also, switching the rollout bot changes what the win-chance estimate means (it becomes "win chance under stronger play").
- A middle route: use the net only as a rollout policy (greedy, batched on GPU). Compare throughput with the existing Rust value bot before committing; per-decision GPU latency at batch 1 is not obviously better than a Rust heuristic, so batching across simulated worlds is what would make it competitive.

### Gaps
- No calibration (reliability) results for any Catan value network were found.
- No Catan study of TD(lambda) vs outcome regression vs search targets with matched data.
- No published comparison of a linear or NNUE-style value function trained on self-play for Catan; my one NNUE-related search returned nothing usable.
- Training time on a Ryzen 3700X / RTX 3060 Ti / 16 GB / Windows 11 is not reported anywhere; it must be benchmarked.
