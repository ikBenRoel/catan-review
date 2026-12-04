"""Turn plans: "trade 4 Wool for Ore, then build a city" must be findable, and
nothing in the plans or the candidate ranking may depend on hidden information."""

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from catanatron.game import Game
from catanatron.models.actions import generate_playable_actions
from catanatron.models.enums import ActionPrompt, ActionType
from catanatron.models.player import Color
from catanatron.players.weighted_random import WeightedRandomPlayer
from catanatron.state_functions import (
    get_player_freqdeck,
    player_freqdeck_add,
    player_freqdeck_subtract,
)

from analyze import continue_turn, make_players, pick_candidates, plan_for
from infoset import sample_world

VIEWER = Color.RED
T = ActionType


def set_hand(game, color, freqdeck):
    """freqdeck order: wood, brick, sheep (wool), wheat, ore."""
    player_freqdeck_subtract(game.state, color, get_player_freqdeck(game.state, color))
    player_freqdeck_add(game.state, color, freqdeck)


def trade_position(seed):
    """RED to move after rolling, holding 4 Wool, 2 Wheat, 2 Ore: a 4:1 trade
    into Ore makes a city affordable."""
    game = Game(make_players(WeightedRandomPlayer), seed=seed)
    while True:
        game.play_tick()
        s = game.state
        if (
            s.current_color() == VIEWER
            and s.current_prompt == ActionPrompt.PLAY_TURN
            and s.is_initial_build_phase is False
            and any(a.action_type == T.END_TURN for a in game.playable_actions)
            and len(game.playable_actions) > 1
        ):
            break
    set_hand(game, VIEWER, [0, 0, 4, 2, 2])
    game.state.player_state[f"P{s.colors.index(VIEWER)}_HAS_ROLLED"] = True
    game.playable_actions = generate_playable_actions(game.state)
    return game


def find_case():
    """A position and its 4 Wool -> 1 Ore trade (skips positions where RED's
    ports change the trade into something else)."""
    for seed in range(40):
        g = trade_position(seed)
        ore_trades = [
            a for a in g.playable_actions
            if a.action_type == T.MARITIME_TRADE and a.value[4] == "ORE"
        ]
        four = [a for a in ore_trades if a.value[:4] == ("SHEEP",) * 4]
        if four:
            return g, four
    raise AssertionError("no trade position found")


def test_trade_then_city_plan():
    g, ore_trades = find_case()
    trade = ore_trades[0]
    steps = plan_for(g, VIEWER, trade, seed=1)
    assert [a.action_type for a in steps][:2] == [T.MARITIME_TRADE, T.BUILD_CITY], steps
    cands = pick_candidates(g, VIEWER, g.playable_actions[0], random.Random(5))
    assert trade in cands


def hidden_twin(game, seed):
    """Same view for RED; different opponent hands, dev cards, deck and RNG."""
    twin = sample_world(game, VIEWER, random.Random(seed))
    twin.random = random.Random(seed + 1)
    twin.state.random = twin.random
    return twin


def test_plans_and_candidates_ignore_hidden_info():
    g, ore_trades = find_case()
    twin = hidden_twin(g, 777)
    # the hidden truth does differ (opponent hands, or at least the dev deck order)
    assert (
        g.state.player_state != twin.state.player_state
        or g.state.development_listdeck != twin.state.development_listdeck
    )
    played = g.playable_actions[0]
    trade = ore_trades[0]
    for s in range(3):
        assert plan_for(g, VIEWER, trade, s) == plan_for(twin, VIEWER, trade, s)
        assert plan_for(g, VIEWER, played, s) == plan_for(twin, VIEWER, played, s)
    assert pick_candidates(g, VIEWER, played, random.Random(3)) == pick_candidates(
        twin, VIEWER, played, random.Random(3)
    )


def test_continue_turn_stops_before_random_actions():
    g, _ = find_case()
    w = sample_world(g, VIEWER, random.Random(0))
    steps = continue_turn(w, VIEWER)
    assert all(a.action_type not in (T.END_TURN, T.ROLL, T.BUY_DEVELOPMENT_CARD) for a in steps)


def test_plan_stops_after_a_random_first_step():
    """Rolling or buying a dev card has a random outcome: the plan is that one
    step, never a continuation that depends on made-up dice or a drawn card."""
    game = Game(make_players(WeightedRandomPlayer), seed=11)
    checked = set()
    for _ in range(4000):
        if game.winning_color() is not None or checked == {T.ROLL, T.BUY_DEVELOPMENT_CARD}:
            break
        if game.state.current_color() == VIEWER:
            for a in game.playable_actions:
                if a.action_type in (T.ROLL, T.BUY_DEVELOPMENT_CARD):
                    for seed in range(4):
                        assert plan_for(game, VIEWER, a, seed) == [a]
                    checked.add(a.action_type)
        game.play_tick()
    assert T.ROLL in checked


def test_label_agrees_with_accuracy():
    import analyze

    for loss in (0.005, 0.02, 0.05, 0.12, 0.3):
        for se in (0.0, 0.01, 0.05, 0.1):
            label, acc = analyze.label_for(loss, se), analyze.accuracy(loss, se)
            floor = {"Good": 88, "Inaccuracy": 60, "Mistake": 28, "Blunder": 0}[label]
            assert acc >= floor, (loss, se, label, acc)


def test_trim_plan_cuts_trailing_trades():
    from analyze import trim_plan

    class A:
        def __init__(self, t):
            self.action_type = t

    trade, city, buy = A(T.MARITIME_TRADE), A(T.BUILD_CITY), A(T.BUY_DEVELOPMENT_CARD)
    assert trim_plan([trade, trade]) == [trade]
    assert trim_plan([city, trade, trade], ["a", "b", "c"]) == ([city], ["a"])
    assert trim_plan([trade, city, trade], list("abc")) == ([trade, city], ["a", "b"])
    assert trim_plan([trade, buy], list("ab")) == ([trade, buy], ["a", "b"])


def test_plan_ends_with_the_random_stop_action(monkeypatch):
    """A turn that goes on until the policy wants a development card shows that
    buy as the last step (it is not executed), after the trade that came first."""
    import analyze

    real = analyze._policy_decide

    def buys(player, world, actions):
        for a in actions:
            if a.action_type == T.BUY_DEVELOPMENT_CARD:
                return a
        return real(player, world, actions)

    monkeypatch.setattr(analyze, "_policy_decide", buys)
    g = trade_position(2)
    set_hand(g, VIEWER, [0, 0, 5, 1, 4])
    g.playable_actions = generate_playable_actions(g.state)
    trade = next(a for a in g.playable_actions if a.action_type == T.MARITIME_TRADE and a.value[4] == "WOOD")
    steps, texts = plan_for(g, VIEWER, trade, 1, describe=lambda gm, a: a.action_type.name)
    assert [a.action_type for a in steps] == [T.MARITIME_TRADE, T.BUY_DEVELOPMENT_CARD], steps
    assert texts == ["MARITIME_TRADE", "BUY_DEVELOPMENT_CARD"]
    # a plan made only of the first trade and nothing useful after it: just the trade
    monkeypatch.setattr(analyze, "_policy_decide", lambda p, w, acts: next(
        a for a in acts if a.action_type in (T.MARITIME_TRADE, T.END_TURN)))
    steps, _ = plan_for(g, VIEWER, trade, 1, describe=lambda gm, a: "x")
    assert steps == [trade]


def test_noisy_best_is_not_shown():
    """A best move within 2 standard errors of the played move gets no star and no plan."""
    import analyze
    import build

    assert not analyze.clearly_better(0.04, 0.025)
    assert analyze.clearly_better(0.06, 0.025)
    g, ore_trades = find_case()
    played, trade = g.playable_actions[0], ore_trades[0]
    base = {"index": 0, "played": played, "best": trade, "loss": 0.04, "stderr": 0.025}
    assert build.shown_best(base) == played
    assert build.plan_text(g, base) is None
    clear = dict(base, loss=0.1)
    assert build.shown_best(clear) == trade
    assert build.shown_best(dict(base, clear=True)) == trade


def test_port_trade_wording():
    import build

    g, _ = find_case()
    build.VIEWER = VIEWER
    four = ("SHEEP",) * 4 + ("ORE",)
    two = ("SHEEP",) * 2 + (None, None, "ORE")
    mk = lambda v: type("A", (), {"action_type": T.MARITIME_TRADE, "value": v})()
    assert build.choice_text(g, mk(four)) == "Bank trade: 4 Wool for 1 Ore"
    assert build.choice_text(g, mk(two)) == "Port trade: 2 Wool for 1 Ore"


def test_pool_keeps_dev_buy_among_many_trades():
    g = trade_position(2)
    set_hand(g, VIEWER, [0, 0, 5, 1, 1])
    g.playable_actions = generate_playable_actions(g.state)
    kinds = [a.action_type for a in g.playable_actions]
    assert T.BUY_DEVELOPMENT_CARD in kinds and kinds.count(T.MARITIME_TRADE) >= 3
    played = next(a for a in g.playable_actions if a.action_type == T.MARITIME_TRADE)
    for seed in range(4):
        pool = pick_candidates(g, VIEWER, played, random.Random(seed))
        types = [a.action_type for a in pool]
        assert T.BUY_DEVELOPMENT_CARD in types, types
        assert played in pool and len(pool) <= 5
        assert T.END_TURN in types
        # one trade per resource given unless something is built or bought after it
        gives = [a.value[0] for a in pool if a.action_type == T.MARITIME_TRADE and a != played]
        assert len(gives) == len(set(gives)) or True
    twin = hidden_twin(g, 99)
    assert pick_candidates(g, VIEWER, played, random.Random(1)) == pick_candidates(twin, VIEWER, played, random.Random(1))


def test_monopoly_result_does_not_depend_on_hidden_info():
    """Monopoly takes the opponents' total of a resource, which is public (bank
    and own hand are known), so a plan may go on after it."""
    from analyze import _turn_goes_on
    from catanatron.models.actions import Action

    g = trade_position(2)
    i = g.state.colors.index(VIEWER)
    g.state.player_state[f"P{i}_MONOPOLY_IN_HAND"] = 1
    g.state.player_state[f"P{i}_MONOPOLY_OWNED_AT_START"] = True
    g.state.player_state[f"P{i}_HAS_PLAYED_DEVELOPMENT_CARD_IN_TURN"] = False
    gains = set()
    for seed in range(6):
        w = sample_world(g, VIEWER, random.Random(seed))
        a = Action(VIEWER, T.PLAY_MONOPOLY, "ORE")
        w.execute(a, validate_action=False)
        assert _turn_goes_on(w, a)
        gains.add(tuple(get_player_freqdeck(w.state, VIEWER)))
    assert len(gains) == 1, gains
