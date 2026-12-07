"""HTTP and live connection of the review desk.

    GET    /api/meta                 cores, engines, settings
    PUT    /api/settings             {name: value, ...}
    GET    /api/games                the games that can be reviewed
    POST   /api/games                a game file (or a review file with its game)
    DELETE /api/games/{id}           a game added here
    GET    /api/games/{id}?viewer=   board, positions, log and decisions
    GET    /api/games/{id}/file      the game file, to download
    WS     /api/live                 results as they are simulated

Live, from the page:  watch {game, viewer} · focus {i} · analyse {game, viewer}
                      stop {game, viewer} · pause {paused} · deepen {game, viewer, i}
                      reset {game, viewer}
Live, to the page:    snapshot · update · seat · status · settings · finished · error
"""

import asyncio
import contextlib
import json
import os
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

import bots
import gamefile

from . import APP
from . import settings as store
from .engine import Engine
from .library import Library

DIST = os.path.join(APP, "ui", "dist")
MAX_BODY = 20 * 1024 * 1024
# Only pages on this computer may talk to the server.
LOCAL = ["127.0.0.1", "localhost", "testserver"]


class Hub:
    """Passes messages from the engine thread to every open page."""

    def __init__(self):
        self.queues = set()
        self.loop = None

    def publish(self, message):
        if self.loop and not self.loop.is_closed():
            text = json.dumps(message, separators=(",", ":"))
            self.loop.call_soon_threadsafe(self._put, text)

    def _put(self, text):
        for q in self.queues:
            q.put_nowait(text)


def create_app(hosts=None, public=False):
    library = Library()
    hub = Hub()
    engine = Engine(library, hub.publish)

    @contextlib.asynccontextmanager
    async def lifespan(_app):
        hub.loop = asyncio.get_running_loop()
        await asyncio.to_thread(library.list)
        engine.start()
        if public:
            # Visitors shouldn't wait for a review: the bundled games are
            # worked out ahead under the standard settings.
            await asyncio.to_thread(standard)
        try:
            yield
        finally:
            await asyncio.to_thread(engine.stop)

    def standard():
        """Back to the standard settings (threads stay the owner's), then
        queue every bundled game that isn't fully reviewed under them."""
        current = engine.settings
        wanted = {**store.DEFAULTS, **{k: current[k] for k in store.PUBLIC_FIXED}}
        if wanted != current:
            engine.change_settings(wanted)
        engine.precompute([g["id"] for g in library.list() if g["source"] == "saved"])

    app = FastAPI(title="Catan review desk", lifespan=lifespan, docs_url=None, redoc_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts or LOCAL)
    app.state.engine, app.state.library = engine, library

    @app.exception_handler(KeyError)
    async def missing(_request, _error):
        return JSONResponse({"detail": "that game isn't here (any more)"}, 404)

    @app.exception_handler(ValueError)  # includes gamefile.GameFileError
    async def invalid(_request, error):
        return JSONResponse({"detail": str(error)}, 400)

    def start_game():
        """The game a visitor of the public demo opens on: the first bundled
        game that is fully reviewed for every seat, so nobody waits."""
        saved = [g["id"] for g in library.list() if g["source"] == "saved"]
        for gid in saved:
            if not any(engine.analysis(gid, c).has_work(engine.settings) for c in library.match(gid).colors()):
                return gid
        return saved[0] if saved else None

    def meta_now():
        return {
            "cores": store.CORES,
            "engines": store.PUBLIC_ENGINES if public else store.ENGINES,
            "bots": [{"id": k, "name": v[0], "hint": v[1]} for k, v in bots.BOTS.items()],
            "defaults": store.DEFAULTS,
            "limits": store.PUBLIC_LIMITS if public else store.LIMITS,
            "settings": engine.settings,
            # On the public demo: settings visitors can't change, shown nowhere.
            "public": public,
            "fixed": list(store.PUBLIC_FIXED) if public else [],
            "start": start_game() if public else None,
        }

    @app.get("/api/meta")
    def meta():
        return meta_now()

    def owner_only():
        if public:
            raise HTTPException(403, "not on the public demo")

    @app.put("/api/settings")
    def put_settings(values: dict):
        # On the public demo within smaller bounds (settings.PUBLIC_LIMITS).
        return engine.change_settings(values, public)

    @app.get("/api/games")
    def games():
        return library.list()

    @app.post("/api/games")
    async def add_game(request: Request):
        if request.headers.get("content-type", "").split(";")[0] != "application/json":
            raise HTTPException(415, "send the file as application/json")
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > MAX_BODY:
                raise HTTPException(413, "the file is larger than 20 MB")
        try:
            data = json.loads(body)
        except ValueError:
            raise gamefile.GameFileError("this isn't a JSON file") from None
        return {"id": await asyncio.to_thread(library.add, data)}

    @app.delete("/api/games/{gid}")
    def remove_game(gid: str):
        owner_only()
        library.remove(gid)
        engine.forget(gid)
        return {"ok": True}

    @app.get("/api/games/{gid}")
    def game(gid: str, viewer: str = ""):
        match = library.match(gid)
        return match.view(match.color(viewer))

    @app.get("/api/games/{gid}/file")
    def game_file(gid: str):
        match = library.match(gid)
        doc = gamefile.to_doc(match.seed, match.mode, match.records, match.name)
        return JSONResponse(doc, headers={"Content-Disposition": f'attachment; filename="{gid}.game.json"'})

    def handle(client, message, reply):
        kind = message.get("t")
        if public and kind in ("pause", "reset"):
            reply({"t": "error", "message": "not on the public demo"})
            return
        if kind == "watch":
            reply(engine.watch(client, message["game"], message.get("viewer")))
            reply(engine.status())
        elif kind == "focus":
            engine.look(client, message["i"])
        elif kind == "analyse":
            engine.enqueue(message["game"], message.get("viewer"), first=bool(message.get("first")))
        elif kind == "stop":
            engine.dequeue(message["game"], message["viewer"])
        elif kind == "pause":
            engine.set_paused(message["paused"])
        elif kind == "deepen":
            engine.deepen(message["game"], message["viewer"], int(message["i"]))
        elif kind == "reset":
            engine.reset(message["game"], message["viewer"])
        else:
            raise ValueError(f"unknown message {kind!r}")

    @app.websocket("/api/live")
    async def live(ws: WebSocket):
        origin = ws.headers.get("origin")
        if origin and urlsplit(origin).hostname not in (hosts or LOCAL):
            await ws.close(code=1008)
            return
        await ws.accept()
        queue = asyncio.Queue()
        hub.queues.add(queue)
        client = object()
        loop = asyncio.get_running_loop()

        def reply(message):
            text = json.dumps(message, separators=(",", ":"))
            loop.call_soon_threadsafe(queue.put_nowait, text)

        async def send():
            while True:
                await ws.send_text(await queue.get())

        sender = asyncio.create_task(send())
        try:
            while True:
                try:
                    message = json.loads(await ws.receive_text())
                    await asyncio.to_thread(handle, client, message, reply)
                except WebSocketDisconnect:
                    raise
                except (KeyError, ValueError, TypeError, AttributeError) as e:
                    reply({"t": "error", "message": str(e)})
        except WebSocketDisconnect:
            pass
        finally:
            sender.cancel()
            hub.queues.discard(queue)
            engine.leave(client)
            if public and not hub.queues:
                # The last visitor left: the next one starts from the
                # standard settings, which are already worked out.
                await asyncio.to_thread(standard)

    if os.path.isdir(DIST):
        app.mount("/", StaticFiles(directory=DIST, html=True), name="ui")
    else:

        @app.get("/")
        def no_ui():
            return HTMLResponse("The interface isn't built yet: run <code>npm run build</code> in app/ui.")

    return app
