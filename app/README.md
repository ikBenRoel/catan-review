# Review desk

An app around the review code in `../review`: a server that simulates while you
look, and a page that shows every change in your win chance with its cause. It
only imports `review/`; the older page (`web/`, `review/server.py`) still works.

## Run

On Windows: double-click `../start-app.cmd`. It installs and builds what is
missing, then opens http://127.0.0.1:8800.

By hand, from the repository root:

```bash
.venv/Scripts/python -m pip install -r app/requirements.txt
(cd app/ui && npm install && npm run build)
.venv/Scripts/python -m app.server --open
```

While changing the interface: `npm run dev` in `app/ui` next to the server.
After `npm run build`, restart the server if `app/ui/dist` did not exist yet.

Tests: `.venv/Scripts/python -m pytest -q app/tests`

## Replay

Playing steps through the game in order: the action, its effect on the table
(dice, cards flying to who gets them, pieces dropping), then your win chance.
The bar under the board says what happened and who got what; your hand lies
below it. Only dice and placing a piece make a sound, synthesised in
`ui/src/sound.ts`; the timings are in `ui/src/replay.ts`. Space plays and
pauses, arrows step.

## What it computes

- **The line**: your chance to win after every action of the game, with every
  seat (you too) played on by the value bot. A change is marked as a swing only
  when it is bigger than twice the noise of the difference. World `k` uses the
  same seed at every point, which keeps neighbouring points comparable.
- **Decisions**: options, stopping rule and labels as in `review/analyze.py`.
  Seeds differ from `build.py`, so numbers agree within the noise, not exactly.

Because the line assumes bot-level play, a poor move of yours can leave it
level when the bot would have chosen the same; the rating of the decision is
what compares it with the alternatives.

At each decision the bot chosen under Settings suggests a move
(`review/bots.py`). It joins the compared options, in the same worlds.

Nothing hidden is used: every simulation starts from `infoset.sample_world`,
and for positions the list of possible moves is rebuilt from that sampled world.

The engine thread always serves the position on screen first, then the queued
games. Results are kept in `app/data/` per game, seat, engine and seed, so more
simulations add to what is there and a restart loses nothing.

## Layout

- `server/main.py`: HTTP and the live connection (WebSocket)
- `server/engine.py`: decides what to simulate next
- `server/analysis.py`: the estimates and their storage
- `server/match.py`, `library.py`: replaying games and finding them
- `server/settings.py`: analysis settings
- `ui/src/`: the page (React, TypeScript); `replay.ts` and `sound.ts` act out a game
