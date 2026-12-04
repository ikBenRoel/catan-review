"""E18: are huge setup spreads real? Re-estimate the first decisions of a
game with many worlds. Usage (from review/):
../.venv/bin/python ../night/e18_setup.py games/colonist_200.pkl [--worlds 1024] [--decisions 2]
Worlds come from infoset.sample_world via analyze.estimate (no leak)."""
import argparse
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "review"))
import analyze  # noqa: E402
import gamefile  # noqa: E402
import generate  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("game")
ap.add_argument("--worlds", type=int, default=1024)
ap.add_argument("--decisions", type=int, default=2)
ap.add_argument("--workers", type=int, default=6)
args = ap.parse_args()
g = gamefile.load(args.game)
replay = generate.new_game(g["seed"], g["mode"])
rng = random.Random(1)
done = 0
for index, rec in enumerate(g["records"]):
    a = rec.action
    if done < args.decisions and len(replay.playable_actions) > 1:
        played = analyze.normalize(a, replay.playable_actions)
        cands = analyze.pick_candidates(replay, a.color, played, rng, 8)
        if played not in cands:
            cands.append(played)
        for n in (64, args.worlds):
            rates = analyze.estimate(replay, a.color, cands, n, random.Random(n), args.workers, engine="rust")
            rates = rates[0] if isinstance(rates, tuple) else rates
            line = "  ".join(f"{'*' if c == played else ''}{c.value}:{rates[c]:.2f}" for c in sorted(rates, key=rates.get, reverse=True))
            print(f"#{index} {a.color.value} n={n}: {line}", flush=True)
        done += 1
    replay.execute(a, validate_action=False, action_record=rec)
    if done >= args.decisions:
        break
