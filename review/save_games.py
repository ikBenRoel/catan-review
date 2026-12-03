"""Play demo games and save their logs, so a review always replays the exact
same game (Catanatron's bots aren't fully deterministic across runs)."""
import pickle
import sys

import generate
from catanatron.state_functions import player_key
from catanatron.models.enums import ActionType as T

# usage: save_games.py MODE SEED [SEED ...]   (MODE is colonist, 1v1 or 4p)
mode = sys.argv[1]
for seed in map(int, sys.argv[2:]):
    g = generate.play(seed, mode)
    s = g.state
    name = f"games/game_{seed}.pkl" if mode == "4p" else f"games/{mode}_{seed}.pkl"
    with open(name, "wb") as f:
        pickle.dump({"seed": seed, "mode": mode, "records": list(s.action_records)}, f)
    vps = {c.value: s.player_state[f"{player_key(s, c)}_ACTUAL_VICTORY_POINTS"] for c in s.colors}
    red_trades = sum(1 for r in s.action_records if r.action.color.value == "RED" and r.action.action_type in (T.ACCEPT_TRADE, T.CONFIRM_TRADE))
    print(seed, g.winning_color().value, vps, s.num_turns, "red trades done:", red_trades, flush=True)
