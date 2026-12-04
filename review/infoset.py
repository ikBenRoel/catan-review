"""Build a game that a player *could* be in, using only what that player
could know at that moment. Everything the analyzer simulates starts from such
a sampled world, never from the real game state.

A plain ``game.copy()`` in Catanatron leaks:
  1. RNG: the copy shares the real game's RNG, so the real future dice rolls
     and steals would be simulated.
  2. Development deck: kept in its real shuffled order, so a simulated
     "buy dev card" would draw the card that really came next.
  3. Opponents' dev cards in hand (including hidden victory point cards).
  4. Which opponent holds which resource cards.
  5. The action log: which card an opponent drew when buying a dev card
     (stored in the action itself too), and steals that did not involve
     the viewer.

What stays (public, or the viewer's own information): the board, buildings,
roads, robber, public victory points, played dev cards, how many cards each
player holds, the bank (visible on Colonist), and the viewer's own hand and
dev cards.

Resource hands: the bank and the viewer's hand are visible, so the combined
resources of all opponents are public. Only how those cards are split between
opponents is hidden, so the combined pool is redistributed at random while
each opponent keeps their public card count. Card tracking from the log (who
got what from rolls) could narrow this further; that's a later step.
"""

import random

from catanatron.models.enums import (
    RESOURCES,
    DEVELOPMENT_CARDS,
    VICTORY_POINT,
    ActionRecord,
    ActionType,
)
from catanatron.state_functions import player_key

PLAYABLE_DEV_CARDS = ["KNIGHT", "MONOPOLY", "YEAR_OF_PLENTY", "ROAD_BUILDING"]


def _public_record(record, viewer):
    """Strip the result of an action log entry when the viewer couldn't see it."""
    action = record.action
    if action.action_type == ActionType.BUY_DEVELOPMENT_CARD and action.color != viewer:
        # The drawn card is stored both in the result and in the action value.
        return ActionRecord(action=action._replace(value=None), result=None)
    if action.action_type == ActionType.MOVE_ROBBER:
        robbed_color = action.value[1]
        if viewer not in (action.color, robbed_color):
            return ActionRecord(action=action, result=None)
    if action.action_type == ActionType.DISCARD_RESOURCE and action.color != viewer:
        # Colonist shows discards publicly; keep it conservative anyway.
        return ActionRecord(action=action, result=None)
    return record


def bought_this_turn(state, color):
    """Development cards ``color`` has bought since the last END_TURN (public)."""
    n = 0
    for record in reversed(state.action_records):
        if record.action.action_type == ActionType.END_TURN:
            break
        if record.action.color == color and record.action.action_type == ActionType.BUY_DEVELOPMENT_CARD:
            n += 1
    return n


def sample_world(game, viewer, rng: random.Random):
    """Return an independent game copy where all information hidden from
    ``viewer`` is re-sampled with ``rng``.

    Two games that look the same to ``viewer`` give the same world for the
    same ``rng`` seed (pools are sorted before shuffling). tests/test_no_leak.py
    checks this.
    """
    world = game.copy()
    world.seed = None
    world.random = rng
    state = world.state
    state.random = rng
    ps = state.player_state

    opponents = [c for c in state.colors if c != viewer]
    keys = {c: player_key(state, c) for c in opponents}

    # Dev cards: the deck plus every opponent's unplayed cards form one pool.
    dev_pool = list(state.development_listdeck)
    dev_counts = {}
    for color, k in keys.items():
        count = 0
        for card in DEVELOPMENT_CARDS:
            n = ps[f"{k}_{card}_IN_HAND"]
            dev_pool.extend([card] * n)
            count += n
            ps[f"{k}_{card}_IN_HAND"] = 0
        dev_counts[color] = count
    dev_pool.sort()
    # The game is still going, so no opponent can hold enough hidden victory
    # point cards to have won already: deal again until that is true.
    while True:
        deck = list(dev_pool)
        rng.shuffle(deck)
        hands = {c: [deck.pop() for _ in range(dev_counts[c])] for c in keys}
        if all(
            ps[f"{k}_VICTORY_POINTS"] >= world.vps_to_win  # public: nothing to redeal
            or ps[f"{k}_VICTORY_POINTS"] + hands[c].count(VICTORY_POINT) < world.vps_to_win
            for c, k in keys.items()
        ):
            break
    dev_pool = deck
    for color, k in keys.items():
        for card in hands[color]:
            ps[f"{k}_{card}_IN_HAND"] += 1
        ps[f"{k}_ACTUAL_VICTORY_POINTS"] = (
            ps[f"{k}_VICTORY_POINTS"] + ps[f"{k}_{VICTORY_POINT}_IN_HAND"]
        )
        # A card bought this turn can't be played this turn. The number bought
        # is public (the log shows the buy, not the card); which of the dealt
        # cards are the new ones is random.
        fresh = hands[color][:]
        rng.shuffle(fresh)
        fresh = fresh[: bought_this_turn(state, color)]
        for card in PLAYABLE_DEV_CARDS:
            ps[f"{k}_{card}_OWNED_AT_START"] = ps[f"{k}_{card}_IN_HAND"] > fresh.count(card)
    state.development_listdeck = dev_pool

    # Resources: redistribute the opponents' combined cards, same counts each.
    # During an open trade some cards are public: the offering player must
    # hold what they offer, and a player who accepted must hold what was asked.
    reserved = {c: [0] * len(RESOURCES) for c in opponents}
    if state.is_resolving_trade:
        offered, asked = state.current_trade[:5], state.current_trade[5:10]
        offerer = state.colors[state.current_trade[10]]
        if offerer in reserved:
            reserved[offerer] = [max(a, b) for a, b in zip(reserved[offerer], offered)]
        for color, accepted in zip(state.colors, state.acceptees):
            if accepted and color in reserved:
                reserved[color] = [max(a, b) for a, b in zip(reserved[color], asked)]

    res_pool = []
    res_counts = {}
    for color, k in keys.items():
        count = 0
        for i, res in enumerate(RESOURCES):
            n = ps[f"{k}_{res}_IN_HAND"]
            free = n - reserved[color][i]
            res_pool.extend([res] * free)
            count += free
            ps[f"{k}_{res}_IN_HAND"] = reserved[color][i]
        res_counts[color] = count
    res_pool.sort()
    rng.shuffle(res_pool)
    for color, k in keys.items():
        for _ in range(res_counts[color]):
            ps[f"{k}_{res_pool.pop()}_IN_HAND"] += 1

    state.action_records = [_public_record(r, viewer) for r in state.action_records]
    return world


def viewer_fingerprint(game, viewer):
    """Everything ``viewer`` is allowed to know, as a comparable value.
    Used by the leak test."""
    state = game.state
    ps = state.player_state
    public = {}
    for color in state.colors:
        k = player_key(state, color)
        for key, value in ps.items():
            if not key.startswith(k + "_"):
                continue
            field = key[len(k) + 1 :]
            hidden = field == "ACTUAL_VICTORY_POINTS" or (
                color != viewer
                and (
                    any(field == f"{c}_IN_HAND" for c in DEVELOPMENT_CARDS + RESOURCES)
                    or field.endswith("_OWNED_AT_START")
                )
            )
            if not hidden:
                public[(color, field)] = value
        if color != viewer:
            public[(color, "num_res")] = sum(ps[f"{k}_{r}_IN_HAND"] for r in RESOURCES)
            public[(color, "num_dev")] = sum(ps[f"{k}_{d}_IN_HAND"] for d in DEVELOPMENT_CARDS)
    public["bank"] = tuple(state.resource_freqdeck)
    public["deck_size"] = len(state.development_listdeck)
    public["robber"] = state.board.robber_coordinate
    public["buildings"] = repr(sorted((str(c), dict(b)) for c, b in state.buildings_by_color.items()))
    public["turn"] = (state.num_turns, state.current_player_index, state.current_prompt)
    return public
