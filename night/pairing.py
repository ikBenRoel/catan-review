"""How well do candidates share luck in the Rust playouts?

Usage: python night/pairing.py [--so-dir DIR] [--decisions 20] [--worlds 256]
                               [--workers 6] GAME.pkl [GAME2.pkl]

--so-dir: a directory holding the catan_rs extension to import instead of
review/ (e.g. a copy of the old .so). Worlds always come from
infoset.sample_world through analyze.estimate. Reports the mean per-world
correlation of the win bits of the top-2 candidates and the mean paired
stderr of (best - played).
"""
import argparse
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REVIEW = os.path.join(HERE, "..", "review")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("games", nargs="+")
    ap.add_argument("--so-dir")
    ap.add_argument("--decisions", type=int, default=20)
    ap.add_argument("--worlds", type=int, default=256)
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    sys.path.insert(0, REVIEW)
    if args.so_dir:
        sys.path.insert(0, args.so_dir)
    import catan_rs
    import analyze
    import gamefile
    import generate

    print("catan_rs from", catan_rs.__file__)
    per_game = max(1, args.decisions // len(args.games))
    corrs, stderrs, skipped = [], [], 0
    for path in args.games:
        g = gamefile.load(path)
        replay = generate.new_game(g["seed"], g["mode"])
        # decisions the review would look at
        eligible = [
            i for i, r in enumerate(g["records"])
            if r.action.action_type.value in ("BUILD_SETTLEMENT", "BUILD_CITY", "BUILD_ROAD", "END_TURN", "BUY_DEVELOPMENT_CARD", "MARITIME_TRADE", "MOVE_ROBBER", "PLAY_KNIGHT_CARD")
        ]
        pick = set(eligible[len(eligible) // (2 * per_game)::max(1, len(eligible) // per_game)][:per_game])
        rng = random.Random(7)
        for index, rec in enumerate(g["records"]):
            a = rec.action
            if index in pick and len(replay.playable_actions) > 1:
                played = analyze.normalize(a, replay.playable_actions)
                if played in replay.playable_actions:
                    cands = analyze.pick_candidates(replay, a.color, played, rng, None)
                    if len(cands) >= 2:
                        rates, per_world = analyze.estimate(
                            replay, a.color, cands, args.worlds, rng, args.workers, return_worlds=True, engine="rust")
                        ranked = sorted(rates, key=lambda c: (rates[c], c == played), reverse=True)
                        best = ranked[0]
                        x, y = per_world[ranked[0]], per_world[ranked[1]]
                        n = len(x)
                        mx, my = sum(x) / n, sum(y) / n
                        vx = sum((v - mx) ** 2 for v in x)
                        vy = sum((v - my) ** 2 for v in y)
                        if vx > 0 and vy > 0:
                            corrs.append(sum((u - mx) * (v - my) for u, v in zip(x, y)) / math.sqrt(vx * vy))
                        else:
                            skipped += 1
                        d = [int(b) - int(p) for b, p in zip(per_world[best], per_world[played])]
                        m = sum(d) / n
                        var = sum((v - m) ** 2 for v in d) / (n - 1)
                        stderrs.append(math.sqrt(var / n))
            replay.execute(a, validate_action=False, action_record=rec)
    print(f"decisions: {len(stderrs)} (correlation undefined for {skipped})")
    print(f"mean top-2 per-world win-bit correlation: {sum(corrs) / max(1, len(corrs)):.3f}")
    print(f"mean paired stderr of best-played:        {sum(stderrs) / max(1, len(stderrs)):.4f}")


if __name__ == "__main__":
    main()
