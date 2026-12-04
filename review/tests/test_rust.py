"""The Rust engine against the Python engine. Skipped when it isn't built
(python rust/build.py). review/reference/compare.py is the long version."""

import os
import random
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), os.pardir))
REFERENCE = os.path.join(os.path.dirname(__file__), os.pardir, "reference")
sys.path.insert(0, REFERENCE)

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


def test_playouts_do_not_depend_on_the_number_of_threads(positions):
    jobs = []
    for entry, game in positions[::20]:
        world = sample_world(game, game.state.current_color(), random.Random(3))
        mirror = catan_rs.Game(snapshot(world))
        jobs.append((snapshot(world), mirror.actions()[:3], 7))
    one = catan_rs.playouts(jobs, 250, 1)
    assert one == catan_rs.playouts(jobs, 250, 4)
    assert [len(r) for r in one] == [len(candidates) for _, candidates, _ in jobs]
    assert any(winner >= 0 for r in one for winner, _ in r)


def test_noisy_playouts_off_by_default_and_same_shape(positions):
    jobs = []
    for entry, game in positions[::40]:
        world = sample_world(game, game.state.current_color(), random.Random(5))
        mirror = catan_rs.Game(snapshot(world))
        jobs.append((snapshot(world), mirror.actions()[:3], 11))
    plain = catan_rs.playouts(jobs, 250, 2)
    assert plain == catan_rs.playouts(jobs, 250, 2, 0.0, "uniform")
    assert plain == catan_rs.playouts(jobs, 250, 2, 0.0, "top3")
    for noise in ("uniform", "top3"):
        noisy = catan_rs.playouts(jobs, 250, 2, 0.3, noise)
        assert [len(r) for r in noisy] == [len(r) for r in plain]
        assert noisy == catan_rs.playouts(jobs, 250, 1, 0.3, noise)
    with pytest.raises(ValueError):
        catan_rs.playouts(jobs, 250, 1, 0.3, "bogus")


def test_review_runs_with_either_engine():
    """The same decisions and the same candidates; the win chances are estimates."""
    import gamefile
    import generate
    from analyze import review
    from catanatron.models.player import Color

    saved = gamefile.load(os.path.join(os.path.dirname(__file__), os.pardir, "games", "1v1_103.pkl"))
    records = saved["records"][:30]

    def run(engine, worlds):
        replay = generate.new_game(saved["seed"], saved["mode"])
        return review(replay, records, Color.RED, worlds, analysis_seed=1, engine=engine)

    python, rust = run("python", 2), run("rust", 64)
    assert [m["index"] for m in python] == [m["index"] for m in rust]
    assert rust and all(0 <= w <= 1 for m in rust for _, w in m["candidates"])
    assert [m["candidates"] for m in run("rust", 64)] == [m["candidates"] for m in rust]  # repeatable


def test_playouts_break_ties_like_python():
    """Road moves in the order the engine as it normally runs lists them; the
    fixed order of canonical.py, if a test loaded it, is a different one."""
    out = subprocess.run([sys.executable, "order.py", "--games", "20"], cwd=REFERENCE, capture_output=True, text=True, check=True).stdout
    assert float(out.split("(")[1].split("%")[0]) > 99
