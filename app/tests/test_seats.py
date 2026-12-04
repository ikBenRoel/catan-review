"""Other seats: their accuracy summary matches the per-decision reports."""

import pytest

from app.server import analysis, settings

import analyze
import gamefile
import generate


def test_summary_matches_moment_reports(tmp_path, monkeypatch):
    from app.server.library import Library

    monkeypatch.setattr(analysis, "SAVED", str(tmp_path))
    full = generate.play(3, "colonist")
    library = Library()
    match = library.match(library.add(gamefile.to_doc(3, "colonist", full.state.action_records)))
    options = settings.clean({"start": 16, "step": 16, "cap": 16, "threads": 2, "bot": "value", "candidates": 2})
    a = analysis.Analysis(match, match.color("BLUE"), settings.ENGINES[0], 5)
    assert a.summary(options) == {"accuracy": None, "done": 0, "analysed": 0, "total": len(a.decisions(options))}
    assert a.has_work(options)
    for i in a.decisions(options)[:12]:
        while a.next_batch(i, options):
            a.run_moment(i, options)
    reports = [r for i in a.decisions(options) if (r := a.moment_report(i, options))]
    want = analyze.game_accuracy([(r["accuracy"], r["stakes"]) for r in reports])
    got = a.summary(options)
    assert got["done"] == got["analysed"] == 12
    assert (got["accuracy"] is None) == (want is None)
    if want is not None:
        assert got["accuracy"] == pytest.approx(want, abs=0.05)
