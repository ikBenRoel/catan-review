"""Does the Python engine give the same game for the same seed?

    python determinism.py              # as the engine is, and with canonical.py

Plays the same sampled worlds in separate processes with different string-hash
seeds (a new Python process picks one at random, so the review's workers differ
too) and compares every move. "pickled" sends the position through pickle
first, as happens on the way to a worker process.
"""

import hashlib
import json
import os
import pickle
import random
import subprocess
import sys

RUNS = [("0", False), ("0", False), ("1", False), ("2", False), ("0", True)]
SEEDS = 2  # worlds per position


def child(canonical_order, pickled):
    if canonical_order:
        import canonical

        canonical.apply()
    from common import load_positions
    from analyze import PLAYOUT_TURN_CAP, _policy_decide
    from infoset import sample_world

    out = []
    for entry, game in load_positions("timing"):
        if pickled:
            game = pickle.loads(pickle.dumps(game))
        for seed in range(SEEDS):
            world = sample_world(game, game.state.current_color(), random.Random(seed))
            limit = world.state.num_turns + PLAYOUT_TURN_CAP
            moves = []
            while world.winning_color() is None and world.state.num_turns < limit:
                moves.append(repr(world.play_tick(decide_fn=_policy_decide)))
            winner = world.winning_color()
            out.append({"winner": winner.value if winner else None, "moves": len(moves),
                        "trace": hashlib.sha256("\n".join(moves).encode()).hexdigest()})
    print(json.dumps(out))


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    result = {}
    for name, canonical_order in (("engine as is", False), ("canonical order", True)):
        runs = []
        for hashseed, pickled in RUNS:
            cmd = [sys.executable, __file__, "child", str(int(canonical_order)), str(int(pickled))]
            env = dict(os.environ, PYTHONHASHSEED=hashseed, PYTHONUTF8="1")
            runs.append(json.loads(subprocess.check_output(cmd, env=env, cwd=here)))
        base = runs[0]
        rows = []
        for (hashseed, pickled), run in zip(RUNS[1:], runs[1:]):
            rows.append({
                "hashseed": hashseed, "pickled": pickled, "games": len(base),
                "different_moves": sum(a["trace"] != b["trace"] for a, b in zip(base, run)),
                "different_winner": sum(a["winner"] != b["winner"] for a, b in zip(base, run)),
            })
        result[name] = rows
        print(name, "(compared with hash seed 0):")
        for r in rows:
            print("  hash seed {hashseed}{p}: {different_moves}/{games} games differ, {different_winner} other winner".format(
                p=" pickled" if r["pickled"] else "", **r), flush=True)
    with open(os.path.join(here, "determinism.json"), "w", newline="\n") as f:
        json.dump(result, f, indent=1)


if __name__ == "__main__":
    if sys.argv[1:2] == ["child"]:
        child(sys.argv[2] == "1", sys.argv[3] == "1")
    else:
        main()
