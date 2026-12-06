"""Play (or load) a game, review RED's decisions and write review.json for
the web page.

    python build.py --game games/game_8.pkl --worlds 48
"""

import argparse
import os
import pickle
import json
import math
import time

from catanatron.game import Game
from catanatron.models.enums import (
    ActionType as T,
    RESOURCES,
    DEVELOPMENT_CARDS,
)
from catanatron.models.map import LandTile, Port
from catanatron.models.player import Color
from catanatron.serialization import geometry
from catanatron.state_functions import player_key

import sys

import analyze
import gamefile
import generate
from analyze import review, EXPLANATION

VIEWER = Color.RED
SQRT3 = math.sqrt(3)
RES_NAME = {"WOOD": "Lumber", "BRICK": "Brick", "SHEEP": "Wool", "WHEAT": "Grain", "ORE": "Ore"}
DEV_NAME = {
    "KNIGHT": "Knight",
    "MONOPOLY": "Monopoly",
    "YEAR_OF_PLENTY": "Year of Plenty",
    "ROAD_BUILDING": "Road Building",
    "VICTORY_POINT": "Victory Point",
}


def cname(color):
    return color.value.capitalize() if color != VIEWER else "You"


def cards(freq):
    parts = [f"{n} {RES_NAME[r]}" for r, n in zip(RESOURCES, freq) if n]
    return ", ".join(parts) or "nothing"


# ------------------------------------------------------------ board layout


def tile_center(coord):
    q, r = coord[0], coord[2]
    return (SQRT3 * q + SQRT3 / 2 * r, 1.5 * r)


NODE_DELTA = {
    "NORTH": (0, -1),
    "NORTHEAST": (SQRT3 / 2, -0.5),
    "SOUTHEAST": (SQRT3 / 2, 0.5),
    "SOUTH": (0, 1),
    "SOUTHWEST": (-SQRT3 / 2, 0.5),
    "NORTHWEST": (-SQRT3 / 2, -0.5),
}


def layout(game):
    geo = geometry(game)
    m = game.state.board.map
    nodes = {}
    for n in geo["nodes"].values():
        if n["id"] in nodes:
            continue
        cx, cy = tile_center(n["tile_coordinate"])
        dx, dy = NODE_DELTA[n["direction"]]
        nodes[n["id"]] = (round(cx + dx, 3), round(cy + dy, 3))
    tiles = []
    for coord, tile in m.land_tiles.items():
        x, y = tile_center(coord)
        tiles.append(
            {
                "id": tile.id,
                "c": list(coord),
                "x": round(x, 3),
                "y": round(y, 3),
                "res": tile.resource,
                "num": tile.number,
            }
        )
    ports = []
    for coord, tile in m.tiles.items():
        if not isinstance(tile, Port):
            continue
        px, py = tile_center(coord)
        pnodes = sorted(
            (nid for nid in m.port_nodes[tile.resource] if nid in nodes),
            key=lambda nid: (nodes[nid][0] - px) ** 2 + (nodes[nid][1] - py) ** 2,
        )[:2]
        ports.append(
            {"x": round(px, 3), "y": round(py, 3), "res": tile.resource, "nodes": pnodes}
        )
    return {
        "nodes": {str(k): v for k, v in nodes.items()},
        "tiles": tiles,
        "ports": ports,
    }


# ----------------------------------------------------------------- frames


def frame(game):
    s = game.state
    colors = list(s.colors)
    b = s.board
    buildings = [[nid, colors.index(c), "c" if kind == "CITY" else "s"] for nid, (c, kind) in b.buildings.items()]
    roads = sorted({(min(e), max(e), colors.index(c)) for e, c in b.roads.items()})
    players = []
    for c in colors:
        k = player_key(s, c)
        ps = s.player_state
        players.append(
            {
                "vp": ps[f"{k}_VICTORY_POINTS"],
                "res": sum(ps[f"{k}_{r}_IN_HAND"] for r in RESOURCES),
                "dev": sum(ps[f"{k}_{d}_IN_HAND"] for d in DEVELOPMENT_CARDS),
                "knights": ps[f"{k}_PLAYED_KNIGHT"],
                "road": ps[f"{k}_LONGEST_ROAD_LENGTH"],
                "lr": ps[f"{k}_HAS_ROAD"],
                "la": ps[f"{k}_HAS_ARMY"],
            }
        )
    k = player_key(s, VIEWER)
    me = s.player_state
    tile_id = b.map.tiles[b.robber_coordinate].id
    return {
        "b": buildings,
        "r": [list(x) for x in roads],
        "rob": tile_id,
        "p": players,
        "hand": [me[f"{k}_{r}_IN_HAND"] for r in RESOURCES],
        "devs": {DEV_NAME[d]: me[f"{k}_{d}_IN_HAND"] for d in DEVELOPMENT_CARDS if me[f"{k}_{d}_IN_HAND"]},
        "vpTrue": me[f"{k}_ACTUAL_VICTORY_POINTS"],
        "turn": s.num_turns,
    }


# ----------------------------------------------------------- descriptions


def tile_label(game, coord):
    t = game.state.board.map.tiles[tuple(coord)]
    if isinstance(t, LandTile) and t.resource:
        return f"the {t.number} {RES_NAME[t.resource]}"
    return "the desert"


def describe(game, action, result=None, viewer_view=True):
    """Text for one action, as the viewer saw it."""
    a, c, v = action.action_type, action.color, action.value
    who = cname(c)
    if a == T.ROLL:
        return f"{who} rolled {sum(result)}" if result else f"{who} rolled"
    if a == T.BUILD_SETTLEMENT:
        return f"{who} built a settlement"
    if a == T.BUILD_CITY:
        return f"{who} built a city"
    if a == T.BUILD_ROAD:
        return f"{who} built a road"
    if a == T.BUY_DEVELOPMENT_CARD:
        if c == VIEWER and result:
            return f"{who} bought a development card ({DEV_NAME[result]})"
        return f"{who} bought a development card"
    if a == T.MOVE_ROBBER:
        coord, victim = v
        text = f"{who} moved the robber to {tile_label(game, coord)}"
        if victim is not None:
            text += f" and stole from {cname(victim)}"
            if result and VIEWER in (c, victim):
                text += f" ({RES_NAME[result]})"
        return text
    if a == T.DISCARD_RESOURCE:
        return f"{who} discarded"
    if a == T.MARITIME_TRADE:
        give = [r for r in v[:4] if r]
        where = "with the bank" if len(give) == 4 else "at a port"
        return f"{who} traded {len(give)} {RES_NAME[give[0]]} {where} for 1 {RES_NAME[v[4]]}"
    if a == T.OFFER_TRADE:
        return f"{who} offered {cards(v[:5])} for {cards(v[5:10])}"
    if a == T.ACCEPT_TRADE:
        return f"{who} accepted the trade"
    if a == T.REJECT_TRADE:
        return f"{who} declined the trade"
    if a == T.CONFIRM_TRADE:
        return f"{who} traded {cards(v[:5])} for {cards(v[5:10])} with {cname(v[10])}"
    if a == T.CANCEL_TRADE:
        return f"{who} cancelled the trade"
    if a == T.PLAY_KNIGHT_CARD:
        return f"{who} played a Knight"
    if a == T.PLAY_MONOPOLY:
        return f"{who} played Monopoly on {RES_NAME[v]}"
    if a == T.PLAY_YEAR_OF_PLENTY:
        return f"{who} played Year of Plenty ({', '.join(RES_NAME[r] for r in v)})"
    if a == T.PLAY_ROAD_BUILDING:
        return f"{who} played Road Building"
    if a == T.END_TURN:
        return f"{who} ended the turn"
    return f"{who}: {a.value}"


def road_place(game, edge):
    """Where a road lies, named by the tiles it borders."""
    adj = game.state.board.map.adjacent_tiles
    shared = [t for t in adj[edge[0]] if t in adj[edge[1]]]
    land = [f"{t.number} {RES_NAME[t.resource]}" for t in shared if t.resource]
    if len(land) == 2:
        return f"between {land[0]} and {land[1]}"
    if land:
        return f"along {land[0]} (coast)" if len(shared) == 1 else f"along {land[0]}"
    return "along the desert"


def choice_text(game, action):
    """Short imperative text for a move in the review panel."""
    a, v = action.action_type, action.value
    s = game.state
    if a == T.BUILD_SETTLEMENT:
        tiles = s.board.map.adjacent_tiles[v]
        spots = ", ".join(f"{t.number} {RES_NAME[t.resource]}" for t in tiles if t.resource)
        return f"Settlement on {spots or 'the coast'}"
    if a == T.BUILD_CITY:
        tiles = s.board.map.adjacent_tiles[v]
        spots = ", ".join(f"{t.number} {RES_NAME[t.resource]}" for t in tiles if t.resource)
        return f"City on {spots}"
    if a == T.MOVE_ROBBER:
        coord, victim = v
        return f"Robber on {tile_label(game, coord)}" + (f", steal from {cname(victim)}" if victim else "")
    if a == T.MARITIME_TRADE:
        give = [r for r in v[:4] if r]
        kind_ = "Bank" if len(give) == 4 else "Port"  # 4:1 is the bank, 3:1 / 2:1 a port
        return f"{kind_} trade: {len(give)} {RES_NAME[give[0]]} for 1 {RES_NAME[v[4]]}"
    if a == T.ACCEPT_TRADE:
        return f"Accept: give {cards(v[5:10])}, get {cards(v[:5])}"
    if a == T.REJECT_TRADE:
        return "Decline the trade"
    if a == T.CONFIRM_TRADE:
        return f"Trade with {cname(v[10])}"
    if a == T.CANCEL_TRADE:
        return "Cancel the trade"
    if a == T.BUY_DEVELOPMENT_CARD:
        return "Buy a development card"
    if a == T.END_TURN:
        return "End the turn"
    if a == T.BUILD_ROAD:
        return "Road " + road_place(game, v)
    if a == T.ROLL:
        return "Roll the dice"
    if a == T.DISCARD_RESOURCE:
        return f"Discard {RES_NAME[v]}" if v else "Discard"
    if a == T.PLAY_KNIGHT_CARD:
        return "Play a Knight"
    if a == T.PLAY_MONOPOLY:
        return f"Monopoly on {RES_NAME[v]}"
    if a == T.PLAY_YEAR_OF_PLENTY:
        return f"Year of Plenty: {', '.join(RES_NAME[r] for r in v)}"
    if a == T.PLAY_ROAD_BUILDING:
        return "Play Road Building"
    return a.value


def shown_best(m):
    """The move to star: the best one only when it is clearly better than the
    played move (analyze.clearly_better), else the played move itself."""
    if "clear" in m:
        clear = m["clear"]
    else:  # old checkpoint
        clear = analyze.clearly_better(m["loss"], m.get("stderr") or 0.0)
    return m["best"] if clear else m["played"]


def plan_text(game, m, analysis_seed=0):
    """The best move with the rest of the turn the policy would play after it,
    e.g. "Bank trade: 4 Wool for 1 Ore, then City on ...". None for one step."""
    seed = m.get("plan_seed")
    if seed is None:
        seed = analyze.plan_seed_for(analysis_seed, m["index"])
    if shown_best(m) == m["played"]:
        return None
    _, texts = analyze.plan_for(game, VIEWER, m["best"], seed, describe=choice_text)
    return ", then ".join(texts) if len(texts) > 1 else None


def target(game, action):
    a, v = action.action_type, action.value
    if a in (T.BUILD_SETTLEMENT, T.BUILD_CITY):
        return {"node": v}
    if a == T.BUILD_ROAD:
        return {"edge": list(v)}
    if a == T.MOVE_ROBBER:
        return {"tile": game.state.board.map.tiles[v[0]].id}
    return None


def kind(action):
    a = action.action_type
    if a in (T.ACCEPT_TRADE, T.REJECT_TRADE, T.CONFIRM_TRADE, T.CANCEL_TRADE, T.MARITIME_TRADE):
        return "trade"
    if a == T.MOVE_ROBBER:
        return "robber"
    if a in (T.BUILD_SETTLEMENT, T.BUILD_CITY, T.BUILD_ROAD):
        return "build"
    if a.name.startswith("PLAY_") or a == T.BUY_DEVELOPMENT_CARD:
        return "dev"
    return "turn"


# ------------------------------------------------------------------ main


def count_decisions(seed, mode, records, viewer, reviewed=None):
    """How many decisions review() will look at (for the progress bar)."""
    from analyze import normalize

    g = generate.new_game(seed, mode)
    n = 0
    for rec in records:
        a = rec.action
        if (
            a.color == viewer
            and (reviewed is None or analyze.is_main(a, g.playable_actions, reviewed))
            and len(g.playable_actions) > 1
            and normalize(a, g.playable_actions) in g.playable_actions
        ):
            n += 1
        g.execute(a, validate_action=False, action_record=rec)
    return n


def write_status(path, **fields):
    if not path:
        return
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(fields, f)
    os.replace(tmp, path)


def main():
    global VIEWER
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", required=True, help="pickle from save_games.py or a JSON game file (gamefile.py)")
    ap.add_argument("--worlds", type=int, default=48, help="worlds per decision (fixed method)")
    ap.add_argument("--method", choices=["fixed", "adaptive"], default="fixed")
    ap.add_argument("--start", type=int, default=32, help="adaptive: worlds to start with")
    ap.add_argument("--step", type=int, default=32, help="adaptive: worlds added per round")
    ap.add_argument("--cap", type=int, default=256, help="adaptive: most worlds per decision")
    ap.add_argument("--z", type=float, default=2.0, help="adaptive: how clear the best move must be (in standard errors)")
    ap.add_argument("--candidates", type=int, default=analyze.MAX_CANDIDATES, help="most options compared per decision")
    ap.add_argument("--decisions", choices=["all", "main"], default="all", help="main: skip roads, discards and dice")
    ap.add_argument("--viewer", default="RED", help="color of the player to review")
    ap.add_argument("--analysis-seed", type=int, default=1)
    ap.add_argument("--workers", type=int, default=8)
    import planner_bridge
    ap.add_argument("--engine", choices=analyze.ENGINES,
                    default="planner" if planner_bridge.available() else analyze.default_engine(),
                    help="who plays the simulated games (default: the planner when built, 1 vs 1; "
                         "other games the value bot)")
    ap.add_argument("--name", default=None)
    ap.add_argument("--out", default="review.json")
    ap.add_argument("--checkpoint", default=None, help="file to save progress in, for restarts")
    ap.add_argument("--status", default=None, help="JSON file kept up to date with progress")
    args = ap.parse_args()

    saved = gamefile.load(args.game)
    args.seed = saved["seed"]
    mode = saved["mode"]
    name = args.name or saved.get("name") or f"{mode} game {args.seed}"
    VIEWER = Color[args.viewer.upper()]
    full = generate.new_game(args.seed, mode)
    if VIEWER not in full.state.colors:
        sys.exit(f"{VIEWER.value} doesn't play in this game ({', '.join(c.value for c in full.state.colors)})")
    for rec in saved["records"]:
        full.execute(rec.action, validate_action=False, action_record=rec)
    records = list(saved["records"])
    print(f"game: winner {full.winning_color()}, {full.state.num_turns} turns, {len(records)} actions", flush=True)
    reviewed = analyze.REVIEWED if args.decisions == "main" else None
    total = count_decisions(args.seed, mode, records, VIEWER, reviewed)
    settings = {
        "method": args.method,
        "worlds": args.worlds,
        "adaptive": {"start": args.start, "step": args.step, "cap": args.cap, "z": args.z},
        "candidates": args.candidates,
        "decisions": args.decisions,
        "viewer": VIEWER.value,
        "analysisSeed": args.analysis_seed,
        "workers": args.workers,
        "engine": args.engine,
    }
    write_status(args.status, state="running", done=0, total=total, started=time.time())

    # Frames and log, from a replay.
    replay = generate.new_game(args.seed, mode)
    board = layout(replay)
    colors = [c.value for c in replay.state.colors]
    frames = [frame(replay)]
    log = []
    for rec in records:
        log.append(
            {
                "t": describe(replay, rec.action, rec.result),
                "c": colors.index(rec.action.color.value),
                "turn": replay.state.num_turns,
                "dice": list(rec.result) if rec.action.action_type == T.ROLL and rec.result else None,
            }
        )
        replay.execute(rec.action, validate_action=False, action_record=rec)
        frames.append(frame(replay))

    # Review.
    replay = generate.new_game(args.seed, mode)
    t0 = time.time()

    count = [0]

    def progress(m):
        count[0] += 1
        write_status(args.status, state="running", done=count[0], total=total, started=t0, turn=m["turn"])
        print(
            f"[{time.time() - t0:6.0f}s] #{m['index']:>4} turn {m['turn']:>3} {m['label']:<10} "
            f"played {m['played_win']:.0%} best {m['best_win']:.0%}",
            flush=True,
        )

    # review() needs the game *before* each decision to describe moves; keep a
    # shadow replay in step with it.
    shadow = generate.new_game(args.seed, mode)
    # Checkpoint: every reviewed decision is appended to a file right away, so a
    # restarted run skips what is already done.
    done = {}
    if args.checkpoint and os.path.exists(args.checkpoint):
        with open(args.checkpoint, "rb") as f:
            while True:
                try:
                    m = pickle.load(f)
                except EOFError:
                    break
                done[m["index"]] = m
        print(f"resuming: {len(done)} decisions already reviewed", flush=True)

    def on_moment(m):
        progress(m)
        if args.checkpoint:
            with open(args.checkpoint, "ab") as f:
                pickle.dump(m, f)

    count[0] = len(done)
    moments_raw = review(
        replay,
        records,
        VIEWER,
        args.worlds,
        analysis_seed=args.analysis_seed,
        workers=args.workers,
        on_moment=on_moment,
        reviewed=reviewed,
        done=done,
        method=args.method,
        adaptive=settings["adaptive"],
        max_candidates=args.candidates,
        engine=args.engine,
    )
    moments = []
    by_index = {m["index"]: m for m in moments_raw}
    for i, rec in enumerate(records):
        m = by_index.get(i)
        if m:
            moments.append(
                {
                    "i": i,
                    "turn": m["turn"],
                    "label": m["label"],
                    "kind": kind(m["played"]),
                    "played": choice_text(shadow, m["played"]),
                    "best": choice_text(shadow, shown_best(m)),
                    "same": m["played"] == shown_best(m),
                    # Added with E11: the noisy top move is not shown as best unless clear.
                    "clear": shown_best(m) != m["played"],
                    "top": choice_text(shadow, m["best"]),
                    "pw": round(m["played_win"], 3),
                    "bw": round(m["best_win"], 3),
                    "acc": None if m["accuracy"] is None else round(m["accuracy"], 1),
                    "stakes": None if m.get("stakes") is None else round(m["stakes"], 4),
                    "w": m.get("worlds", args.worlds),
                    # Added later; resumed old checkpoints may lack them.
                    "raw": m.get("raw"),
                    "stderr": None if m.get("stderr") is None else round(m["stderr"], 4),
                    "n_candidates_total": m.get("n_candidates_total"),
                    "bp": plan_text(shadow, m, args.analysis_seed),
                    "pt": target(shadow, m["played"]),
                    "bt": target(shadow, shown_best(m)),
                    "alts": [
                        {"t": choice_text(shadow, a), "w": round(w, 3), "played": a == m["played"]}
                        for a, w in m["candidates"]
                    ],
                }
            )
        shadow.execute(rec.action, validate_action=False, action_record=rec)

    final = full.state
    out = {
        "meta": {
            "name": name,
            "seed": args.seed,
            "mode": mode,
            "vpsToWin": generate.MODES[mode]["vps_to_win"],
            "worlds": args.worlds if args.method == "fixed" else round(sum(m["w"] for m in moments) / max(1, len(moments))),
            "settings": settings,
            "winner": full.winning_color().value if full.winning_color() else None,
            "colors": colors,
            "viewer": colors.index(VIEWER.value),
            "turns": final.num_turns,
            "finalVP": [
                final.player_state[f"{player_key(final, Color(c))}_ACTUAL_VICTORY_POINTS"] for c in colors
            ],
            "explanation": EXPLANATION,
            "seconds": round(time.time() - t0),
        },
        "board": board,
        "frames": frames,
        "log": log,
        "moments": moments,
        # The game itself, so the page can export it for another review.
        "game": gamefile.to_doc(args.seed, mode, records, name),
    }
    tmp = args.out + ".tmp"
    with open(tmp, "w") as f:
        json.dump(out, f, separators=(",", ":"))
    os.replace(tmp, args.out)
    write_status(args.status, state="done", done=total, total=total, started=t0, seconds=round(time.time() - t0))
    print(f"wrote {args.out}: {len(moments)} moments, {len(frames)} frames", flush=True)


if __name__ == "__main__":
    main()
