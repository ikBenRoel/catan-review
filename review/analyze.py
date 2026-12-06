"""Post-game review: replay a finished game and, at each decision of the
reviewed player, estimate the win chance of the move they played against the
alternatives.

Every estimate starts from ``sample_world`` (see infoset.py): the player is
only judged on what they could see at that moment, never on cards that were
hidden or dice that came later.

Components reused from Catanatron: the rules engine, its value-function bot
(as the policy every seat follows in simulations) and its candidate ranking.
"""

import importlib.util
import math
import multiprocessing
import random
import time

from catanatron.game import Game
from catanatron.models.player import Color
from catanatron.models.enums import ActionPrompt, ActionType
from catanatron.state_functions import get_player_freqdeck
from catanatron.players.value import ValueFunctionPlayer, get_value_fn

from infoset import sample_world

# The first demo reviewed only these decisions (roads and discards were left
# out). review() now looks at every decision with more than one option unless
# it is given this set.
REVIEWED = {
    ActionType.BUILD_SETTLEMENT,
    ActionType.BUILD_CITY,
    ActionType.MOVE_ROBBER,
    ActionType.MARITIME_TRADE,
    ActionType.BUY_DEVELOPMENT_CARD,
    ActionType.PLAY_KNIGHT_CARD,
    ActionType.PLAY_MONOPOLY,
    ActionType.PLAY_YEAR_OF_PLENTY,
    ActionType.PLAY_ROAD_BUILDING,
    ActionType.ACCEPT_TRADE,
    ActionType.REJECT_TRADE,
    ActionType.CONFIRM_TRADE,
    ActionType.CANCEL_TRADE,
    ActionType.END_TURN,
}

def is_main(played, playable_actions, types=None):
    """True if the decision is a main one: the played move is of one of
    ``types`` (default REVIEWED), or any playable action is a build, buy,
    robber move or dev-card play (bank trades and End turn alone don't count).
    Shared by review() and the app."""
    types = REVIEWED if types is None else types
    options = set(types) - {ActionType.MARITIME_TRADE, ActionType.END_TURN}
    return played.action_type in types or any(a.action_type in options for a in playable_actions)


MAX_CANDIDATES = 5
PLAYOUT_TURN_CAP = 250  # extra turns per playout before calling it unfinished

LABELS = [  # (max loss in win chance, minus ACC_K standard errors; label)
    # Chosen so label and accuracy agree: Good >= 88, Inaccuracy >= 61,
    # Mistake >= 29, Blunder below (see accuracy()).
    (0.01, "Good"),
    (0.04, "Inaccuracy"),
    (0.10, "Mistake"),
    (1.01, "Blunder"),
]

EXPLANATION = (
    "Based only on what you could see at that moment, this move had the "
    "highest estimated chance to win."
)


# ---------------------------------------------------------------- playouts

_value_fn = get_value_fn("base_fn", None)
_policy = {c: ValueFunctionPlayer(c) for c in Color}


def _policy_decide(player, game, playable_actions):
    """Every seat plays Catanatron's value-function bot in simulations, so no
    one gets a smarter opponent model than another."""
    return _policy[player.color].decide(game, playable_actions)


def playout(world):
    limit = world.state.num_turns + PLAYOUT_TURN_CAP
    while world.winning_color() is None and world.state.num_turns < limit:
        world.play_tick(decide_fn=_policy_decide)
    return world.winning_color()


# -------------------------------------------------------------- evaluation


# Actions that end a turn plan: the outcome after them is random (or it is
# somebody else's move), so the plan is not carried on past them.
_PLAN_STOP = {
    ActionType.END_TURN,
    ActionType.ROLL,
    ActionType.BUY_DEVELOPMENT_CARD,
}


def _turn_goes_on(world, action):
    """After ``action`` (already executed on ``world``), may the plan go on?
    Not after a random outcome: dice, a dev-card draw or a stolen card.
    Monopoly is fine: what it takes is public (the bank and the viewer's hand
    are known, so the opponents' total of that resource is too)."""
    if world.winning_color() is not None or action.action_type in _PLAN_STOP:
        return False
    return not (action.action_type == ActionType.MOVE_ROBBER and action.value[1] is not None)


def continue_turn(world, viewer, max_steps=20, on_step=None, on_stop=None):
    """Plays ``viewer``'s own turn on ``world`` (a sampled copy, changed in
    place) with the value-bot policy, until it would end the turn, roll, buy a
    development card (random draw), steal from someone (random card), or the
    game is over. Follow-up prompts of the viewer's own actions that need no
    randomness (robber after a Knight, free roads) are played too.

    Returns the executed actions. ``on_step(world, action)``, when given, is
    called just before each action is executed (to describe it in place).
    ``on_stop(world, action)`` gets the random action (roll, development card)
    the turn stopped at; it is not executed."""
    done = []
    for _ in range(max_steps):
        if world.winning_color() is not None:
            break
        state = world.state
        if state.current_color() != viewer:
            break
        if state.current_prompt not in (ActionPrompt.PLAY_TURN, ActionPrompt.MOVE_ROBBER):
            break
        actions = world.playable_actions
        if not actions:
            break
        player = _policy[viewer]
        action = _policy_decide(player, world, actions)
        if action.action_type in _PLAN_STOP:
            if on_stop and action.action_type != ActionType.END_TURN:
                on_stop(world, action)
            break
        if on_step:
            on_step(world, action)
        world.execute(action, validate_action=False)
        done.append(action)
        if not _turn_goes_on(world, action):
            break
    return done


_PLAN_PAYOFF = {
    ActionType.BUILD_ROAD,
    ActionType.BUILD_SETTLEMENT,
    ActionType.BUILD_CITY,
    ActionType.BUY_DEVELOPMENT_CARD,
    ActionType.PLAY_KNIGHT_CARD,
    ActionType.PLAY_MONOPOLY,
    ActionType.PLAY_YEAR_OF_PLENTY,
    ActionType.PLAY_ROAD_BUILDING,
}


def trim_plan(steps, texts=None):
    """Cuts trailing bank/port trades that no build, buy or play follows (a
    trade for nothing is noise). The first step always stays."""
    n = len(steps)
    while n > 1 and steps[n - 1].action_type == ActionType.MARITIME_TRADE:
        n -= 1
    return (steps[:n], texts[:n]) if texts is not None else steps[:n]


def plan_for(game, viewer, action, seed, describe=None):
    """``action`` followed by what the viewer's policy would do with the rest
    of the turn, on a world sampled for ``viewer`` (no hidden information).
    A random action the turn stops at (roll, development card) is the last
    step, not executed. Trailing trades that lead to nothing are cut.
    With ``describe(game, action) -> text`` the plan is returned as texts
    worked out on the world each step is played in."""
    world = sample_world(game, viewer, random.Random(seed))
    texts = []
    steps = [action]
    if describe:
        texts.append(describe(world, action))
    world.execute(action, validate_action=False)
    if _turn_goes_on(world, action):

        stopped = []
        steps += continue_turn(
            world,
            viewer,
            on_step=(lambda w, a: texts.append(describe(w, a))) if describe else None,
            on_stop=lambda w, a: stopped.append((a, describe(w, a) if describe else None)),
        )
        for a, text in stopped:
            steps.append(a)
            if describe:
                texts.append(text)
    return trim_plan(steps, texts) if describe else trim_plan(steps)


PREFILTER = 30


def plan_seed_for(analysis_seed, index):
    """Seed of the world a decision's plans are shown on (not drawn from the
    review's rng, so plans don't change which worlds are simulated)."""
    return random.Random(f"plan-{analysis_seed}-{index}").getrandbits(64)


_BUILD_TYPES = (ActionType.BUILD_CITY, ActionType.BUILD_SETTLEMENT, ActionType.BUILD_ROAD)
_PLAY_TYPES = (
    ActionType.PLAY_KNIGHT_CARD,
    ActionType.PLAY_MONOPOLY,
    ActionType.PLAY_YEAR_OF_PLENTY,
    ActionType.PLAY_ROAD_BUILDING,
)
BUY_DRAWS = 4  # reseeded dev-card draws a buy is averaged over


STEAL_DRAWS = 4  # seeded stolen cards a steal is averaged over


def _own_copy(world, seed):
    """A copy of ``world`` with its own random stream. ``Game.copy`` shares
    ``state.random``, so without this every candidate would draw the next
    card from one stream (each steal stealing something else)."""
    w = world.copy()
    w.state.random = random.Random(seed)
    return w


def _is_steal(a):
    return a.action_type == ActionType.MOVE_ROBBER and a.value[1] is not None


def _end_state(world, viewer):
    """What a continuation leaves the viewer with: buildings and hand."""
    state = world.state
    buildings = tuple(sorted((k.value if hasattr(k, "value") else str(k), tuple(sorted(map(str, v))))
                             for k, v in state.buildings_by_color[viewer].items()))
    return buildings, tuple(get_player_freqdeck(state, viewer))


def _score_candidate(world, viewer, a):
    """(value, end state, steps) of ``a`` and the rest of the viewer's turn on
    the sampled ``world``. A development-card buy is random, so it is the mean
    over BUY_DRAWS reseeded draws from the (sampled) deck."""
    if a.action_type == ActionType.BUY_DEVELOPMENT_CARD:
        total = 0.0
        for k in range(BUY_DRAWS):
            w = _own_copy(world, f"draw-{k}")
            random.Random(f"draw-{k}").shuffle(w.state.development_listdeck)
            w.execute(a, validate_action=False)
            continue_turn(w, viewer)
            total += _value_fn(w, viewer)
        return total / BUY_DRAWS, None, 1, []
    if _is_steal(a):
        # The stolen card is random: mean over STEAL_DRAWS seeded draws, the
        # same draws for every steal candidate.
        total = 0.0
        for k in range(STEAL_DRAWS):
            w = _own_copy(world, f"steal-{k}")
            w.execute(a, validate_action=False)
            total += _value_fn(w, viewer)
        return total / STEAL_DRAWS, None, 1, []
    w = _own_copy(world, "move")
    w.execute(a, validate_action=False)
    done = []
    if _turn_goes_on(w, a):
        done = continue_turn(w, viewer)
    return _value_fn(w, viewer), _end_state(w, viewer), 1 + len(done), done


def pick_candidates(game, viewer, played, rng, max_candidates=None):
    """The moves to compare. Each is scored by the value function after the
    move and the rest of the viewer's turn (``continue_turn``), so "trade, then
    build a city" can beat moves that look better one ply ahead.

    The pool always holds: the played move, the best-scored move, ending the
    turn, buying a development card, the best build of each kind and the best
    play of each development card (in that priority when slots run short); the
    rest is filled by score. Moves whose continuation ends in the same state
    (buildings and hand) are one candidate (the shortest plan), and a bank/port
    trade is only kept once per resource given unless a build, buy or play
    follows it."""
    max_candidates = max_candidates or MAX_CANDIDATES
    actions = list(game.playable_actions)
    if len(actions) <= max_candidates:
        return actions
    # Rank on a sampled world so the ranking can't peek either.
    world = sample_world(game, viewer, random.Random(rng.getrandbits(64)))
    one_ply = []
    for a in actions:
        draws = STEAL_DRAWS if _is_steal(a) else 1
        total = 0.0
        for k in range(draws):
            w = _own_copy(world, f"steal-{k}")
            w.execute(a, validate_action=False)
            total += _value_fn(w, viewer)
        one_ply.append((total / draws, a))
    one_ply.sort(key=lambda x: x[0], reverse=True)
    pool = [a for _, a in one_ply[:PREFILTER]]
    always = (ActionType.MARITIME_TRADE, ActionType.END_TURN, ActionType.BUY_DEVELOPMENT_CARD) + _BUILD_TYPES + _PLAY_TYPES
    for a in actions:
        if a not in pool and (a.action_type in always or a == played):
            pool.append(a)
    scored = []  # (value, action, end state, steps, pays off)
    for a in pool:
        value, end, steps, done = _score_candidate(world, viewer, a)
        pays = any(x.action_type in _PLAN_PAYOFF for x in done)
        scored.append((value, a, end, steps, pays))
    scored.sort(key=lambda x: x[0], reverse=True)
    kept, seen, gave = [], {}, set()  # seen: end state -> (steps, action) of the kept one
    for value, a, end, steps, pays in scored:
        if a != played and a.action_type == ActionType.MARITIME_TRADE and not pays:
            if a.value[0] in gave:
                continue
            gave.add(a.value[0])
        if end is not None and end in seen:
            old_steps, old = seen[end]
            if a != played and (old == played or old_steps <= steps):
                continue  # same outcome as a kept move with a shorter plan (or the played one)
            kept = [k for k in kept if k[1] != old]  # this one is the shorter plan / the played move
        if end is not None:
            seen[end] = (steps, a)
        kept.append((value, a, end))
    order = [a for _, a, _ in kept]
    forced = ([played] if played is not None else []) + [order[0]]
    for t in (ActionType.END_TURN, ActionType.BUY_DEVELOPMENT_CARD):
        forced += [a for a in order if a.action_type == t][:1]
    for t in _BUILD_TYPES + _PLAY_TYPES:
        forced += [a for a in order if a.action_type == t][:1]
    top = []
    for a in forced + order:
        if a not in top and len(top) < max_candidates:
            top.append(a)
    return top


def _one_world(args):
    game, viewer, candidates, seed = args
    result = []
    for a in candidates:
        world = sample_world(game, viewer, random.Random(seed))
        world.execute(a, validate_action=False)
        result.append(playout(world) == viewer)
    return result


_pool = None

# Who plays the sampled worlds out: Catanatron's value bot in Python or in its
# Rust port (rust/, built with `python rust/build.py`), or PeterLP123's planner
# inside catan_pl (planner_bridge.py; 1 vs 1 only). Worlds are sampled in
# Python either way.
ENGINES = ("python", "rust", "planner")


def default_engine():
    """What reviews use unless told otherwise: Rust when it has been built."""
    return "rust" if importlib.util.find_spec("catan_rs") else "python"


def estimate(game, viewer, candidates, n_worlds, rng, workers=1, return_worlds=False, engine="python"):
    """Win rate per candidate. Each world (and its dice) is shared by all
    candidates, so differences come from the move, not from luck."""
    global _pool
    if engine not in ENGINES:
        raise ValueError(f"unknown engine {engine!r}")
    jobs = [(game, viewer, candidates, rng.getrandbits(64)) for _ in range(n_worlds)]
    if engine == "planner":
        import planner_bridge

        if not planner_bridge.supports(game):
            # 1 vs 1 only: other games are played out by the value bot.
            return estimate(game, viewer, candidates, n_worlds, rng, workers, return_worlds,
                            "rust" if default_engine() == "rust" else "python")
        seeds = [job[3] for job in jobs]
        worlds = (sample_world(game, viewer, random.Random(seed)) for seed in seeds)
        results = planner_bridge.wins(worlds, viewer, candidates, seeds, PLAYOUT_TURN_CAP, workers)
    elif engine == "rust":
        import rust_bridge  # only needed, and only built, for this engine

        seeds = [job[3] for job in jobs]
        worlds = (sample_world(game, viewer, random.Random(seed)) for seed in seeds)
        results = rust_bridge.wins(worlds, viewer, candidates, seeds, PLAYOUT_TURN_CAP, workers)
    elif workers > 1:
        if _pool is None:
            _pool = multiprocessing.get_context("fork" if "fork" in multiprocessing.get_all_start_methods() else "spawn").Pool(workers)
        results = _pool.map(_one_world, jobs)
    else:
        results = map(_one_world, jobs)
    results = list(results)
    wins = [0] * len(candidates)
    for r in results:
        for i, won in enumerate(r):
            wins[i] += won
    rates = {a: wins[i] / n_worlds for i, a in enumerate(candidates)}
    if return_worlds:
        per_world = {a: [r[i] for r in results] for i, a in enumerate(candidates)}
        return rates, per_world
    return rates


# A "best" move is only shown (star, plan) when it beats the played move by more
# than BEST_Z paired standard errors; otherwise it is mostly noise.
BEST_Z = 2.0


def clearly_better(loss, stderr):
    """Is the best move really better than the played one (loss > BEST_Z * se)?"""
    return loss > BEST_Z * stderr


def pair_resolved(mean, se, z):
    """The stop rule for one pair: clearly different, or clearly about equal."""
    return mean > z * se or (abs(mean) < 0.03 and se < 0.015)


def estimate_adaptive(
    game, viewer, candidates, rng, workers=1, start=32, step=32, cap=256, z=2.0, engine="python", played=None
):
    """Like estimate(), but adds worlds only while the answer is unclear: stop
    once the leading move is ahead of the runner-up by more than ``z`` times
    the (paired) noise, the position is decided, or ``cap`` worlds are used.
    With ``played``, the leader against that move must be resolved too.
    Returns (rates, per_world, worlds used)."""
    per_world = {a: [] for a in candidates}
    n, batch = 0, min(start, cap)
    while True:
        _, more = estimate(game, viewer, candidates, batch, rng, workers, return_worlds=True, engine=engine)
        for a in candidates:
            per_world[a].extend(more[a])
        n += batch
        rates = {a: sum(per_world[a]) / n for a in candidates}
        if len(candidates) < 2 or n >= cap:
            return rates, per_world, n
        first, second = sorted(candidates, key=lambda a: rates[a], reverse=True)[:2]
        diffs = [b - s for b, s in zip(per_world[first], per_world[second])]
        m = sum(diffs) / n
        se = math.sqrt(sum((d - m) ** 2 for d in diffs) / max(1, n - 1) / n)
        best = rates[first]
        if best < 0.02 or best > 0.98:
            return rates, per_world, n
        if m > z * se or (abs(m) < 0.03 and se < 0.015):
            ok = True
            if played in per_world and played not in (first, second) and first != played:
                d2 = [b - s for b, s in zip(per_world[first], per_world[played])]
                m2 = sum(d2) / n
                se2 = math.sqrt(sum((d - m2) ** 2 for d in d2) / max(1, n - 1) / n)
                ok = pair_resolved(m2, se2, z)
            if ok:
                return rates, per_world, n
        batch = min(step, cap - n)


def label_for(loss, stderr):
    """Label from the same noise-adjusted loss as accuracy(): a loss inside
    ACC_K standard errors is not called a mistake."""
    if loss <= 0:
        return "Best"
    adj = loss - ACC_K * stderr
    for limit, name in LABELS:
        if adj <= limit:
            return name
    return "Blunder"


# Accuracy, tuned on the strength ladder (night/ladder/tune_acc.py: 50 Colonist
# 1v1 games, RED = Random / value bot with 50% and 12% random moves / value bot /
# AlphaBeta). Per move: 100*exp(-loss_adj/ACC_SCALE), where loss_adj subtracts
# ACC_K standard errors (the best of several noisy rates is biased up). A game:
# the mean weighted by stakes (spread of the option rates), so decisions where
# every move is about as good count little. Ladder means: 34 / 50 / 62 / 67 / 74.
ACC_K = 1.0
ACC_SCALE = 0.08
MIN_STAKES = 0.02


def accuracy(loss, stderr=0.0):
    """Accuracy of one move from its loss in win chance (0..1)."""
    adj = max(0.0, loss - ACC_K * stderr)
    return 100.0 * math.exp(-adj / ACC_SCALE)


def stakes(rates):
    """How much this decision could matter: best minus worst option rate."""
    rates = list(rates)
    return max(rates) - min(rates) if rates else 0.0


def game_accuracy(moves):
    """Accuracy over a game from (accuracy, stakes) pairs; None when no
    decision mattered."""
    used = [(a, w) for a, w in moves if a is not None and w is not None and w >= MIN_STAKES - 1e-9]  # epsilon: 2/100 must count, as on the page
    if not used:
        return None
    return sum(a * w for a, w in used) / sum(w for _, w in used)


# -------------------------------------------------------------- game flow


def make_players(reviewed_bot=None):
    from catanatron.players.weighted_random import WeightedRandomPlayer

    reviewed_bot = reviewed_bot or WeightedRandomPlayer
    return [
        reviewed_bot(Color.RED),
        ValueFunctionPlayer(Color.BLUE),
        ValueFunctionPlayer(Color.WHITE),
        ValueFunctionPlayer(Color.ORANGE),
    ]


def normalize(action, playable):
    """The log stores some actions in more detail than the choice the player
    had (e.g. which dev card was drawn)."""
    if action in playable:
        return action
    return next(
        (a for a in playable if a.action_type == action.action_type and a.value is None),
        action,
    )


def review(
    replay,
    records,
    viewer,
    n_worlds,
    analysis_seed,
    workers=1,
    on_moment=None,
    reviewed=None,
    done=None,
    method="fixed",
    adaptive=None,
    max_candidates=None,
    engine="python",
):
    """Replay ``records`` on ``replay`` (a fresh game with the same map and
    seating) and review ``viewer``'s decisions.

    ``method`` is "fixed" (``n_worlds`` worlds at every decision) or
    "adaptive" (see estimate_adaptive; ``adaptive`` holds its start, step,
    cap and z). ``engine`` is who plays the worlds out (see ENGINES);
    ``workers`` is then its number of processes or threads."""
    rng = random.Random(analysis_seed)
    moments = []
    for index, record in enumerate(records):
        action = record.action
        if (
            action.color == viewer
            and (reviewed is None or is_main(action, replay.playable_actions, reviewed))
            and len(replay.playable_actions) > 1
            # Offers come from the demo's trade driver, not from the engine's
            # list of choices, so there is nothing to compare them with yet.
            and normalize(action, replay.playable_actions) in replay.playable_actions
        ):
            action = normalize(action, replay.playable_actions)
            if done and index in done:
                # Resumed run: this decision was reviewed before a restart.
                moments.append(done[index])
                replay.execute(record.action, validate_action=False, action_record=record)
                continue
            t0 = time.time()
            candidates = pick_candidates(replay, viewer, action, rng, max_candidates)
            if method == "adaptive":
                rates, per_world, used = estimate_adaptive(
                    replay, viewer, candidates, rng, workers, engine=engine, played=action, **(adaptive or {})
                )
            else:
                used = n_worlds
                rates, per_world = estimate(
                    replay, viewer, candidates, n_worlds, rng, workers, return_worlds=True, engine=engine
                )
            # On a tie, the played move counts as best.
            ranked = sorted(rates, key=lambda a: (rates[a], a == action), reverse=True)
            best = ranked[0]
            p_best, p_played = rates[best], rates[action]
            loss = p_best - p_played
            # Paired: both moves were played in the same worlds, so the noise
            # on the difference is measured per world.
            diffs = [b - p for b, p in zip(per_world[best], per_world[action])]
            mean = sum(diffs) / used
            var = sum((d - mean) ** 2 for d in diffs) / max(1, used - 1)
            stderr = math.sqrt(var / used)
            # When no move wins in the simulations, the game was already
            # decided and there is nothing to learn from comparing moves.
            decided = p_best < 0.02 or p_played > 0.98
            label = "Decided" if decided else label_for(loss, stderr)
            plan_seed = plan_seed_for(analysis_seed, index)
            moment = {
                "plan_seed": plan_seed,
                "index": index,
                "turn": replay.state.num_turns,
                "played": action,
                "best": best,
                "clear": clearly_better(loss, stderr),
                "candidates": [(a, rates[a]) for a in ranked],
                "played_win": p_played,
                "best_win": p_best,
                "loss": loss,
                "label": label,
                "accuracy": None if decided else accuracy(loss, stderr),
                "stakes": stakes(rates.values()),
                "seconds": round(time.time() - t0, 1),
                "worlds": used,
                # Raw paired results, in the order of "candidates": world i is
                # the same sampled world for every candidate.
                "raw": ["".join("1" if w else "0" for w in per_world[a]) for a in ranked],
                "stderr": stderr,
                "n_candidates_total": len(replay.playable_actions),
            }
            moments.append(moment)
            if on_moment:
                on_moment(moment)
        replay.execute(record.action, validate_action=False, action_record=record)
    return moments
