"""What has been simulated for one game from one seat.

Two kinds of estimate, both only from what the viewer could see
(infoset.sample_world):

- a *position*: the viewer's chance to win before action ``i``, with every seat
  played by the value bot from there. These form the win-chance line, one point
  per action, so a change can be pinned on the action that caused it.
- a *moment*: one of the viewer's decisions, with the options compared as
  analyze.review() compares them. The move of the chosen suggestion bot
  (bots.py) is always one of the options.

Every estimate is a list of won/lost bits, one per world, and world ``k`` always
uses the same seed. So estimates only ever grow: more simulations refine what is
there, and two neighbouring positions can be compared world by world.
"""

import hashlib
import json
import math
import os
import random
import threading

import analyze
import bots
from catanatron.models.actions import generate_playable_actions
from infoset import sample_world

from .settings import DATA, write_json

SAVED = os.path.join(DATA, "analysis")
COARSE = 48  # first pass over the whole line
# Bump when the win estimates change (candidate pool, playout streams, steal
# draws...): analyses of another version get a new file, the old file stays.
ENGINE_VERSION = 4  # 2: night E12 pool, E15 dice/steal streams, E16 steal draws; 3: E17 planner vote, fresh opponent dev cards; 4: longest road as printed
PLAN_VERSION = 7  # bump when the plan logic changes: saved plans of other versions are dropped on load


def mix(*parts):
    digest = hashlib.sha256(":".join(map(str, parts)).encode()).digest()
    return int.from_bytes(digest[:8], "little")


class _Seeds:
    """Hands analyze.estimate() the seeds chosen here."""

    def __init__(self, seeds):
        self.seeds = iter(seeds)

    def getrandbits(self, _bits):
        return next(self.seeds)


# ------------------------------------------------------------------ engines


def position_world(game, viewer, seed):
    """A sampled world to play on from. A copied game still lists the moves of
    the real one; on an opponent's turn those depend on their hidden cards, so
    they are worked out again from the sampled world."""
    world = sample_world(game, viewer, random.Random(seed))
    world.playable_actions = generate_playable_actions(world.state)
    return world


def play_positions(games, viewer, seeds, engine, threads):
    """For each (game, seed): does ``viewer`` win from this position?"""
    worlds = [position_world(g, viewer, s) for g, s in zip(games, seeds)]
    if engine == "planner":
        import planner_bridge

        if worlds and planner_bridge.supports(worlds[0]):
            won = [False] * len(worlds)
            todo = [n for n, w in enumerate(worlds) if w.winning_color() is None]
            for n, w in enumerate(worlds):
                if w.winning_color() is not None:
                    won[n] = w.winning_color() == viewer
            if todo:
                results = planner_bridge.wins([worlds[n] for n in todo], viewer, [None],
                                              [seeds[n] for n in todo], analyze.PLAYOUT_TURN_CAP, threads)
                for n, result in zip(todo, results):
                    won[n] = result[0]
            return won
        engine = analyze.default_engine()  # 1 vs 1 only
    if engine == "python":
        return [analyze.playout(w) == viewer for w in worlds]

    import catan_rs
    import rust_bridge

    won, jobs, where = [False] * len(worlds), [], []
    for n, (world, seed) in enumerate(zip(worlds, seeds)):
        winner = world.winning_color()
        if winner is not None:
            won[n] = winner == viewer
            continue
        state = rust_bridge.snapshot(world)
        # Rust compares moves, so its bot picks the first one up front.
        first = catan_rs.Game(state).decide(seed=seed)
        jobs.append((state, [first], seed))
        where.append((n, world.state.color_to_index[viewer]))
    if jobs:
        results = catan_rs.playouts(jobs, analyze.PLAYOUT_TURN_CAP, threads)
        for (n, seat), result in zip(where, results):
            won[n] = result[0][0] == seat
    return won


def play_options(game, viewer, options, seeds, engine, threads):
    """Per option, per seed: does ``viewer`` win after playing it?"""
    _, per_world = analyze.estimate(
        game,
        viewer,
        options,
        len(seeds),
        _Seeds(seeds),
        workers=threads,
        return_worlds=True,
        engine=engine,
    )
    return [per_world[a] for a in options]


# -------------------------------------------------------------------- stats


def proportion(bits):
    """(rate, standard error). The error stays above zero for 0% and 100% of a
    finite sample."""
    n = len(bits)
    if not n:
        return None, None
    wins = sum(bits)
    p = (wins + 1) / (n + 2)
    return wins / n, math.sqrt(p * (1 - p) / n)


def paired(a, b):
    """(mean of b - a, standard error), over the worlds both have."""
    n = min(len(a), len(b))
    if n < 2:
        return None, None
    diffs = [y - x for x, y in zip(a[:n], b[:n])]
    mean = sum(diffs) / n
    var = sum((d - mean) ** 2 for d in diffs) / (n - 1)
    return mean, math.sqrt(var / n)


def encode_bits(bits):
    return "".join("1" if b else "0" for b in bits)


def decode_bits(text):
    return bytearray(1 if c == "1" else 0 for c in text)


# ----------------------------------------------------------------- analysis


class Analysis:
    def __init__(self, match, viewer, engine, seed):
        self.match = match
        self.viewer = viewer
        self.engine = engine
        self.seed = seed
        self.key = (match.id, viewer.value, engine, seed)
        self.path = os.path.join(SAVED, f"{match.id}-{viewer.value}-{engine}-{seed}-v{ENGINE_VERSION}.json")
        self.positions = {}  # i -> bits
        self.moments = {}  # i -> {"limit", "options", "bits", "goal", "words", "advice"}
        self.dirty = False
        # Guards the results: the engine thread adds to them while requests read.
        self.lock = threading.RLock()
        self.generation = 0  # goes up when the results are thrown away
        self._load()

    # ------------------------------------------------------------- storage

    def _load(self):
        try:
            with open(self.path) as f:
                saved = json.load(f)
        except (OSError, ValueError):
            return
        self.positions = {int(i): decode_bits(b) for i, b in saved.get("positions", {}).items()}
        for key, m in saved.get("moments", {}).items():
            i = int(key)
            if self.match.decision(i, self.viewer) is None:
                continue
            playable = {repr(a): a for a in self.match.positions()[i].playable_actions}
            if not all(k in playable for k in m["options"]):
                continue
            options = [playable[k] for k in m["options"]]
            self.moments[i] = {
                "limit": m["limit"],
                "options": options,
                "bits": [decode_bits(b) for b in m["bits"]],
                "goal": m.get("goal", 0),
                "words": self.match.describe_choices(i, self.viewer, options),
                "advice": {k: v for k, v in m.get("advice", {}).items() if v["action"] in m["options"]},
                # Plans of an older plan logic (no/other version) are dropped, worked out again.
                "plans": (
                    {k: v for k, v in m.get("plans", {}).items() if k in m["options"]}
                    if m.get("plans_v") == PLAN_VERSION
                    else {}
                ),
            }

    def save(self):
        if not self.dirty:
            return
        write_json(
            self.path,
            {
                "positions": {i: encode_bits(b) for i, b in self.positions.items()},
                "moments": {
                    i: {
                        "limit": m["limit"],
                        "options": [repr(a) for a in m["options"]],
                        "bits": [encode_bits(b) for b in m["bits"]],
                        "goal": m["goal"],
                        "advice": m["advice"],
                        "plans": m.get("plans", {}),
                        "plans_v": PLAN_VERSION,
                    }
                    for i, m in self.moments.items()
                },
            },
        )
        self.dirty = False

    def clear(self):
        with self.lock:
            self.generation += 1
            self.positions = {}
            self.moments = {}
            self.dirty = True

    # ----------------------------------------------------------- positions

    def position_count(self, i):
        return len(self.positions.get(i, ()))

    def run_positions(self, wanted, upto, per_position, threads):
        """Adds worlds to each position in ``wanted``, no further than
        ``upto``. Returns the number of simulated games."""
        positions = self.match.positions()
        generation = self.generation
        games, seeds, owners = [], [], []
        for i in wanted:
            have = self.position_count(i)
            add = min(per_position, upto - have)
            if add <= 0:
                continue
            winner = positions[i].winning_color()
            if winner is not None:  # nothing left to simulate
                with self.lock:
                    self.positions[i] = bytearray([winner == self.viewer]) * upto
                    self.dirty = True
                continue
            for k in range(have, have + add):
                games.append(positions[i])
                # Not tied to i: neighbouring positions share their worlds.
                seeds.append(mix(self.seed, "position", k))
                owners.append(i)
        if games:
            won = play_positions(games, self.viewer, seeds, self.engine, threads)
            with self.lock:
                if generation == self.generation:
                    for i, w in zip(owners, won):
                        self.positions.setdefault(i, bytearray()).append(1 if w else 0)
                    self.dirty = True
        return len(games)

    def position_report(self, i):
        bits = self.positions.get(i)
        if not bits:
            return None
        p, se = proportion(bits)
        out = {"n": len(bits), "p": round(p, 4), "se": round(se, 4)}
        if i > 0 and self.positions.get(i - 1):
            d, dse = paired(self.positions[i - 1], bits)
            if d is not None:
                # d: what action i-1 did to the viewer's chances.
                out["d"], out["dse"] = round(d, 4), round(dse, 4)
        return out

    # ------------------------------------------------------------- moments

    def moment(self, i, settings):
        """The stored comparison at decision ``i``, started if needed."""
        limit = settings["candidates"]
        m = self.moments.get(i)
        if m and m["limit"] == limit:
            return m
        played = self.match.decision(i, self.viewer)
        if played is None:
            return None
        game = self.match.positions()[i]
        rng = random.Random(mix(self.seed, "options", i))
        options = analyze.pick_candidates(game, self.viewer, played, rng, limit)
        m = {
            "limit": limit,
            "options": options,
            "bits": [bytearray() for _ in options],
            "goal": 0,
            "words": self.match.describe_choices(i, self.viewer, options),
            "plans": {},  # repr(option) -> {texts, at} of the turn plan that starts with it
            "advice": {},  # bot -> {"action": repr, "by": bot that answered, "reason"}
        }
        self.moments[i] = m
        return m

    def next_batch(self, i, settings):
        """How many worlds decision ``i`` still wants right now; 0 when done."""
        m = self.moments.get(i)
        if not m or m["limit"] != settings["candidates"]:
            return settings["start"] if settings["method"] == "adaptive" else min(64, settings["worlds"])
        if settings["bot"] not in m["advice"]:
            return 1  # the suggestion comes first
        n = len(m["bits"][0])
        if m["goal"] > n:  # the user asked for more
            return min(64, m["goal"] - n)
        if settings["method"] == "fixed":
            return max(0, min(64, settings["worlds"] - n))
        start, step, cap = settings["start"], settings["step"], settings["cap"]
        if n < start:
            return start - n
        if n >= cap:
            return 0
        checkpoint = (n - start) % step == 0
        if checkpoint and self._settled(i, m, settings["z"]):
            return 0
        return min(step - (n - start) % step, cap - n)

    def _settled(self, i, m, z):
        """The stopping rule of analyze.estimate_adaptive."""
        if len(m["options"]) < 2:
            return True
        rates = [sum(b) / len(b) for b in m["bits"]]
        first, second = sorted(range(len(rates)), key=lambda c: rates[c], reverse=True)[:2]
        mean, se = paired(m["bits"][second], m["bits"][first])
        if mean is None:
            return False
        best = rates[first]
        if best < 0.02 or best > 0.98:
            return True
        if not analyze.pair_resolved(mean, se, z):
            return False
        # The leader against the played move must be resolved too.
        played = self.match.decision(i, self.viewer)
        mine = m["options"].index(played) if played in m["options"] else None
        if mine is None or mine in (first, second):
            return True
        m2, se2 = paired(m["bits"][mine], m["bits"][first])
        return m2 is not None and analyze.pair_resolved(m2, se2, z)

    def run_moment(self, i, settings):
        batch = self.next_batch(i, settings)
        if not batch:
            return 0
        with self.lock:
            generation = self.generation
            m = self.moment(i, settings)
        if settings["bot"] not in m["advice"]:
            return self.advise(i, m, settings)
        n = len(m["bits"][0])
        seeds = [mix(self.seed, "moment", i, k) for k in range(n, n + batch)]
        game = self.match.positions()[i]
        results = play_options(game, self.viewer, m["options"], seeds, self.engine, settings["threads"])
        with self.lock:
            if generation == self.generation:
                for bits, won in zip(m["bits"], results):
                    bits.extend(1 if w else 0 for w in won)
                self.dirty = True
        return batch * len(m["options"])

    def advise(self, i, m, settings):
        """Asks the chosen bot for its move. A move that isn't among the options
        yet joins them, in the worlds the others have already seen. Returns the
        number of games that took."""
        generation = self.generation
        game = self.match.positions()[i]
        action, used, reason = bots.suggest(
            settings["bot"], game, self.viewer, mix(self.seed, "advice", i), settings["threads"], self.engine
        )
        bits, new = None, action not in m["options"]
        if new:
            seeds = [mix(self.seed, "moment", i, k) for k in range(len(m["bits"][0]))]
            bits = bytearray()
            if seeds:
                won = play_options(game, self.viewer, [action], seeds, self.engine, settings["threads"])[0]
                bits.extend(1 if w else 0 for w in won)
            words = self.match.describe_choices(i, self.viewer, [action])[0]
        with self.lock:
            if generation != self.generation:
                return 0
            if new:
                m["options"] = m["options"] + [action]
                m["bits"].append(bits)
                m["words"] = m["words"] + [words]
            m["advice"][settings["bot"]] = {"action": repr(action), "by": used, "reason": reason}
            self.dirty = True
        return len(bits) if new else 0

    def deepen(self, i, settings, extra=256):
        m = self.moment(i, settings)
        if m:
            m["goal"] = min(8192, len(m["bits"][0]) + extra)
            self.dirty = True

    def plan(self, i, m, action):
        """{"texts": ``action`` plus the rest of the turn after it, "at": the
        target of its first build, "more": targets of later builds}, or None when it is a single step. Worked
        out once per option and kept."""
        key = repr(action)
        plans = m.setdefault("plans", {})
        if key not in plans:
            texts, ats = self.match.describe_plan(i, self.viewer, action, mix(self.seed, "plan", i))
            plans[key] = {"texts": texts, "at": ats[0] if ats else None, "more": ats[1:]} if len(texts) > 1 else {}
            self.dirty = True
        return plans[key] or None

    def moment_report(self, i, settings):
        m = self.moments.get(i)
        if not m or m["limit"] != settings["candidates"] or not m["bits"][0]:
            return None
        played = self.match.decision(i, self.viewer)
        n = len(m["bits"][0])
        rates = [sum(b) / n for b in m["bits"]]
        mine = m["options"].index(played)
        # On a tie, the played move counts as best.
        order = sorted(range(len(rates)), key=lambda c: (rates[c], c == mine), reverse=True)
        best = order[0]
        loss = rates[best] - rates[mine]
        _, stderr = paired(m["bits"][mine], m["bits"][best])
        stderr = stderr or 0.0
        decided = rates[best] < 0.02 or rates[mine] > 0.98
        label = "Decided" if decided else analyze.label_for(loss, stderr)
        clear = analyze.clearly_better(loss, stderr)
        # Not clearly better than the played move: no star, no plan.
        shown = best if clear else mine
        plan = self.plan(i, m, m["options"][best]) if clear else None
        given = m["advice"].get(settings["bot"])
        suggested, advice = None, None
        if given:
            suggested = [repr(a) for a in m["options"]].index(given["action"])
            advice = {
                **m["words"][suggested],
                "bot": bots.BOTS[settings["bot"]][0],
                "by": bots.BOTS[given["by"]][0],
                "reason": given["reason"],
                "win": round(rates[suggested], 4),
                "same": suggested == mine,
                "best": suggested == shown,
            }
        return {
            "n": n,
            "done": self.next_batch(i, settings) == 0,
            "label": label,
            "accuracy": None if decided else round(analyze.accuracy(loss, stderr), 1),
            "stakes": round(analyze.stakes(rates), 4),
            "playedWin": round(rates[mine], 4),
            "bestWin": round(rates[best], 4),
            "loss": round(loss, 4),
            "lossSe": round(stderr, 4),
            "clear": clear,
            "advice": advice,
            "options": [
                {
                    **m["words"][c],
                    "win": round(rates[c], 4),
                    "se": round(proportion(m["bits"][c])[1], 4),
                    "played": c == mine,
                    "best": c == shown,
                    "suggested": c == suggested,
                    **({"plan": plan["texts"], "planAt": plan["at"], "planMore": plan.get("more", [])} if c == best and plan else {}),
                }
                for c in order
            ],
        }

    # ------------------------------------------------------------ overview

    def decisions(self, settings):
        main = settings["decisions"] == "main"
        return [i for i in range(self.match.size) if self.match.decision(i, self.viewer, main) is not None]

    def summary(self, settings):
        """Accuracy over the analysed decisions (same rule as the page:
        stakes-weighted, analyze.game_accuracy) without working out plans."""
        decisions = self.decisions(settings)
        moves, done, analysed = [], 0, 0
        for i in decisions:
            m = self.moments.get(i)
            if not m or m["limit"] != settings["candidates"] or not m["bits"][0]:
                continue
            done += self.next_batch(i, settings) == 0
            analysed += 1
            n = len(m["bits"][0])
            rates = [sum(b) / n for b in m["bits"]]
            mine = m["options"].index(self.match.decision(i, self.viewer))
            best = max(range(len(rates)), key=lambda c: (rates[c], c == mine))
            if rates[best] < 0.02 or rates[mine] > 0.98:
                continue  # decided: not rated, as in moment_report
            _, stderr = paired(m["bits"][mine], m["bits"][best])
            moves.append((analyze.accuracy(rates[best] - rates[mine], stderr or 0.0), analyze.stakes(rates)))
        acc = analyze.game_accuracy(moves)
        return {"accuracy": None if acc is None else round(acc, 1), "done": done, "analysed": analysed, "total": len(decisions)}

    def has_work(self, settings):
        everything = range(self.match.size + 1)
        if any(self.position_count(i) < settings["curveWorlds"] for i in everything):
            return True
        return any(self.next_batch(i, settings) for i in self.decisions(settings))

    def snapshot(self, settings):
        return {
            "positions": {i: r for i in self.positions if (r := self.position_report(i))},
            "moments": {i: r for i in self.moments if (r := self.moment_report(i, settings))},
        }
