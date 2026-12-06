"""Mixed playouts: does a stronger simulated opponent change the review?

After the move under review, PeterLP123's planner plays both seats for the
first T turns (num_turns, so both players' turns count), then Catanatron's
value bot finishes the game, as in a normal review. T=0 is the normal review.

The decisions are the ones with the highest stakes in the saved review of the
game (web/games/<name>.json). Every setting plays the same candidates in the
same sampled worlds (paired), so differences come from the policy.

    .venv/Scripts/python experiments/mixed-playouts/mixed.py --worlds 64 --decisions 12
"""

import argparse
import json
import math
import multiprocessing
import os
import random
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "review"))
os.chdir(os.path.join(ROOT, "review"))

from catanatron.models.player import Color  # noqa: E402

import analyze  # noqa: E402
import bots  # noqa: E402
import gamefile  # noqa: E402
import generate  # noqa: E402
from infoset import sample_world  # noqa: E402

VIEWER = Color.RED
NETS = {
    "v1": ("nnue_mid_v1.json", "nnue_open_v1.json"),
    "v2": ("nnue_mid_v2_ens5.json", "nnue_open_v2_ens5.json"),
}
_planners = {}
_fallbacks = [0]


def _spsa(world, color, **_):
    """The planner without its neural network: its hand-tuned evaluation
    only (about 0.2 ms a move instead of 3 to 24)."""
    import catan_pl

    bots._public_belief()
    open_p, mid_p = bots._params()
    index = {c: i for i, c in enumerate(world.state.colors)}
    game = catan_pl.RustGame.from_python_game(world, seed=1)
    kind, value = game.choose_hybrid_move(
        list(mid_p), open_params=list(open_p), spsa_weight=1.0, nnue_weight=0.0,
        open_spsa_weight=0.5, open_nnue_weight=0.0, beam_width=12, max_depth=4,
    )
    for action in world.playable_actions:
        if bots._as_theirs(action, index) == (kind, value):
            return action
    raise bots.Cannot(f"its move {kind} isn't allowed here")


def _planner(bot):
    if bot not in _planners:
        _planners[bot] = _spsa if bot == "spsa" else bots._planner(*NETS[bot])
    return _planners[bot]


def playout_mixed(world, turns, bot, rest=None):
    """Planner ``bot`` for ``turns`` turns after now, then ``rest`` (a planner
    name, or None for the value bot) to the end."""
    strong_until = world.state.num_turns + turns
    limit = world.state.num_turns + analyze.PLAYOUT_TURN_CAP

    def decide(player, game, playable_actions):
        if len(playable_actions) > 1:
            who = bot if game.state.num_turns < strong_until else rest
            if who:
                try:
                    return _planner(who)(game, player.color, seed=0)
                except bots.Cannot:
                    _fallbacks[0] += 1
        return analyze._policy_decide(player, game, playable_actions)

    while world.winning_color() is None and world.state.num_turns < limit:
        world.play_tick(decide_fn=decide)
    return world.winning_color()


def parse_setting(s):
    """"0" (value bot only), "bot:T" (bot for T turns, then the value bot) or
    "bot:T+rest" (bot for T turns, then planner ``rest``)."""
    if s == "0":
        return (0, None, None)
    bot, _, t = s.partition(":")
    t, _, rest = t.partition("+")
    return (int(t), bot, rest or None)


def job(args):
    game, candidate, seed, setting = args
    turns, bot, rest = parse_setting(setting)
    world = sample_world(game, VIEWER, random.Random(seed))
    world.execute(candidate, validate_action=False)
    t0 = time.perf_counter()
    if turns == 0 and rest is None:
        won = analyze.playout(world) == VIEWER
    else:
        won = playout_mixed(world, turns, bot, rest) == VIEWER
    return won, time.perf_counter() - t0, _fallbacks[0]


def select_decisions(saved, k, worlds=32):
    """RED's decisions to study, without a saved review: RED's opening
    settlements, plus the ``k`` other decisions with the highest stakes in a
    quick value-bot review (Rust engine). Returns {record index: candidates}."""
    replay = generate.new_game(saved["seed"], saved["mode"])
    openings, scored = {}, []
    for i, rec in enumerate(saved["records"]):
        acts = replay.playable_actions
        played = analyze.normalize(rec.action, acts) if rec.action.color == VIEWER else None
        if played is not None and len(acts) > 1 and played in acts and replay.winning_color() is None:
            cands = analyze.pick_candidates(replay, VIEWER, played, random.Random(f"cands-{i}"))
            if replay.state.is_initial_build_phase:
                if played.action_type.name == "BUILD_SETTLEMENT":
                    openings[i] = cands
            else:
                rates = analyze.estimate(replay, VIEWER, cands, worlds, random.Random(f"quick-{i}"),
                                         workers=8, engine=analyze.default_engine())
                best, low = max(rates.values()), min(rates.values())
                if 0.02 <= best and rates[played] <= 0.98:
                    scored.append((best - low, i, cands))
        replay.execute(rec.action, validate_action=False, action_record=rec)
    scored.sort(key=lambda x: x[0], reverse=True)
    chosen = dict(openings)
    for _, i, cands in scored[:k]:
        chosen[i] = cands
    return chosen


def summarize(cands, played, bits):
    n = len(bits[0])
    rates = [sum(b) / n for b in bits]
    order = sorted(range(len(cands)), key=lambda i: (rates[i], cands[i] == played), reverse=True)
    best = order[0]
    p = cands.index(played)
    diffs = [a - b for a, b in zip(bits[best], bits[p])]
    m = sum(diffs) / n
    se = math.sqrt(sum((d - m) ** 2 for d in diffs) / max(1, n - 1) / n)
    loss = rates[best] - rates[p]
    decided = rates[best] < 0.02 or rates[p] > 0.98
    return {
        "rates": [round(r, 3) for r in rates],
        "best": best,
        "loss": round(loss, 3),
        "stderr": round(se, 3),
        "label": "Decided" if decided else analyze.label_for(loss, se),
        "clear_best": analyze.clearly_better(loss, se),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", default="colonist_200", help="saved games in review/games, comma separated")
    ap.add_argument("--review", default=None, help="pick decisions from this saved review (web/games/NAME.json), one game only")
    ap.add_argument("--worlds", type=int, default=64)
    ap.add_argument("--decisions", type=int, default=12, help="decisions per game besides the opening settlements")
    ap.add_argument("--settings", default="0,v2:250,spsa:250", help="see parse_setting, comma separated")
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--out", default=os.path.join(ROOT, "experiments", "mixed-playouts", "mixed.json"))
    args = ap.parse_args()
    settings = args.settings.split(",")
    out = os.path.abspath(os.path.join(ROOT, args.out)) if not os.path.isabs(args.out) else args.out

    results = []
    if os.path.exists(out):  # resume
        with open(out, encoding="utf-8") as f:
            results = json.load(f)["results"]
    done = {(r["game"], r["index"], name) for r in results for name in r["settings"]}

    pool = multiprocessing.get_context("spawn").Pool(args.workers)
    for name_game in args.games.split(","):
        saved = gamefile.load(f"games/{name_game}.pkl")
        if args.review:
            with open(os.path.join(ROOT, "web", "games", f"{args.review}.json"), encoding="utf-8") as f:
                moments = json.load(f)["moments"]
            stakes = lambda m: max(a["w"] for a in m["alts"]) - min(a["w"] for a in m["alts"])
            top = sorted((m for m in moments if m["label"] != "Decided" and len(m["alts"]) > 1),
                         key=stakes, reverse=True)[: args.decisions]
            chosen = {m["i"]: None for m in top}
        else:
            t0 = time.time()
            chosen = select_decisions(saved, args.decisions)
            print(f"{name_game}: chose {len(chosen)} decisions in {time.time() - t0:.0f}s", flush=True)
        replay = generate.new_game(saved["seed"], saved["mode"])
        points = []
        for i, rec in enumerate(saved["records"]):
            if i in chosen:
                played = analyze.normalize(rec.action, replay.playable_actions)
                cands = chosen[i] or analyze.pick_candidates(replay, VIEWER, played, random.Random(f"cands-{i}"))
                points.append((i, replay.copy(), played, cands, replay.state.num_turns,
                               bool(replay.state.is_initial_build_phase)))
            replay.execute(rec.action, validate_action=False, action_record=rec)

        for i, game, played, cands, turn, opening in points:
            seeds = [random.Random(f"world-{i}-{k}").getrandbits(64) for k in range(args.worlds)]
            row = next((r for r in results if r["game"] == name_game and r["index"] == i), None)
            if row is None:
                row = {"game": name_game, "index": i, "turn": turn, "opening": opening, "played": repr(played),
                       "candidates": [repr(c) for c in cands], "settings": {}}
                results.append(row)
            for name in settings:
                if (name_game, i, name) in done:
                    continue
                jobs = [(game, c, s, name) for c in cands for s in seeds]
                t0 = time.time()
                res = pool.map(job, jobs, chunksize=2)
                wall = time.time() - t0
                bits = [[w for w, _, _ in res[k * args.worlds:(k + 1) * args.worlds]] for k in range(len(cands))]
                summary = summarize(cands, played, bits)
                summary["cpu_seconds_per_playout"] = round(sum(t for _, t, _ in res) / len(res), 3)
                summary["wall_seconds"] = round(wall, 1)
                summary["raw"] = ["".join("1" if w else "0" for w in b) for b in bits]
                row["settings"][name] = summary
                print(f"{name_game} decision {i} (turn {turn}) {name:>10}: {summary['label']:<10} "
                      f"best {summary['best']} rates {summary['rates']} "
                      f"{summary['cpu_seconds_per_playout']}s/playout, {wall:.0f}s", flush=True)
                with open(out, "w", encoding="utf-8") as f:
                    json.dump({"args": vars(args), "results": results}, f, indent=1)
    pool.close()


if __name__ == "__main__":
    main()
