"""The Rust engine against the Python engine. Skipped when it isn't built
(python rust/build.py). review/reference/compare.py is the long version."""

import os
import random
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), os.pardir))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), os.pardir, "reference"))

catan_rs = pytest.importorskip("catan_rs")

from common import load_positions  # noqa: E402
from infoset import sample_world  # noqa: E402
from rust_bridge import snapshot  # noqa: E402


@pytest.fixture(scope="module")
def positions():
    return load_positions()


def test_positions_transfer_field_by_field(positions):
    for entry, game in positions:
        for g in (game, sample_world(game, game.state.current_color(), random.Random(1))):
            expected = snapshot(g)
            got = catan_rs.Game(expected).snapshot()
            for key in expected:
                assert got[key] == expected[key], (entry, key)
            assert got.keys() == expected.keys()


def test_saved_games_replay_the_same():
    from compare import replay_saved

    for path in ("games/1v1_103.pkl", "games/game_22.pkl"):
        replay_saved(path)


def test_random_games_follow_the_same_rules():
    from compare import random_game

    for seed in range(20):
        random_game(seed)


def test_value_bot_plays_the_same_games():
    from compare import bot_game

    for number in range(0, 278, 25):
        bot_game((number, 1))
