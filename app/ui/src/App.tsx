import { ChevronDown, ChevronFirst, ChevronLast, ChevronLeft, ChevronRight, ChevronsDown, ChevronsUp, Download, Pause, Play, Settings as Gear } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, useLive } from "./api";
import { Board } from "./components/Board";
import { Library } from "./components/Library";
import { Current, EvalBar, Graph, Moves, Strip, Summary, useRated } from "./components/Review";
import { Settings } from "./components/Settings";
import { download, duration } from "./format";
import { stored, useMotion, usePrefs } from "./prefs";
import { useCues, usePlayer, useStep } from "./replay";
import { setVolume, unlock } from "./sound";
import type { Color, GameSummary, Meta, Status, Target, View } from "./types";

interface Place {
  game: string | null;
  viewer: Color | null;
  cursor: number | null; // null: open on the first decision
}

/** One line on what the simulations are doing; a hairline shows how far. */
function EngineStatus({ view, status, online, complete, send }: { view: View; status: Status | null; online: boolean; complete: boolean; send(m: object): void }) {
  if (!online) return <div className="engine muted">Offline</div>;
  const here = status?.queue.find((q) => q.game === view.id && q.viewer === view.viewer);
  const analyse = () => send({ t: "analyse", game: view.id, viewer: view.viewer, first: true });
  if (!here)
    return (
      <div className="engine">
        <span className="muted">{complete ? "Analysed" : "Not analysed"}</span>
        {!complete && <button className="btn" onClick={analyse}>Analyse</button>}
      </div>
    );
  const running = status!.queue[0] === here;
  return (
    <div className="engine">
      <span className="num">
        {status!.paused ? "Paused" : running ? "Analysing" : "Queued"} {Math.floor(here.fraction * 100)}%
        <span className="muted">
          {" "}{here.decisions[0]}/{here.decisions[1]}
          {!status!.paused && running && here.secondsLeft ? ` · ${duration(here.secondsLeft)}` : ""}
        </span>
      </span>
      <button className="icon" onClick={() => send({ t: "pause", paused: !status!.paused })} aria-label={status!.paused ? "Resume analysis" : "Pause analysis"} title={status!.paused ? "Resume analysis" : "Pause analysis"}>
        {status!.paused ? <Play /> : <Pause />}
      </button>
      {!running && <button className="btn" onClick={analyse}>First</button>}
      <i className="hair" style={{ transform: `scaleX(${here.fraction})` }} />
    </div>
  );
}

// #120 opens at action 120.
const HASH = /^#\d+$/.test(location.hash) ? Number(location.hash.slice(1)) : null;

export default function App() {
  const [prefs, setPrefs] = usePrefs();
  const [meta, setMeta] = useState<Meta | null>(null);
  const [games, setGames] = useState<GameSummary[]>([]);
  const [place, setPlace] = useState<Place>(() => {
    const p = stored<Place>("catan.place", { game: null, viewer: null, cursor: null });
    return HASH !== null ? { ...p, cursor: HASH } : p;
  });
  const [view, setView] = useState<View | null>(null);
  const [panel, setPanel] = useState<"library" | "settings" | null>(null);
  const [hover, setHover] = useState<Target>(null);
  const [showBest, setShowBest] = useState(true);
  const [notice, setNotice] = useState<{ text: string; bad?: boolean } | null>(null);

  const ready = view !== null && view.id === place.game && (!place.viewer || view.viewer === place.viewer);
  const N = view?.log.length ?? 0;
  const cursor = Math.min(place.cursor ?? 0, N);

  const live = useLive(ready ? view.id : null, ready ? view.viewer : null, cursor, {
    autoAnalyse: prefs.autoAnalyse,
    onSettings: (settings) => setMeta((m) => m && { ...m, settings }),
    onError: (text) => setNotice({ text, bad: true }),
    // The header already says so for the game on screen.
    onFinished: (game) => game !== view?.name && setNotice({ text: `Analysis of ${game} is complete` }),
  });
  const results = live.results;
  const latest = useRef(results);
  latest.current = results;
  const mainOnly = meta?.settings.decisions === "main";

  const loadGames = useCallback(async () => {
    const list = await api<GameSummary[]>("games");
    setGames(list);
    setPlace((p) => (list.some((g) => g.id === p.game) ? p : { game: list[0]?.id ?? null, viewer: null, cursor: HASH }));
    return list;
  }, []);

  useEffect(() => {
    Promise.all([api<Meta>("meta").then(setMeta), loadGames()]).catch((e) => setNotice({ text: `The server can't be reached: ${e.message}`, bad: true }));
  }, [loadGames]);

  const known = games.some((g) => g.id === place.game);
  useEffect(() => {
    if (!place.game || !known) return;
    let stale = false;
    api<View>(`games/${place.game}?viewer=${place.viewer ?? ""}`)
      .then((v) => {
        if (stale) return;
        setView(v);
        setPlace((p) => ({ ...p, viewer: v.viewer, cursor: Math.min(p.cursor ?? (v.decisions[0] ? v.decisions[0].i + 1 : 0), v.log.length) }));
      })
      .catch((e) => !stale && setNotice({ text: e.message, bad: true }));
    return () => { stale = true; };
  }, [place.game, place.viewer, known]);

  useEffect(() => { localStorage.setItem("catan.place", JSON.stringify(place)); }, [place]);

  useEffect(() => {
    if (!notice || notice.bad) return;
    const t = setTimeout(() => setNotice(null), 5000);
    return () => clearTimeout(t);
  }, [notice]);

  const go = useCallback((i: number) => {
    setHover(null);
    setPlace((p) => ({ ...p, cursor: Math.max(0, Math.min(N, i)) }));
  }, [N]);

  const moving = useMotion(prefs);
  const player = usePlayer({ view: ready ? view : null, cursor, prefs: moving, results: latest, mainOnly, go });
  const step = useStep(ready ? view : null, cursor, moving);
  useCues(ready ? view : null, step);

  const manual = useCallback((i: number) => { player.stop(); go(i); }, [player.stop, go]);

  const jump = useCallback((direction: 1 | -1) => {
    if (!view) return;
    const list = view.decisions.filter((d) => !mainOnly || d.main);
    // Pressed again while walking there: skip to the end of the walk.
    if (direction > 0 && player.until !== null) return manual(player.until);
    const d = direction > 0 ? list.find((d) => d.i + 1 > cursor) : [...list].reverse().find((d) => d.i + 1 < cursor);
    if (!d) return;
    if (direction > 0 && prefs.walk) player.start(d.i + 1);
    else manual(d.i + 1);
  }, [view, cursor, mainOnly, player.until, player.start, prefs.walk, manual]);

  const toggle = useCallback(() => (player.playing ? player.stop() : player.start(null)), [player.playing, player.start, player.stop]);

  useEffect(() => setVolume(prefs.sound, prefs.volume), [prefs.sound, prefs.volume]);
  useEffect(() => {
    window.addEventListener("pointerdown", unlock, true);
    window.addEventListener("keydown", unlock, true);
    return () => {
      window.removeEventListener("pointerdown", unlock, true);
      window.removeEventListener("keydown", unlock, true);
    };
  }, []);

  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      const on = e.target as HTMLElement;
      if (panel || e.ctrlKey || e.metaKey || e.altKey || on.closest("input, textarea, select")) return;
      const actions: Record<string, (() => void) | undefined> = {
        ArrowRight: () => manual(cursor + 1),
        ArrowLeft: () => manual(cursor - 1),
        ArrowDown: () => jump(1),
        ArrowUp: () => jump(-1),
        Home: () => manual(0),
        End: () => manual(N),
        // Space always means play or pause; Enter still presses a button.
        " ": on.closest("summary, dialog") ? undefined : toggle,
      };
      const act = actions[e.key];
      if (act) { e.preventDefault(); act(); }
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [panel, cursor, N, manual, jump, toggle]);

  const exportAnalysis = () => {
    if (!view) return;
    download(`${view.id}-${view.viewer.toLowerCase()}.analysis.json`, {
      format: "catan-review/analysis",
      game: { name: view.name, seed: view.seed, mode: view.mode },
      viewer: view.viewer,
      settings: meta?.settings,
      positions: results.positions,
      decisions: view.decisions.map((d) => ({ ...d, result: results.moments[d.i] ?? null })),
    });
  };

  const complete =
    ready && meta !== null &&
    Object.keys(results.positions).length === N + 1 &&
    Object.values(results.positions).every((p) => p.n >= meta.settings.curveWorlds) &&
    view.decisions.every((d) => (mainOnly && !d.main) || results.moments[d.i]?.done);

  const counted = ready && view.decisions.some((d) => d.i === cursor - 1 && (!mainOnly || d.main));
  const moment = counted ? results.moments[cursor - 1] : undefined;

  const rated = useRated(view ?? EMPTY, results, mainOnly);
  const setViewer = (c: string) => { player.stop(); setPlace((p) => ({ ...p, viewer: c as Color })); };
  const seats = view ? view.colors.map((_, k) => k) : [];
  const me = view ? view.colors.indexOf(view.viewer) : 0;
  const here = ready ? results.positions[cursor] : undefined;
  const entry = ready ? view.log[cursor - 1] : undefined;

  return (
    <div className="app">
      <header className="top">
        <span className="brand">Catan Review</span>
        <button className="gamepick" onClick={() => setPanel("library")} title="Games">
          {view?.name ?? "Choose a game"}<ChevronDown />
        </button>
        {ready && <span className="muted num meta">{view.turns} turns · {view.log.length} actions</span>}
        <span className="spacer" />
        {ready && <EngineStatus view={view} status={live.status} online={live.online} complete={complete} send={live.send} />}
        {view && (
          <a className="icon" href={`/api/games/${view.id}/file`} download title="Download the game file" aria-label="Download the game file"><Download /></a>
        )}
        {ready && <button className="btn" onClick={exportAnalysis} title="Download win chances and ratings so far">Export</button>}
        <button className="icon" onClick={() => setPanel("settings")} title="Settings" aria-label="Settings"><Gear /></button>
      </header>

      {ready ? (
        <main className="desk">
          <div className="stage">
            <div className="opps">
              {seats.filter((s) => s !== me).map((s) => <Strip key={s} view={view} cursor={cursor} seat={s} rolling={step.rolling ? step.impact : 0} />)}
            </div>
            <div className="table">
              <EvalBar p={here?.p} viewer={view.viewer} />
              <EvalBar p={here?.p} viewer={view.viewer} flat />
              <Board view={view} cursor={cursor} moment={prefs.marks ? moment : undefined} showBest={showBest} hover={hover} />
            </div>
            <Strip view={view} cursor={cursor} seat={me} rolling={step.rolling ? step.impact : 0} />
          </div>
          <aside className="side">
            <Summary view={view} rated={rated} setViewer={setViewer} />
            <Graph view={view} cursor={cursor} results={results} rated={rated} band={prefs.band} go={manual} />
            <Current view={view} cursor={cursor} results={results} moment={moment} isDecision={counted}
              showBest={showBest} setShowBest={setShowBest} onHover={setHover}
              more={() => live.send({ t: "deepen", game: view.id, viewer: view.viewer, i: cursor - 1 })} />
            <Moves view={view} cursor={cursor} results={results} rated={rated} threshold={prefs.swing}
              filter={prefs.moves} setFilter={(moves) => setPrefs({ moves })} go={manual} />
            <nav className="controls">
              <button className="icon" onClick={() => manual(0)} aria-label="Start" title="Start (Home)"><ChevronFirst /></button>
              <button className="icon" onClick={() => jump(-1)} aria-label="Previous decision" title="Previous decision (Up)"><ChevronsUp /></button>
              <button className="icon" onClick={() => manual(cursor - 1)} aria-label="Back" title="Back (Left)"><ChevronLeft /></button>
              <button className="icon play" onClick={toggle} aria-label={player.playing ? "Pause" : "Play"} title="Play (Space)">{player.playing ? <Pause /> : <Play />}</button>
              <button className="icon" onClick={() => manual(cursor + 1)} aria-label="Forward" title="Forward (Right)"><ChevronRight /></button>
              <button className="icon" onClick={() => jump(1)} aria-label="Next decision" title="Next decision (Down)"><ChevronsDown /></button>
              <button className="icon" onClick={() => manual(N)} aria-label="End" title="End (End)"><ChevronLast /></button>
              <span className="pos num muted">{entry ? `T${entry.turn}` : "T0"} · {cursor}/{N}</span>
            </nav>
          </aside>
        </main>
      ) : (
        <main className="empty"><p className="muted">{games.length || !meta ? "Loading the game" : "No games yet. Add one under the game menu."}</p></main>
      )}

      {panel === "library" && (
        <Library games={games} current={place.game} changed={loadGames} onClose={() => setPanel(null)}
          open={(id) => { player.stop(); setPanel(null); if (id !== place.game) setPlace({ game: id, viewer: null, cursor: null }); }} />
      )}
      {panel === "settings" && meta && (
        <Settings meta={meta} prefs={prefs} setPrefs={setPrefs} onClose={() => setPanel(null)}
          onSaved={(settings) => setMeta({ ...meta, settings })}
          onReset={() => view && live.send({ t: "reset", game: view.id, viewer: view.viewer })} />
      )}
      {notice && (
        <div className={notice.bad ? "toast bad" : "toast"} role="status">
          {notice.text}
          {notice.bad && <button className="btn" onClick={() => setNotice(null)}>Close</button>}
        </div>
      )}
    </div>
  );
}

const EMPTY: View = { id: "", name: "", mode: "", seed: 0, vpsToWin: 0, colors: [], winner: null, turns: 0, actions: 0, finalVP: {}, viewer: "RED", board: { nodes: {}, tiles: [], ports: [] }, frames: [], log: [], decisions: [] };
