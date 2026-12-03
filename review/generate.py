"""Make a demo game to review.

No public log of real games can be downloaded right now (the 43,947-game
Colonist dataset is offline), so the demo plays a bot game in Catanatron:
RED stands in for a human: the value-function bot with some random moves
mixed in. Catanatron's bots never offer player trades, so this driver adds
simple 1-for-1 offers ("I need one card for a city or settlement") to get
trade decisions into the game.
"""

import random

from catanatron.game import Game, TURNS_LIMIT
from catanatron.models.player import Color
from catanatron.models.enums import Action, ActionType, ActionPrompt, RESOURCES
from catanatron.players.value import ValueFunctionPlayer
from catanatron.players.minimax import AlphaBetaPlayer
from catanatron.state_functions import get_player_freqdeck, player_key

CITY = [0, 0, 0, 2, 3]
SETTLEMENT = [1, 1, 1, 1, 0]

COLORS = [Color.RED, Color.BLUE, Color.WHITE, Color.ORANGE]


TRADE_PROMPTS = {ActionPrompt.DECIDE_TRADE, ActionPrompt.DECIDE_ACCEPTEES}


class TradingAlphaBeta(AlphaBetaPlayer):
    """Catanatron's AlphaBeta search can't expand trade answers; let the
    value function answer those."""

    def decide(self, game, playable_actions):
        if game.state.current_prompt in TRADE_PROMPTS:
            return ValueFunctionPlayer(self.color).decide(game, playable_actions)
        return super().decide(game, playable_actions)


# Game modes. "colonist" is the main mode: the rules of Colonist's ranked
# 1 vs 1. "1v1" (same, but Catanatron's default rules) and "4p" are older and
# stay, so saved games keep replaying the way they were played.
MODES = {
    "colonist": {
        "vps_to_win": 15,
        "colors": [Color.RED, Color.BLUE],
        "rules": {"discard_limit": 9, "friendly_robber": True, "dice_mode": "balanced"},
        "trades": False,
    },
    "4p": {"vps_to_win": 10, "colors": [Color.RED, Color.BLUE, Color.WHITE, Color.ORANGE]},
    "1v1": {"vps_to_win": 15, "colors": [Color.RED, Color.BLUE]},
}


def make_players(mode="4p"):
    players = [
        ValueFunctionPlayer(Color.RED, ValueFunctionPlayer.Params(epsilon=0.12)),
        TradingAlphaBeta(Color.BLUE),
        ValueFunctionPlayer(Color.WHITE),
        ValueFunctionPlayer(Color.ORANGE),
    ]
    return players[: len(MODES[mode]["colors"])]


def new_game(seed, mode="4p"):
    """A fresh game for this seed and mode. Same seed and mode give the same
    map, seating and dev deck, so a saved log can be replayed on it."""
    spec = MODES[mode]
    return Game(make_players(mode), seed=seed, vps_to_win=spec["vps_to_win"], **spec.get("rules", {}))


def trade_offer(state, color, rng):
    hand = get_player_freqdeck(state, color)
    for need in (CITY, SETTLEMENT):
        missing = [max(n - h, 0) for n, h in zip(need, hand)]
        if sum(missing) != 1:
            continue
        surplus = [h - n for n, h in zip(need, hand)]
        give = max(range(5), key=lambda i: surplus[i])
        if surplus[give] < 1:
            continue
        get = missing.index(1)
        offer = [0] * 10
        offer[give] = 1
        offer[5 + get] = 1
        return tuple(offer)
    return None


def play(seed, mode="4p"):
    rng = random.Random(seed)
    game = new_game(seed, mode)
    asked = set()
    while game.winning_color() is None and game.state.num_turns < TURNS_LIMIT:
        s = game.state
        color = s.current_color()
        key = (s.num_turns, color)
        if (
            MODES[mode].get("trades", True)
            and s.current_prompt == ActionPrompt.PLAY_TURN
            and s.player_state[f"{player_key(s, color)}_HAS_ROLLED"]
            and not s.is_resolving_trade
            and key not in asked
        ):
            asked.add(key)
            offer = trade_offer(s, color, rng)
            if offer and rng.random() < 0.7:
                game.execute(Action(color, ActionType.OFFER_TRADE, offer), validate_action=False)
                continue
        game.play_tick()
    return game
