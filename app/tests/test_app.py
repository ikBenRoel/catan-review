"""The desk's backend: no information leak in what it adds, and the server."""

import json
import time

import pytest
from fastapi.testclient import TestClient

from app.server import analysis, settings
from app.server.library import Library
from app.server.main import create_app

import gamefile
from catanatron.models.actions import generate_playable_actions


@pytest.fixture(scope="module")
def match():
    library = Library()
    games = library.list()
    gid = next(g["id"] for g in games if g["mode"] == "1v1" and g["seed"] == 103)
    return library.match(gid)


@pytest.mark.parametrize("engine", settings.ENGINES)
def test_positions_use_only_what_the_viewer_sees(match, engine):
    """Two games that look the same to the viewer, with other hidden cards and
    other dice to come, must give the same position estimates. Most positions
    here are on the opponent's turn, where hidden cards decide their moves."""
    viewer = match.color("RED")
    step = 17 if engine == "rust" else 97
    for i in range(5, match.size, step):
        game = match.positions()[i]
        twin = analysis.position_world(game, viewer, 12345)
        twin.playable_actions = generate_playable_actions(twin.state)
        seeds = [7, 8] if engine == "python" else list(range(24))
        a = analysis.play_positions([game] * len(seeds), viewer, seeds, engine, 2)
        b = analysis.play_positions([twin] * len(seeds), viewer, seeds, engine, 2)
        assert a == b, f"position {i}"


def test_results_grow_and_survive_a_restart(match):
    viewer = match.color("RED")
    options = settings.clean({"start": 16, "step": 16, "cap": 32, "threads": 2})
    first = analysis.Analysis(match, viewer, settings.ENGINES[0], 99)
    decision = first.decisions(options)[3]
    while first.next_batch(decision, options):
        first.run_moment(decision, options)
    first.run_positions([4, 5], 16, 8, 2)
    first.run_positions([4, 5], 16, 8, 2)
    first.save()
    again = analysis.Analysis(match, viewer, settings.ENGINES[0], 99)
    assert again.snapshot(options) == first.snapshot(options)
    assert again.position_count(5) == 16
    report = again.moment_report(decision, options)
    assert report["done"] and 16 <= report["n"] <= 32
    assert sum(o["played"] for o in report["options"]) == 1
    # Asking for more continues from what is there.
    again.deepen(decision, options, extra=16)
    while again.next_batch(decision, options):
        again.run_moment(decision, options)
    assert again.moment_report(decision, options)["n"] == report["n"] + 16


def test_finished_position_is_certain(match):
    viewer = match.color("RED")
    a = analysis.Analysis(match, viewer, settings.ENGINES[0], 98)
    a.run_positions([match.size], 32, 16, 1)
    won = match.summary()["winner"] == "RED"
    assert a.position_report(match.size)["p"] == float(won)


def test_settings_are_checked():
    for bad in ({"worlds": 1}, {"engine": "gpu"}, {"start": 512, "cap": 64}, {"nonsense": 1}):
        with pytest.raises(ValueError):
            settings.clean(bad)


def test_public_settings():
    base = settings.clean({"threads": 1, "cap": 8192})
    # Visitors change the analysis within the public bounds...
    out = settings.clean({"engine": settings.PUBLIC_ENGINES[0], "seed": 7, "candidates": 3, "decisions": "main"}, base, public=True)
    assert (out["seed"], out["candidates"], out["decisions"]) == (7, 3, "main")
    # ...an unchanged value past them doesn't get in the way...
    assert settings.clean({"cap": 8192, "threads": 1, "z": 3}, base, public=True)["z"] == 3
    # ...but not the threads, the slow engine, or more than the bounds.
    for bad in ({"threads": 2}, {"engine": "python"}, {"cap": 4096}, {"candidates": 12}):
        with pytest.raises(ValueError):
            settings.clean(bad, base, public=True)


def test_server(match):
    with TestClient(create_app()) as client:
        client.put("/api/settings", json={"threads": 2, "curveWorlds": 32, "start": 16, "cap": 16}).raise_for_status()
        assert client.put("/api/settings", json={"threads": 100000}).status_code == 400
        games = client.get("/api/games").json()
        assert any(g["id"] == match.id for g in games)
        view = client.get(f"/api/games/{match.id}", params={"viewer": "RED"}).json()
        assert len(view["frames"]) == len(view["log"]) + 1
        assert client.get("/api/games/nope").status_code == 404
        assert client.post("/api/games", json={"format": "other"}).status_code == 400

        # A file added here shows up and can be removed again.
        doc = client.get(f"/api/games/{match.id}/file").json()
        assert gamefile.from_doc(json.loads(json.dumps(doc)))["seed"] == 103
        assert client.post("/api/games", json=doc).json()["id"] == match.id
        assert client.delete(f"/api/games/{match.id}").status_code == 400

        with client.websocket_connect("/api/live") as live:
            live.send_json({"t": "watch", "game": match.id, "viewer": "RED"})
            i = view["decisions"][2]["i"]
            live.send_json({"t": "focus", "i": i + 1})
            positions, moments, deadline = {}, {}, time.time() + 60
            while time.time() < deadline and not (str(i + 1) in positions and str(i) in moments):
                message = live.receive_json()
                if message["t"] in ("update", "snapshot"):
                    positions.update(message["positions"])
                    moments.update(message["moments"])
                assert message["t"] != "error", message
            assert str(i + 1) in positions and str(i) in moments
            live.send_json({"t": "nonsense"})
            while (message := live.receive_json())["t"] != "error":
                pass


def test_only_this_computer(match):
    from starlette.websockets import WebSocketDisconnect

    with TestClient(create_app()) as client:
        assert client.get("/api/meta", headers={"host": "evil.example"}).status_code == 400
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect("/api/live", headers={"origin": "http://evil.example"}) as live:
                live.receive_json()
