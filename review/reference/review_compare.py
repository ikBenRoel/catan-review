"""Step 6: do the Python and Rust engines give the same win chances, up to the
noise of the simulations?

    python review_compare.py save ../imports/<job>     # keep a finished Python
                                                       # review as the reference
    python review_compare.py                           # compare Rust with it

Two reviews never draw the same dice, so they can't be compared number by
number. Instead every (decision, option) of the Python review is estimated
again in Rust with many worlds. The Python numbers should scatter around those
as much as their own number of worlds explains, with no lean to either side.
As a yardstick, whole Rust reviews with other analysis seeds are judged the
same way: Python should look like one more of them.
"""

import argparse
import json
import math
import os
import pickle
import random
import statistics
import sys
import time

from common import HERE, REVIEW

import gamefile
import generate
from analyze import estimate, normalize, review
from catanatron.models.player import Color
from rust_bridge import encode

SAVED = os.path.join(HERE, "python_review_101.json")


def positions(info, wanted):
    """{index: game before that action} for the wanted actions of a game."""
    game = generate.new_game(info["seed"], info["mode"])
    out = {}
    for i, record in enumerate(info["records"]):
        if i in wanted:
            out[i] = game.copy()
        game.execute(record.action, validate_action=False, action_record=record)
    return out


def by_code(game, action):
    return json.dumps(encode(game, action))


def reduce(moments, games):
    """A review as plain data: per decision the options with their win chance."""
    out = {}
    for m in moments:
        game = games[m["index"]]
        out[str(m["index"])] = {
            "worlds": m["worlds"],
            "label": m["label"],
            "best": by_code(game, m["best"]),
            "played": by_code(game, m["played"]),
            "rates": {by_code(game, a): w for a, w in m["candidates"]},
            "seconds": m["seconds"],
        }
    return out


def save(job):
    """Stores the finished Python review ``job`` (path without extension)."""
    info = gamefile.load(job + ".game.json")
    moments = []
    with open(job + ".ck.pkl", "rb") as f:
        while True:
            try:
                moments.append(pickle.load(f))
            except EOFError:
                break
    games = positions(info, {m["index"] for m in moments})
    with open(job + ".game.json") as f:
        doc = json.load(f)
    sims = sum(m["worlds"] * len(m["candidates"]) for m in moments)
    seconds = sum(m["seconds"] for m in moments)
    out = {
        "settings": {"method": "adaptive", "start": 32, "step": 32, "cap": 256, "z": 2.0, "candidates": 5,
                     "decisions": "all", "viewer": "RED", "analysisSeed": 1, "workers": 16, "engine": "python"},
        "simulations": sims,
        "seconds": round(seconds, 1),
        "moments": reduce(moments, games),
        "game": doc,
    }
    with open(SAVED, "w", newline="\n") as f:
        json.dump(out, f, separators=(",", ":"))
    print(f"saved {len(moments)} decisions, {sims} simulations in {seconds:.0f}s ({sims / seconds:.1f}/s) to {SAVED}")


class Reference:
    """Rust win chances from many worlds, worked out once per option."""

    def __init__(self, games, viewer, worlds, threads):
        self.games, self.viewer, self.worlds, self.threads = games, viewer, worlds, threads
        self.known = {}

    def fill(self, index, codes):
        missing = [c for c in codes if (index, c) not in self.known]
        if not missing:
            return
        game = self.games[index]
        actions = {by_code(game, a): a for a in game.playable_actions}
        rates = estimate(game, self.viewer, [actions[c] for c in missing], self.worlds,
                         random.Random(987_654 + index), self.threads, engine="rust")
        for code in missing:
            self.known[index, code] = rates[actions[code]]


def judge(name, moments, reference):
    """How a review's win chances sit around the reference."""
    z, by_decision = [], []
    for key, m in moments.items():
        index = int(key)
        reference.fill(index, list(m["rates"]))
        diffs = []
        for code, p in m["rates"].items():
            q = reference.known[index, code]
            pooled = (q * reference.worlds + 0.5) / (reference.worlds + 1)
            se = math.sqrt(pooled * (1 - pooled) * (1 / m["worlds"] + 1 / reference.worlds))
            z.append((p - q) / se)
            diffs.append(p - q)
        by_decision.append(diffs)
    flat = [d for diffs in by_decision for d in diffs]
    mean = statistics.fmean(flat)
    # options of one decision share their worlds, so resample whole decisions
    rng = random.Random(0)
    means = []
    for _ in range(4000):
        sample = [d for diffs in rng.choices(by_decision, k=len(by_decision)) for d in diffs]
        means.append(statistics.fmean(sample))
    return {
        "name": name,
        "options": len(flat),
        "mean_difference": mean,
        "mean_difference_se": statistics.pstdev(means),
        "mean_absolute_difference": statistics.fmean(abs(d) for d in flat),
        "rms_z": math.sqrt(statistics.fmean(x * x for x in z)),
        "share_over_2": sum(abs(x) > 2 for x in z) / len(z),
        "share_over_3": sum(abs(x) > 3 for x in z) / len(z),
    }


def agreement(a, b, reference):
    """How often two reviews tell the player the same thing."""
    shared = [k for k in a if k in b]
    same_label = sum(a[k]["label"] == b[k]["label"] for k in shared)
    good = 0
    for k in shared:
        reference.fill(int(k), [a[k]["best"], b[k]["best"]])
        # the same best move, or two that the reference can hardly tell apart
        good += abs(reference.known[int(k), a[k]["best"]] - reference.known[int(k), b[k]["best"]]) <= 0.02
    return {"decisions": len(shared), "same_label": same_label / len(shared), "equally_good_best": good / len(shared)}


def compare(args):
    with open(SAVED) as f:
        python = json.load(f)
    info = gamefile.from_doc(python["game"])
    s = python["settings"]
    viewer = Color[s["viewer"]]
    wanted = {int(k) for k in python["moments"]}
    games = positions(info, wanted)
    reference = Reference(games, viewer, args.worlds, args.threads)

    rust, times = [], []
    for seed in range(1, args.seeds + 1):
        replay = generate.new_game(info["seed"], info["mode"])
        start = time.time()
        moments = review(replay, info["records"], viewer, s["start"], analysis_seed=seed, workers=args.threads,
                         method="adaptive", adaptive={k: s[k] for k in ("start", "step", "cap", "z")},
                         max_candidates=s["candidates"], engine="rust")
        times.append(time.time() - start)
        # judged on the decisions the Python review has
        rust.append(reduce([m for m in moments if m["index"] in wanted], games))
        print(f"Rust review, analysis seed {seed}: {times[-1]:.0f}s", flush=True)

    start = time.time()
    rows = [judge("Python", python["moments"], reference)]
    rows += [judge(f"Rust seed {i + 1}", m, reference) for i, m in enumerate(rust)]
    print(f"reference: {args.worlds} worlds, {len(reference.known)} options, {time.time() - start:.0f}s")
    print(f"\n{'against the reference':<22}{'options':>8}{'mean diff':>18}{'mean |diff|':>13}{'rms z':>7}{'|z|>2':>7}{'|z|>3':>7}")
    for r in rows:
        print(f"{r['name']:<22}{r['options']:>8}{r['mean_difference']:>+10.4f} ±{r['mean_difference_se']:.4f}"
              f"{r['mean_absolute_difference']:>13.4f}{r['rms_z']:>7.2f}{r['share_over_2']:>7.1%}{r['share_over_3']:>7.1%}")

    pairs = [(f"Python / Rust seed {i + 1}", agreement(python["moments"], m, reference)) for i, m in enumerate(rust)]
    pairs += [(f"Rust seed {i + 1} / seed {j + 1}", agreement(rust[i], rust[j], reference))
              for i in range(len(rust)) for j in range(i + 1, len(rust))]
    print(f"\n{'between reviews':<26}{'same label':>11}{'equally good best':>19}")
    for name, a in pairs:
        print(f"{name:<26}{a['same_label']:>11.1%}{a['equally_good_best']:>19.1%}")

    for name, keep in (("same label", "same_label"), ("equally good best", "equally_good_best")):
        cross = statistics.fmean(a[keep] for n, a in pairs if n.startswith("Python"))
        within = statistics.fmean(a[keep] for n, a in pairs if n.startswith("Rust"))
        print(f"{name}: Python with Rust {cross:.1%}, Rust with Rust {within:.1%}")
    print(f"\nPython review: {python['seconds']:.0f}s on {s['workers']} workers; "
          f"Rust: {statistics.fmean(times):.0f}s on {args.threads} threads")

    with open(os.path.join(HERE, "review_compare.json"), "w", newline="\n") as f:
        json.dump({"reference_worlds": args.worlds, "threads": args.threads, "rust_review_seconds": times,
                   "python_review_seconds": python["seconds"], "against_reference": rows,
                   "between_reviews": dict(pairs)}, f, indent=1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", nargs="?", choices=["save", "compare"], default="compare")
    ap.add_argument("job", nargs="?")
    ap.add_argument("--worlds", type=int, default=4000, help="worlds per option in the reference")
    ap.add_argument("--seeds", type=int, default=3, help="Rust reviews to compare with")
    ap.add_argument("--threads", type=int, default=os.cpu_count())
    args = ap.parse_args()
    if args.what == "save":
        save(os.path.abspath(args.job))
    else:
        compare(args)


if __name__ == "__main__":
    sys.exit(main())
