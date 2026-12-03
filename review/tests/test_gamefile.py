"""Export a game to a file and import it again: the replay must be identical,
and files that don't fit their seed must be refused."""
import json
import os
import pickle

import pytest

import gamefile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKL = os.path.join(HERE, "games", "1v1_103.pkl")


def saved():
    with open(PKL, "rb") as f:
        return pickle.load(f)


def test_round_trip():
    s = saved()
    doc = json.loads(json.dumps(gamefile.to_doc(s["seed"], s["mode"], s["records"], "x")))
    back = gamefile.from_doc(doc)
    assert back["records"] == list(s["records"])
    assert (back["seed"], back["mode"], back["name"]) == (s["seed"], s["mode"], "x")


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d.update(seed=d["seed"] + 1),
        lambda d: d.update(mode="4p"),
        lambda d: d.update(format="other"),
        lambda d: d.update(records=[]),
        lambda d: d["records"].insert(5, d["records"][0]),  # a second first move
    ],
)
def test_refuses_bad_files(change):
    s = saved()
    doc = json.loads(json.dumps(gamefile.to_doc(s["seed"], s["mode"], s["records"])))
    change(doc)
    with pytest.raises(gamefile.GameFileError):
        gamefile.from_doc(doc)
