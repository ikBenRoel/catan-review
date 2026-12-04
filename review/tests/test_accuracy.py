"""The accuracy formula (tuned in night/ladder/tune_acc.py)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import analyze


def test_move_accuracy():
    assert analyze.accuracy(0.0) == 100.0
    # A loss inside one standard error is noise, not a mistake.
    assert analyze.accuracy(0.03, 0.04) == 100.0
    # No more "Good -> 100": a real loss always costs something.
    assert analyze.accuracy(0.05, 0.02) < 70
    assert analyze.accuracy(0.10) < analyze.accuracy(0.05) < analyze.accuracy(0.01)
    assert analyze.accuracy(0.5) < 1


def test_game_accuracy_weights_stakes():
    # A blunder at a big decision outweighs many trivial perfect moves.
    moves = [(100.0, 0.03)] * 10 + [(5.0, 0.4)]
    assert analyze.game_accuracy(moves) < 50
    # Decisions without stakes, or decided ones, are left out.
    assert analyze.game_accuracy([(100.0, 0.0), (None, 0.5)]) is None
    assert analyze.game_accuracy([(80.0, 0.1), (100.0, 0.001)]) == 80.0
