"""review() keeps the raw per-world results next to the win rates."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from catanatron.game import Game
from catanatron.models.enums import ActionType
from catanatron.models.player import Color
from catanatron.players.weighted_random import WeightedRandomPlayer

import analyze
from analyze import make_players, review


def _moments(method, **kw):
    seed = 3
    g = Game(make_players(WeightedRandomPlayer), seed=seed)
    for _ in range(14):
        g.play_tick()
    records = list(g.state.action_records)
    replay = Game(make_players(WeightedRandomPlayer), seed=seed)
    return review(
        replay, records, Color.RED, 4, 1, reviewed={ActionType.BUILD_SETTLEMENT}, method=method, **kw
    )


def _check(ms, worlds_of=lambda m: m["worlds"]):
    assert ms
    for m in ms:
        n = worlds_of(m)
        assert len(m["raw"]) == len(m["candidates"])
        assert m["n_candidates_total"] >= len(m["candidates"])
        assert m["stderr"] >= 0
        for s, (_, rate) in zip(m["raw"], m["candidates"]):
            assert set(s) <= {"0", "1"} and len(s) == n
            assert abs(s.count("1") / n - rate) < 1e-12


def test_raw_fixed():
    ms = _moments("fixed")
    _check(ms)
    assert all(m["worlds"] == 4 for m in ms)


def test_raw_adaptive():
    ms = _moments("adaptive", adaptive={"start": 4, "step": 4, "cap": 8})
    _check(ms)
