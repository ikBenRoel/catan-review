"""Plays the same games in the Python engine and the Rust engine and compares
them at every step.

    python compare.py rules --games 3000      # random moves: the same moves
                                              # offered and the same position
    python compare.py replay                  # the saved games, from their logs

Python uses the move order of canonical.py. Rust gets Python's dice and stolen
cards.
"""

import argparse
import glob
import multiprocessing
import os
import random
import sys
import time

from common import REVIEW, replay

import canonical

canonical.apply()

import catan_rs  # noqa: E402
from catanatron.game import Game  # noqa: E402
from catanatron.models.enums import Action, ActionPrompt, ActionType  # noqa: E402
from catanatron.models.player import Color, SimplePlayer  # noqa: E402
from catanatron.state_functions import get_player_freqdeck, player_has_rolled  # noqa: E402

from rust_bridge import encode, encode_result, record, snapshot  # noqa: E402

# How often a random player picks each kind of move: building often, so that
# games reach long roads, cut roads, armies and an empty development deck.
WEIGHT = {
    ActionType.BUILD_SETTLEMENT: 40,
    ActionType.BUILD_CITY: 30,
    ActionType.BUILD_ROAD: 10,
    ActionType.BUY_DEVELOPMENT_CARD: 8,
    ActionType.PLAY_KNIGHT_CARD: 8,
    ActionType.PLAY_YEAR_OF_PLENTY: 8,
    ActionType.PLAY_MONOPOLY: 6,
    ActionType.PLAY_ROAD_BUILDING: 8,
    ActionType.MARITIME_TRADE: 4,
    ActionType.END_TURN: 6,
    ActionType.ACCEPT_TRADE: 3,
    ActionType.CONFIRM_TRADE: 3,
}


class Different(AssertionError):
    pass


def same(game, mirror, where):
    expected, got = snapshot(game), mirror.snapshot()
    for key in expected:
        if expected[key] != got[key]:
            raise Different(f"{where}: {key}: Python {expected[key]} Rust {got[key]}")
    if mirror.winner() != (None if game.winning_color() is None else game.state.color_to_index[game.winning_color()]):
        raise Different(f"{where}: winner")


def same_actions(game, mirror, where):
    expected = [encode(game, a) for a in game.playable_actions]
    got = [(s, k, list(v)) for s, k, v in mirror.actions()]
    if expected != got:
        raise Different(f"{where}: moves: Python {expected} Rust {got}")


def random_offer(game, rng):
    """A made-up trade offer, if the player to move may make one."""
    state = game.state
    color = state.current_color()
    if state.current_prompt != ActionPrompt.PLAY_TURN or state.is_road_building or state.is_resolving_trade:
        return None
    if not player_has_rolled(state, color):
        return None
    hand = get_player_freqdeck(state, color)
    held = [i for i in range(5) if hand[i]]
    if not held:
        return None
    give = rng.choice(held)
    get = rng.choice([i for i in range(5) if i != give])
    value = [0] * 10
    value[give] = rng.randint(1, min(2, hand[give]))
    value[5 + get] = rng.randint(1, 2)
    return Action(color, ActionType.OFFER_TRADE, tuple(value))


def random_game(seed):
    """One game of random moves. Returns (steps, what happened)."""
    rng = random.Random(seed)
    colors = list(Color)[: rng.choice((2, 2, 3, 4))]
    game = Game(
        [SimplePlayer(c) for c in colors],
        seed=seed,
        vps_to_win=rng.choice((10, 15, 20)),
        discard_limit=rng.choice((7, 7, 9)),
        friendly_robber=rng.random() < 0.15,
    )
    chance = record(game, seed + 1)
    mirror = catan_rs.Game(snapshot(game))
    seen = {}
    steps = 0
    while game.winning_color() is None and steps < 3000 and game.state.num_turns < 600:
        where = f"game {seed} step {steps}"
        same_actions(game, mirror, where)
        actions = game.playable_actions
        offer = random_offer(game, rng) if rng.random() < 0.05 else None
        if offer:
            action = offer
        else:
            # first a kind of move, then one of that kind
            kinds = sorted({a.action_type for a in actions}, key=lambda k: k.value)
            kind = rng.choices(kinds, [WEIGHT.get(k, 5) for k in kinds])[0]
            action = rng.choice([a for a in actions if a.action_type == kind])
        encoded = encode(game, action)
        road_holder = game.state.board.road_color
        try:
            done = game.execute(action, validate_action=False)
        except Exception as error:  # noqa: BLE001 - the engine itself failing is worth knowing
            return steps, {f"Python engine error: {type(error).__name__}: {error}": 1}
        tape = chance.take()
        try:
            mirror.execute(encoded, tape=tape)
        except ValueError as error:
            raise Different(f"{where}: {action}: {error}") from error
        same(game, mirror, f"{where}: after {action}")
        name = action.action_type.value
        seen[name] = seen.get(name, 0) + 1
        board = game.state.board
        if board.road_color != road_holder:
            seen["longest road changed"] = seen.get("longest road changed", 0) + 1
        if board.road_color is not None and board.road_length < 5:
            seen["longest road under 5"] = seen.get("longest road under 5", 0) + 1
        steps += 1
    if game.winning_color() is not None:
        seen["games won"] = 1
    return steps, seen


def replay_saved(path):
    """A saved game replayed from its log in both engines."""
    mirror = None
    steps = 0
    for i, game, rec in replay(path):
        if mirror is None:
            mirror = catan_rs.Game(snapshot(game))
        where = f"{path} step {i}"
        same(game, mirror, where)
        same_actions(game, mirror, where)
        mirror.execute(encode(game, rec.action), result=encode_result(rec))
        steps += 1
    return steps, {}


def run(worker, jobs, processes):
    start = time.time()
    steps, seen = 0, {}
    with multiprocessing.Pool(processes) as pool:
        for n, (done, found) in enumerate(pool.imap_unordered(worker, jobs), 1):
            steps += done
            for key, value in found.items():
                seen[key] = seen.get(key, 0) + value
            if n % 500 == 0:
                print(f"  {n}/{len(jobs)} games, {steps} steps, {time.time() - start:.0f}s", flush=True)
    print(f"{len(jobs)} games, {steps} steps: no difference ({time.time() - start:.0f}s)")
    for key in sorted(seen):
        print(f"  {key}: {seen[key]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["rules", "replay"])
    ap.add_argument("--games", type=int, default=3000)
    ap.add_argument("--first", type=int, default=0)
    ap.add_argument("--processes", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    args = ap.parse_args()
    if args.what == "rules":
        run(random_game, list(range(args.first, args.first + args.games)), args.processes)
    else:
        paths = sorted(os.path.relpath(p, REVIEW) for p in glob.glob(os.path.join(REVIEW, "games", "*.pkl")))
        run(replay_saved, paths, args.processes)


if __name__ == "__main__":
    sys.exit(main())
