# Human Catan game datasets and Colonist.io community knowledge (researched 2026-12-03)

Note on method: pages were read through a fetch tool that summarises them with a small model; quoted wording (especially of the Colonist terms) should be checked on the live page before anyone relies on it legally. Items marked "(search snippet only)" were seen in search results but the page itself could not be opened.

## Which datasets exist: size, source, players, VP target, detail, format, license, availability?

### Takeaway
Public human Catan data is very small or legally/practically compromised: the STAC/JSettlers research corpus is tens of 4-player games (non-commercial license), and the one large Colonist dump (43,947 four-player games) appears to be offline. No large, clearly licensed, downloadable set of full human action logs was found.

### Cited Findings

**STAC corpus (Edinburgh/IRIT, modified JSettlers, human players)**
- Released corpus: 45 games, segmented into discourse units; two versions ("linguistic-only" and "situated"); annotations are dialogue acts, resources, anaphora and discourse relations. Formats: Glozz XML, CSV tables, JSON. Direct zip links on the page (e.g. stac-situated-2018-05-04.zip, stac_jsons.zip). License CC BY-NC-SA 4.0. The page did not say whether full game states/actions are included. — [STAC corpus page](https://www.irit.fr/STAC/corpus.html)
- The STACSettlers repository (GPL-3.0) includes `human.sql`, described as a dump of the database with the gameplay from the human corpus (excluding chat negotiations), for PostgreSQL. Number of games and a separate license for the dump are not stated; the README says log files are released by the STAC project. — [ruflab/StacSettlers](https://github.com/ruflab/StacSettlers)

**Dobre & Lascarides human data**
- "POMCP with Human Preferences in Settlers of Catan" (AIIDE 2018; PDF read in full): the human corpus is **60 games** of "mixed play" (cites Afantenos et al. 2012, the STAC corpus), collected by an omniscient server with access to exact state. Authors call amount and quality "very low". Game studied is **4-player**. — [AIIDE paper PDF](https://cdn.aaai.org/ojs/13014/13014-52-16531-1-2-20201228.pdf)
- Method/result: only action-*type* frequencies (maximum likelihood, conditioned on which types are legal) were mined and used as priors in POMCP. Reported 4-player win rates against 3 Stac heuristic agents (25% = parity, 2000 games per evaluation, 10k iterations): uninformed POMCP 33.45%, POMCP with a supervised neural policy trained on the same data 34.89%, POMCP-TS 40.56%, POMCP-TS-CR (human type priors in tree and rollouts) 40.70%. At 40k iterations: 47.94% uninformed vs 53.65% TS-CR. — [AIIDE paper PDF](https://cdn.aaai.org/ojs/13014/13014-52-16531-1-2-20201228.pdf)
- Earlier related work: Dobre & Lascarides 2015 "Online learning and mining human play in complex games" (IEEE CIG) combines MCTS with a human corpus; Guhe & Lascarides 2014 compares JSettlers agent modifications with a human corpus. (search snippet only) — [Guhe & Lascarides page](https://homepages.inf.ed.ac.uk/alex/pubs/cig2014_gs.html), [AIIDE record](https://ojs.aaai.org/index.php/AIIDE/article/view/13014)

**"Catan-data" Colonist dump (largest found)**
- A third-party project lists it as "MR. MUCHO BUCHO Game Data (2025)": **43,947 anonymized 4-player Colonist.io games**, "research and educational use only", no license identifier, URL github.com/Catan-data/dataset, and **offline as of 2026-11-25** according to that project's roadmap. — [eyalturgal/catan-strategizer](https://github.com/eyalturgal/catan-strategizer)
- Verified today: github.com/Catan-data/dataset returns HTTP 404 and the Catan-data organisation shows no public repositories. — [Catan-data org](https://github.com/Catan-data)
- (search snippet only, from a third-party GitHub mirror that failed to load) one JSON file per game, about 6.9 GB uncompressed, usernames/user IDs/country codes removed, colours and game events kept, for research and educational purposes only. — [mirror URL in search results](https://gh.r-mj.com/Catan-data/dataset)

**Catan Trainer placement data (aggregates only)**
- 431 four-player Colonist.io games (+1,667 practice boards), only aggregate statistics on first-settlement ranks and opening mistakes; never individual games. JSON, **CC BY 4.0**, public on GitHub, generated 2026-11-05, refreshed weekly. Collected from users of a browser extension (self-selected; users won 42.1%). VP target not stated. — [dglass211/catan-placement-data](https://github.com/dglass211/catan-placement-data)

**Kaggle**
- "My Settlers of Catan Games" (user Lumin): described by a 2023 analysis as only 50 observations, one player always the same; per-game outcome/summary columns (points, trade gains/losses, dice), not action logs. (search snippet only; the Kaggle page returned no content) — [Kaggle page](https://www.kaggle.com/datasets/lumins/settlers-of-catan-games), [analysis](https://vbfelix.github.io/posts/0005-settlers-of-catan)
- A 50-game Kaggle Catan dataset is described elsewhere as CC BY-NC-SA 4.0. — [catan-strategizer](https://github.com/eyalturgal/catan-strategizer)

**Hugging Face** (dataset search for "catan" via the public API: no human game logs seen) — [HF search](https://huggingface.co/api/datasets?search=catan)
- VVantim/catan-sft-data: about 2,668 rows, 4-player, LLM-generated (GPT-4o, Claude, Gemini, DeepSeek), no license stated. — [dataset](https://huggingface.co/datasets/VVantim/catan-sft-data)
- g8967/catan-sft-dataset: 1,000 rows, 2-player text prompts with a **7 VP** goal and per-row reward, origin not stated (looks machine-generated), no license. — [dataset](https://huggingface.co/datasets/g8967/catan-sft-dataset)
- nithinmanoj10/CatanSynth-* (50K, MIT): synthetic board images for computer vision, not games. dewiri/catan-rulebot also listed without description (not opened). — [HF search](https://huggingface.co/api/datasets?search=catan)

**Do-it-yourself capture tools (export of own games)**
- ColonyHistorian: browser extension that saves each finished game as `historian-<game-id>.json`, plus a replay viewer; no license shown; no data bundled; current compatibility not verifiable. — [lemeryfertitta/ColonyHistorian](https://github.com/lemeryfertitta/ColonyHistorian), [Chrome Web Store](https://chromewebstore.google.com/detail/colony-historian/olhlbckekdlekoaifaoboooalbeboefj)
- sansitilli/colonist_simulation: a logged-in player manually opens a replay and its `data-from-game-id` API address and saves the JSON; bundles one anonymized replay; README says Colonist's ToS are the authority on republishing replay data; no license shown. — [repo](https://github.com/sansitilli/colonist_simulation)
- Also surfaced but not opened: [mksmkss/Colonist-Log-Saver](https://github.com/mksmkss/Colonist-Log-Saver), [Catanalyst extension](https://chromewebstore.google.com/detail/catanalyst/eiimgbnpjibecodemjpoffochenailgh).

**Colonist's own scale**
- Colonist's 2024 summary reportedly cites over 3,000,000 monthly Catan matches, with no public data release mentioned. (search snippet only) — [Colonist 2024 summary](https://blog.colonist.io/colonist-io-2024-summary/)

### Inferences
- For training a value network, the STAC/Dobre data (45-60 four-player games, 10 VP style research setting) is far too small and mismatched; at most useful for sanity checks or coarse action-type priors. Dobre's result suggests small human data can help as a prior, but that was against weak heuristic baselines in 4-player.
- The Catan-data dump, even if recovered from a mirror, has unclear provenance/rights, is 4-player, and likely conflicts with Colonist's terms (see below). It should not be treated as a safe training source.
- Self-play generation (engine-made data) is the realistic main source for 1v1 15 VP training.

### Gaps
- Number of games and exact contents of `human.sql`; whether STAC "situated" files allow full state reconstruction (nothing downloaded).
- Original Catan-data README, license, VP target, collection method and reason for removal: unverified.
- The Dobre PhD thesis (2018) and 2015 CIG paper were not read (one core.ac.uk PDF returned 403).
- Reddit and Discord: no relevant threads or data releases surfaced; Discord cannot be read without an account.

## Are there any 1v1 datasets, especially to 15 VP?

### Takeaway
No public human 1v1 15 VP game dataset was found. What exists is aggregate statistics (Colonist blog, TwoSheep.io blog), private recordings, and bot-generated 1v1 data pipelines.

### Cited Findings
- Colonist 1v1 guide aggregates: **33% of 1v1 games end by resignation**; average 1v1 game lasts **69 turns**; 15 VP to win; sample size and date not stated in the extraction. — [Colonist 1v1 comprehensive guide](https://blog.colonist.io/ranked-1v1-comprehensive-strategy-guide-colonist-io/)
- TwoSheep.io (a different platform; 1v1 with 15 VP, 9-card discard, friendly robber, balanced dice) analysis of its first 1v1 season, "hundreds of games" (Feb 2024): **first player wins 56%, second 44%**; having both Longest Road and Largest Army 96.7% win rate, Longest Road 57.9%, Largest Army 48.7% (as extracted); missing brick start 36%, missing wheat 49%. Author warns the sample is small; no download mentioned. — [Secrets of 1v1 Masters](https://blog.twosheep.io/2024/02/secrets-of-1v1-masters.html)
- catanatron-1v1 (fork, GPL-3.0-or-later) implements the Colonist 1v1 preset (15 VP, balanced dice, friendly robber, discard limit 9, hidden information) and generates its own bot-teacher training data (git-ignored, not published); no human data; states it does not connect to or automate Colonist. — [PeterLP123/catanatron-1v1](https://github.com/PeterLP123/catanatron-1v1)
- (search snippet only; repo returned 404 when fetched) galaxyman2424/catanbot: Catanatron-based Colonist 1v1 bot with parallel self-play that stores ColonyHistorian recordings of real games; number of recordings unknown. — [repo URL](https://github.com/galaxyman2424/catanbot)

### Inferences
- The TwoSheep first-player figure and Colonist's resignation/length figures are usable as coarse validation targets for a 1v1 simulator or bot (e.g. compare first-seat win rate and game length in self-play), with the caveats that player pools differ and resignations shorten human games.
- Validation against human decisions would have to rely on the user's own or consenting players' games, subject to Colonist's terms.

### Gaps
- No 1v1 human dataset with action logs, at any VP target, was found. Absence in this search is not proof that none exists privately (Discord, researchers, Colonist itself).
- JSettlers 1v1 data: Optimum-Catan was reported to point to JSettlers 1v1 self-play data (bot data, not human); not opened or verified. — [DrewShapiro5/Optimum-Catan](https://github.com/DrewShapiro5/Optimum-Catan)

## What do Colonist's terms say about scraping, replays and bots?

### Takeaway
Colonist's terms (last updated October 6, 2026) prohibit scraping replays/leaderboards/statistics by automated **or manual** means, non-UI access to internal APIs, harvesting data to build a separate database or product, and using any Colonist content or data to train AI models, all without written permission. Colonist is also actively banning cheat bots.

### Cited Findings
- Prohibited: "Scraping, crawling, or indexing any portion of the Service, including but not limited to user profiles, game replays, leaderboards, or game statistics, using any robot, spider, automated device, or manual process." — [Colonist Terms](https://colonist.io/terms)
- Prohibited: accessing or using "the Service's internal APIs, private endpoints, or data structures" other than through the standard user interface, unless authorized in writing. — [Colonist Terms](https://colonist.io/terms)
- Prohibited: "Collecting, harvesting, or commercializing any data, statistics, or content derived from the Service for the purpose of creating a separate database, service, or product, or for any other commercial gain without express written consent." — [Colonist Terms](https://colonist.io/terms)
- Prohibited: "Using any Content or data from the Service to train, develop, or improve any artificial intelligence (AI) models, machine learning algorithms, or automated decision-making systems without the Company's express prior written" consent/authorization. — [Colonist Terms](https://colonist.io/terms)
- By contrast, users grant Colonist a perpetual, sublicensable license over posted Content, including to license it to third parties for research and AI training; users retain ownership rights in content they submit. — [Colonist Terms](https://colonist.io/terms)
- Accounts can be terminated or suspended immediately without notice. Media featuring Colonist must attribute Colonist. The extraction found no clause specifically about automated gameplay, third-party extensions, reverse engineering or "cheating" by name. — [Colonist Terms](https://colonist.io/terms)
- Cheat bots (Colonist blog, 2026-11-20): bots played about **60,000 games between 2026-10-02 and 2026-11-15**, affecting about 16,000 real players, about 1% of games between real players; **52 bot accounts banned**, 120+ suspicious accounts reviewed; automated detection being built. — [Cheat Bots in Colonist](https://blog.colonist.io/cheat-bots-in-colonist/), [Colonist on X](https://x.com/colonistio/status/2123778446174060831)
- A third-party guide reportedly states tools that play for you or show hidden information are prohibited in ranked and cheating can lead to immediate ban. (search snippet only) — [catantrainer rating guide](https://catantrainer.com/blog/colonist-io-rating-system)

### Inferences
- Scraping colonist.io, pulling replays through the `data-from-game-id` endpoint, or training a neural value function on Colonist replays/statistics without written permission appears to be contrary to the terms, even for one's own games (the API and AI-training clauses are not limited to other people's data). This is a reading, not legal advice. Any existing workflow in the project that imports Colonist games should be checked against the internal-API clause; training should use self-play only unless Colonist grants permission.
- Using a bot to play on Colonist would risk bans; an offline review/simulation tool is a different use, but feeding it Colonist data still touches the data clauses.
- Any human data scraped after October 2026 may include some bot games.

### Gaps
- Colonist's separate "Fair Play"/community rules page was not read.
- No official statement found on personal replay export or research permission requests.
- Earlier versions of the terms (applicable when third-party dumps such as Catan-data were collected) were not checked.

## Is there data on the luck vs skill limit in 1v1 Catan (top win rates, rating spread)?

### Takeaway
No rigorous luck-versus-skill study for 1v1 was found. The best indicator is an undated Colonist 1v1 leaderboard snapshot in which the very top players win roughly 63-73% of ranked games, plus a 56% first-player advantage reported on TwoSheep.io.

### Cited Findings
- **Colonist Classic1v1 leaderboard, undated search-index snapshot** (search snippet only; direct fetch showed no table): #1 rating 2580, 68.5% wins, 464 games; #2 rating 2557, 73.1%, 193 games; #3 rating 2552, 62.9%, 313 games; #15 rating 2380, 62.9%, 175 games. One search summary mentioned a roughly 55-75% win-rate range across the top 50; the table seen was only partly populated, so treat that range as unreliable. — [Classic1v1 leaderboard](https://colonist.io/leaderboards/Classic1v1/)
- Ranked system (unofficial-looking FAQ mirror): 3-month seasons, 10 placement games, rating-matched, soft reset; average win rate 50% in 1v1 and 25% in 4-player. — [Colonist FAQ on InstantDocs](https://colonist.instantdocsbase.com/doc/how-does-the-ranked-system-work)
- Colonist has not published its rating formula; behaviour is Elo-like. Figures in that article on spread are **4-player** (Nov 2026: #1 1,849; top-100 cutoff about 1,620; top-100 win rates about 22-45%) and must not be read as 1v1. — [catantrainer rating guide](https://catantrainer.com/blog/colonist-io-rating-system)
- A top 1v1 player's self-report: 19 of 24 games won on the final day of a season; reached #1 briefly, finished 30th and 33rd on two accounts. Same guide notes balanced dice reduce luck, without quantifying. — [Colonist 1v1 comprehensive guide](https://blog.colonist.io/ranked-1v1-comprehensive-strategy-guide-colonist-io/)
- 1v1 first-mover: 56% vs 44% (TwoSheep.io, hundreds of games). — [Secrets of 1v1 Masters](https://blog.twosheep.io/2024/02/secrets-of-1v1-masters.html)
- **4-player context only:** league players cited at roughly 35-41% long-run win rates (baseline 25%) over 139 to 500+ games; opinions of "80% skill / 20% luck" are informal and disputed. — [Catan Vanguard](https://catanvanguard.substack.com/p/breaking-the-binary-mindset)

### Inferences
- Even the best ranked 1v1 players lose roughly a quarter to a third of rating-matched games; since opponents are usually somewhat weaker than the #1, this does not give a ceiling against equals, but indicates substantial outcome variance. Bot-comparison experiments therefore need hundreds to thousands of games.
- Ratings of about 2380-2580 at the top cannot be converted to bot Elo: the formula is unpublished and the scale is not comparable with bot-ladder Elo.
- Seat order should be balanced (paired games) in bot evaluation, given the reported first-player edge.

### Gaps
- Date/season of the leaderboard snapshot, full rating distribution, median rating, and player counts for 1v1.
- No study estimating the maximum achievable win rate, win probability as a function of rating gap, or luck share in 1v1 Catan.
- No Reddit-published 1v1 analysis surfaced.

## Are Colonist's own bots or community bots documented?

### Takeaway
No official documentation of Colonist's built-in bot or its strength was found. Several community 1v1 bots exist, but all published strength figures are self-reported bot-versus-bot results; none shows a verified win rate against strong humans.

### Cited Findings
- Colonist built-in bots: only user feedback found on the suggestion board (requests for difficulty levels, one user calling them "medium"; complaints about over-trading and dead-end roads, with some fixes marked done). (search snippet only) — [bot difficulty request](https://colonist.featureupvote.com/suggestions/71216/bot-difficulty-levels), [bot suggestions](https://colonist.featureupvote.com/?tag=bot)
- catanatron-1v1 self-reported results under the 1v1 15 VP preset: Run 73 Rust NNUE ensemble of 5: 97.3% (292/300) vs a locked "F" baseline, 100% vs M:200 and AB:2, Elo 2125-2145 (internal ladder); Run 72: 97.0% vs F; hand-built ColonistPlannerPlayer V2: 92.0% vs F, Elo 1924; best pure PPO: 72.0% vs F, Elo 1664. Run 73 beat Run 72 54.52% (2,181/4,000) and Planner V2 77.75% (3,110/4,000). Results before 2026-07-12 are marked provisional. Networks of 512x512 and 768x768 hidden layers are mentioned. License GPL-3.0-or-later. — [PeterLP123/catanatron-1v1](https://github.com/PeterLP123/catanatron-1v1)
- (search snippet only; site returned HTTP 530) catanbot.com: graph neural network of about 1.25M parameters, initialised from about 45,000 rule-based bot games (about 13 million positions), described as perfect-information about hands and paywalled; strength self-reported. — [catanbot.com about](http://catanbot.com/about)
- (search snippet only) rodrgds/colonist-assistant: decision engine; README says strength still being measured, benchmarks are simulator bot-vs-bot only. — [repo](https://github.com/rodrgds/colonist-assistant)
- (search snippet only) mcrco/catanrl: reports neural win rates of about 66-71% vs ValueFunction/AlphaBeta bots (which model and settings unclear) and says supervised learning from bot data was removed for performing poorly. — [mcrco/catanrl](https://github.com/mcrco/catanrl)
- Surfaced but not opened: [charlestang06/colonist-rl](https://github.com/charlestang06/colonist-rl).
- Cheat bots demonstrably play ranked-style real games on Colonist (about 60,000 games in six weeks), but Colonist's post gives no strength or win rate and the extraction found no mention of mode. — [Cheat Bots in Colonist](https://blog.colonist.io/cheat-bots-in-colonist/)

### Inferences
- catanatron-1v1 is the most directly relevant public artefact found (same engine family, same 15 VP preset, NNUE-style value net in Rust, GPL-compatible). Its claims should be reproduced independently before adoption, and its code reviewed before running.
- Its results suggest that a modest NNUE-style value network trained on self-play/teacher data can beat catanatron's alpha-beta baselines in 1v1 on consumer hardware; this is self-reported and says nothing about strength against humans.

### Gaps
- Colonist's bot algorithm, strength, and whether its 1v1 bot differs from the 4-player one: undocumented in anything found.
- Strength of any community bot against rated humans: no verified data.
- Training hardware/time for catanatron-1v1 runs was not extracted.
