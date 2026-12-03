"""Pick the fixed set of test positions from the saved games.

    python positions.py       # writes positions.json

A position is (saved game, number of actions replayed). The set covers every
combination of mode, prompt and move type that occurs, spread over the game.
Those flagged "timing" are used for speed measurements and playout comparisons.
"""

import glob
import json
import os
import random

from common import POSITIONS, REVIEW, replay

PER_KIND = 8
TIMING = 24


def main():
    kinds = {}
    paths = sorted(os.path.relpath(p, REVIEW).replace("\\", "/") for p in glob.glob(os.path.join(REVIEW, "games", "*.pkl")))
    for path in paths:
        mode = "1v1" if os.path.basename(path).startswith("1v1") else "4p"
        for i, game, rec in replay(path):
            if game.winning_color() is not None:
                continue
            key = (mode, game.state.current_prompt.value, rec.action.action_type.value)
            kinds.setdefault(key, []).append(
                {"game": path, "index": i, "mode": mode, "prompt": key[1], "played": key[2],
                 "turn": game.state.num_turns, "options": len(game.playable_actions)}
            )
    rng = random.Random(1)
    chosen = []
    for key in sorted(kinds):
        found = sorted(kinds[key], key=lambda e: (e["turn"], e["game"], e["index"]))
        n = min(PER_KIND, len(found))
        # one from each of n equal slices of the game's length
        for s in range(n):
            chosen.append(rng.choice(found[s * len(found) // n : (s + 1) * len(found) // n]))
    # Timing set: 1v1 positions with a real choice, spread over the turns.
    real = sorted((e for e in chosen if e["mode"] == "1v1" and e["options"] > 1), key=lambda e: (e["turn"], e["game"], e["index"]))
    for s in range(TIMING):
        rng.choice(real[s * len(real) // TIMING : (s + 1) * len(real) // TIMING])["timing"] = True
    with open(POSITIONS, "w", newline="\n") as f:
        f.write('{"positions": [\n' + ",\n".join(json.dumps(e) for e in chosen) + "\n]}\n")
    print(f"{len(chosen)} positions of {len(kinds)} kinds, {sum('timing' in e for e in chosen)} for timing")


if __name__ == "__main__":
    main()
