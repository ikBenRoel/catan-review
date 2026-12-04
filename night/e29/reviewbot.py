"""E29: ground truth for the review engine. ReviewBot plays the option the review
would rank first at each of its own *main* decisions, VF everywhere else, against
a plain ValueFunctionPlayer. Colonist rules, seats alternate by seed parity.

usage: reviewbot.py N_GAMES [WORKERS] [SEED0]
env (forkserver workers re-import this module, so no globals set in __main__):
  RB_WORLDS=64   worlds per decision (the app's review default start is 64)
  RB_OPTIONS=8   candidate options per decision (analyze.pick_candidates limit)
  RB_MINTURN=0   only use the review from this turn on (VF before), a speed knob
  RB_ADVICE=0    1: the suggestion bot (bots.DEFAULT) joins the options like in the app
  RB_ENGINE=rust playout engine

NO LEAK: a decision is computed only through analyze.pick_candidates() and
analyze.estimate(), the review's own path. Both start every simulation from
infoset.sample_world(game, viewer, rng) (candidate scoring and every playout
world), so the true opponent hand / dev deck is never read. The review's
"played" move (which the app always adds to the options) is passed as None
here, and "is this a main decision" is judged from the list of playable moves
alone, so the bot's own VF choice (computed from the true state) never
influences the search. VF's choice is only computed afterwards, for the
differs-from-VF statistics."""
import os, sys, time, random, collections, multiprocessing as mp
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "review"))
import analyze, generate
from catanatron.game import Game, TURNS_LIMIT
from catanatron.models.actions import Action
from catanatron.models.player import Color, Player
from catanatron.models.enums import ActionType as T
from catanatron.players.value import ValueFunctionPlayer

WORLDS = int(os.environ.get("RB_WORLDS", "64"))
OPTIONS = int(os.environ.get("RB_OPTIONS", "8"))
MINTURN = int(os.environ.get("RB_MINTURN", "0"))
ADVICE = os.environ.get("RB_ADVICE", "0") == "1"
ENGINE = os.environ.get("RB_ENGINE", "rust")
CLASSES = ["buy dev", "robber/knight", "build settlement", "build city", "build road",
           "maritime trade", "end turn", "other"]


def cls(a):
    t = a.action_type
    return {T.BUY_DEVELOPMENT_CARD: "buy dev", T.MOVE_ROBBER: "robber/knight", T.PLAY_KNIGHT_CARD: "robber/knight",
            T.BUILD_SETTLEMENT: "build settlement", T.BUILD_CITY: "build city", T.BUILD_ROAD: "build road",
            T.MARITIME_TRADE: "maritime trade", T.END_TURN: "end turn"}.get(t, "other")


class ReviewBot(Player):
    def __init__(self, color, seed):
        super().__init__(color)
        self.vf = ValueFunctionPlayer(color)
        self.rng = random.Random(f"reviewbot-{seed}")
        self.stats = collections.Counter()  # (class of the move, "n"|"diff") and "main"/"secs"

    def decide(self, game, playable_actions):
        acts = list(playable_actions)
        if len(acts) == 1:
            return acts[0]
        # is_main from the legal moves alone (dummy "played" move of a non-reviewed type)
        main = analyze.is_main(Action(self.color, T.ROLL, None), acts) and game.state.num_turns >= MINTURN
        if not main:
            return self.vf.decide(game, playable_actions)
        t0 = time.time()
        # review's own candidate picker + estimator; both sample_world() internally
        options = analyze.pick_candidates(game, self.color, None, self.rng, OPTIONS)
        if ADVICE:
            import bots
            a, _, _ = bots.suggest(bots.DEFAULT, game, self.color, self.rng.getrandbits(32), 1, ENGINE)
            if a not in options:
                options = options + [a]
        rates = analyze.estimate(game, self.color, options, WORLDS, self.rng, workers=1, engine=ENGINE)
        pick = max(options, key=lambda a: rates[a])  # ties: picker's order (best one-ply value first)
        self.stats["secs"] += time.time() - t0
        self.stats["main"] += 1
        vf = self.vf.decide(game, playable_actions)  # statistics only, after the choice
        self.stats[(cls(pick), "n")] += 1
        if pick != vf:
            self.stats[(cls(pick), "diff")] += 1
            self.stats[("vf", cls(vf))] += 1
        return pick


def one(seed):
    spec = generate.MODES["colonist"]
    rb_red = seed % 2 == 0
    bot = ReviewBot(Color.RED if rb_red else Color.BLUE, seed)
    ps = [bot, ValueFunctionPlayer(Color.BLUE)] if rb_red else [ValueFunctionPlayer(Color.RED), bot]
    g = Game(ps, seed=seed, vps_to_win=spec["vps_to_win"], **spec["rules"])
    t0 = time.time()
    while g.winning_color() is None and g.state.num_turns < TURNS_LIMIT:
        g.play_tick()
    w = g.winning_color()
    score = 0.5 if w is None else (1.0 if (w == Color.RED) == rb_red else 0.0)
    return score, dict(bot.stats), time.time() - t0


if __name__ == "__main__":
    n = int(sys.argv[1]); k = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    s0 = int(sys.argv[3]) if len(sys.argv) > 3 else 9000
    t0 = time.time()
    with mp.Pool(k) as p:
        r = p.map(one, range(s0, s0 + n), chunksize=1)
    wall = time.time() - t0
    sc = [x[0] for x in r]
    m = sum(sc) / n; se = (sc and sum((s - m) ** 2 for s in sc) / max(1, n - 1) / n) ** .5
    tot = collections.Counter()
    for _, st, _ in r:
        tot.update(st)
    cpu = sum(x[2] for x in r)
    print(f"ReviewBot (worlds={WORLDS} options={OPTIONS} minturn={MINTURN} advice={int(ADVICE)}) "
          f"score vs VF: {m:.3f} ± {se:.3f} over {n} games")
    print(f"main decisions/game {tot['main']/n:.1f}, review secs/game {tot['secs']/n:.1f}, "
          f"game secs {cpu/n:.1f}, wall {wall:.0f}s")
    print(f"{'class':18}{'chosen':>8}{'differs':>9}  (VF would have played)")
    for c in CLASSES:
        d = tot[(c, "diff")]
        print(f"{c:18}{tot[(c,'n')]:8}{d:9}")
    print("VF's move when it differed:", {c: tot[("vf", c)] for c in CLASSES if tot[("vf", c)]})
