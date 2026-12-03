"""Suggestion bots: legal moves, only from what the viewer could see."""

import random

import pytest

from app.server import analysis, settings

import bots
import generate
from catanatron.models.actions import generate_playable_actions


@pytest.fixture(scope="module")
def decisions():
    """Positions of a game under Colonist's rules where the mover has a choice."""
    full = generate.play(3, "colonist")
    game = generate.new_game(3, "colonist")
    out = []
    for i, record in enumerate(full.state.action_records):
        if i % 23 == 1 and len(game.playable_actions) > 1:
            out.append(game.copy())
        game.execute(record.action, validate_action=False, action_record=record)
    return out


@pytest.mark.parametrize("bot", [b for b in bots.BOTS if b != "rollout128"])
def test_suggestions_use_only_what_the_viewer_sees(decisions, bot):
    for game in decisions[::3] if bot.startswith("rollout") or bot == "alphabeta" else decisions:
        viewer = game.state.current_color()
        twin = analysis.position_world(game, viewer, 999)
        twin.playable_actions = generate_playable_actions(twin.state)
        a = bots.suggest(bot, game, viewer, 5, threads=2)
        b = bots.suggest(bot, twin, viewer, 5, threads=2)
        assert a[0] in game.playable_actions
        assert a == b


def test_every_bot_can_be_chosen():
    for bot in bots.BOTS:
        assert settings.clean({"bot": bot})["bot"] == bot
    with pytest.raises(ValueError):
        settings.clean({"bot": "nobody"})


def test_the_suggestion_is_one_of_the_options(tmp_path, monkeypatch):
    from app.server.library import Library
    import gamefile

    monkeypatch.setattr(analysis, "SAVED", str(tmp_path))
    full = generate.play(3, "colonist")
    library = Library()
    match = library.match(library.add(gamefile.to_doc(3, "colonist", full.state.action_records)))
    viewer = match.color("RED")
    options = settings.clean({"start": 16, "step": 16, "cap": 16, "threads": 2, "bot": "value", "candidates": 2})
    a = analysis.Analysis(match, viewer, settings.ENGINES[0], 5)
    i = a.decisions(options)[4]
    for bot in ("value", "contender", "rollout32"):
        options["bot"] = bot
        while a.next_batch(i, options):
            a.run_moment(i, options)
        report = a.moment_report(i, options)
        assert report["done"] and report["advice"]["bot"] == bots.BOTS[bot][0]
        assert sum(o["suggested"] for o in report["options"]) == 1
        assert len({len(b) for b in a.moments[i]["bits"]}) == 1  # all in the same worlds
    a.save()
    again = analysis.Analysis(match, viewer, settings.ENGINES[0], 5)
    assert again.moment_report(i, options) == a.moment_report(i, options)
