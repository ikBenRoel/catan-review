import { ChevronsUpDown, Download, FileJson, Pause, Play, Settings as Gear } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type CSSProperties } from "react";
import { api, useLive } from "./api";
import { Board } from "./components/Board";
import { House } from "./components/Icons";
import { Library } from "./components/Library";
import { Lists } from "./components/Lists";
import { Players } from "./components/Players";
import { Story } from "./components/Story";
import { Settings } from "./components/Settings";
import { Chance, DecisionCard } from "./components/StepPanel";
import { Timeline } from "./components/Timeline";
import { PLAYER, download, duration, name } from "./format";
import { stored, useMotion, usePrefs } from "./prefs";
import { useCues, useLate, usePlayer, useStep } from "./replay";
import { setVolume, unlock } from "./sound";
import type { Color, GameSummary, Meta, Status, Target, View } from "./types";

interface Place {
  game: string | null;
  viewer: Color | null;
  cursor: number | null; // null: open on the first decision
}

function EngineStatus({ view, status, online, complete, send }: { view: View; status: Status | null; online: boolean; complete: boolean; send(m: object): void }) {
  if (!online) return <div className="engine"><span className="muted">Connecting to the server</span></div>;
  const here = status?.queue.find((q) => q.game === view.id && q.viewer === view.viewer);
  const first = status?.queue[0];
  const others = status?.queue.length ?? 0;
  const analyse = () => send({ t: "analyse", game: view.id, viewer: view.viewer, first: true });
  if (!here)
    return (
      <div className="engine">
        <span className="muted">
          {complete ? "Analysed" : status?.working ? "Simulating" : "Idle"}
          {others ? ` · ${others} queued` : ""}
        </span>
        {!complete && <button className="btn small" onClick={analyse}>Analyse game</button>}
      </div>
    );
  const running = first === here;
  return (
    <div className="engine">
      <div className="progress">
        <span className="num">
          {status!.paused ? "Paused" : running ? "Analysing" : "Waiting"} {Math.floor(here.fraction * 100)}%
          <span className="muted">
            {here.decisions[0]}/{here.decisions[1]} decisions
            {!status!.paused && status!.rate ? ` · ${status!.rate.toLocaleString("en")} games/s` : ""}
            {!status!.paused && running && here.secondsLeft ? ` · ${duration(here.secondsLeft)} left` : ""}
          </span>
        </span>
        <i><b style={{ transform: `scaleX(${here.fraction})` }} /></i>
      </div>
      <button className="icon" onClick={() => send({ t: "pause", paused: !status!.paused })} aria-label={status!.paused ? "Resume" : "Pause"} title={status!.paused ? "Resume analysis" : "Pause analysis"}>
        {status!.paused ? <Play /> : <Pause />}
      </button>
      {!running && <button className="btn small" onClick={analyse}>Analyse this first</button>}
    </div>
  );
}

export default function App() {
  const [prefs, setPrefs] = usePrefs();
  const [meta, setMeta] = useState<Meta | null>(null);
  const [games, setGames] = useState<GameSummary[]>([]);
  const [place, setPlace] = useState<Place>(() => stored<Place>("catan.place", { game: null, viewer: null, cursor: null }));
  const [view, setView] = useState<View | null>(null);
  const [panel, setPanel] = useState<"library" | "settings" | null>(null);
  const [hover, setHover] = useState<Target>(null);
  const [notice, setNotice] = useState<{ text: string; bad?: boolean } | null>(null);
  const exporter = useRef<HTMLDetailsElement>(null);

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
    setPlace((p) => (list.some((g) => g.id === p.game) ? p : { game: list[0]?.id ?? null, viewer: null, cursor: null }));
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
  const seen = useLate(cursor, step.rolling ? step.impact + step.flight : 0, step.n);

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
    exporter.current!.open = false;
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
  const glide = moving.motion === "off" ? 0 : moving.motion === "slow" ? 1000 : 420;

  return (
    <div className="app">
      <header className="bar">
        <div className="brand">
          <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M12 2l8.7 5v10L12 22l-8.7-5V7z" /></svg>
          <span>Catan <b>Review</b></span>
        </div>
        <button className="btn picker" onClick={() => setPanel("library")}>
          <span>{view?.name ?? "Choose a game"}</span>
          <ChevronsUpDown />
        </button>
        {view && (
          <div className="seg" role="radiogroup" aria-label="Seat to review">
            {view.colors.map((c) => (
              <button key={c} role="radio" aria-checked={c === view.viewer} onClick={() => { player.stop(); setPlace((p) => ({ ...p, viewer: c })); }} title={`Review from ${name(c)}'s seat`}>
                <House fill={PLAYER[c]} size={16} />
                {name(c)}
              </button>
            ))}
          </div>
        )}
        <div className="spacer" />
        {ready && <EngineStatus view={view} status={live.status} online={live.online} complete={complete} send={live.send} />}
        <details className="menu" ref={exporter}>
          <summary className="icon" title="Export" aria-label="Export"><Download /></summary>
          <div>
            <a href={view ? `/api/games/${view.id}/file` : undefined} download onClick={() => (exporter.current!.open = false)}><FileJson /><span>Game file<small>The game itself, to add elsewhere</small></span></a>
            <button onClick={exportAnalysis}><FileJson /><span>Analysis<small>Win chances and ratings so far</small></span></button>
          </div>
        </details>
        <button className="icon" onClick={() => setPanel("settings")} title="Settings" aria-label="Settings"><Gear /></button>
      </header>

      {ready ? (
        <main style={{ "--impact": `${step.impact}ms`, "--wait": `${player.wait}ms` } as CSSProperties}>
          <div className="table">
            <Board view={view} cursor={cursor} step={step} moment={moment} hover={hover} marks={prefs.marks} />
            <Story view={view} cursor={cursor} results={results} threshold={prefs.swing} step={step} />
          </div>
          <aside>
            <Chance view={view} cursor={cursor} results={results} glide={glide} step={step} />
            <Players view={view} cursor={seen} />
            <DecisionCard view={view} cursor={cursor} moment={moment} mainOnly={mainOnly} onHover={setHover} go={manual} more={(i) => live.send({ t: "deepen", game: view.id, viewer: view.viewer, i })} />
            <Lists view={view} cursor={cursor} results={results} mainOnly={mainOnly} go={manual} />
          </aside>
          <Timeline view={view} cursor={cursor} results={results} prefs={prefs} setPrefs={setPrefs} mainOnly={mainOnly} playing={player.playing} go={manual} jump={jump} toggle={toggle} />
        </main>
      ) : (
        <main className="waiting"><p className="muted">{games.length || !meta ? "Replaying the game" : "No games yet. Add one to start."}</p></main>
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
          {notice.bad && <button className="btn subtle" onClick={() => setNotice(null)}>Close</button>}
        </div>
      )}
    </div>
  );
}
