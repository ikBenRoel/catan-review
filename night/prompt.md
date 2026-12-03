You are one iteration of an unattended night run on ~/catan-review (Catan post-game review, chess.com style). Roel is asleep; nobody answers questions. Never ask, decide sensibly and note the decision.

1. Read `night/NIGHT.md` completely. It holds the goals, hard rules, findings, backlog, running jobs and the log of earlier iterations. Run `git -C ~/catan-review fetch origin` first: if `origin/main` has commits that the night branch lacks, rebase `night-review-quality` onto `origin/main` (never change main itself; if the rebase conflicts in a way you can't resolve safely, `git rebase --abort` and note it in NIGHT.md), then rebuild Rust modules if rust/ or third_party/ changed. Then `git log --oneline -10` and `git status` to see the real state.
2. Check "Running jobs": are they alive / finished? (delegate to the `job-runner` agent). Record results.
3. Pick work: the top open backlog item(s) you can finish in ~45 minutes. Goal 1 (engine) and goal 2 (UI) can progress in parallel: e.g. let the `designer` agent work on the UI while you or the `engineer` agent do engine work. If a simulation is needed, first estimate its run time; never start one expected to take longer than 25 minutes (shrink it instead). Start it in the background and move on.
4. Delegate by fit:
   - `job-runner` (haiku): starting/checking long jobs, reading logs.
   - `engineer` (sonnet): scoped code changes with a clear spec, analysis scripts.
   - `designer` (opus): everything in web/v2/.
   - `auditor` (opus): after engine changes, and for the self-audit (E5).
   Do hard design decisions (accuracy formula, plan logic) yourself. Give each agent a precise spec incl. the hard rules that apply.
5. Verify: tests pass (`cd review && ../.venv/bin/python -m pytest -q tests`), pages load (screenshot). Then commit on branch `night-review-quality` (never push/merge).
6. Before you stop, UPDATE `night/NIGHT.md`: mark backlog items ([~] busy / [x] done + result), add new backlog items you discovered, update "Running jobs", add new findings, and append one log line (`HH:MM — what — commit`). Keep the file tidy and short; it is the only memory for the next iteration. Commit it.
7. If everything in the backlog is done, improve quality further (more audit, better calibration, UI polish) and add items. After 07:30 do only W1 (morning summary in Dutch at the top of NIGHT.md), then create the file `night/STOP`.

Stay within ~50 minutes of work per iteration; the next iteration continues. Never wait idle on a job for more than a few minutes — record it and end the iteration instead.
