import { ChevronDown, ChevronFirst, ChevronLast, ChevronLeft, ChevronRight, Pause, Play, Settings as Gear } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, useLive } from "./api";
import { Board } from "./components/Board";
import { Library } from "./components/Library";
import { Die } from "./components/Die";
import { Current, EvalBar, Graph, Moves, Players, Summary, useRated } from "./components/Review";
import { Settings } from "./components/Settings";
import { SWING, download, duration, name, pct, points, real } from "./format";
import { stored, useMotion, usePrefs } from "./prefs";
import { useCues, usePlayer, useStep } from "./replay";
import { setVolume, unlock } from "./sound";
import type { Color, GameSummary, Label, Meta, Status, Target, View } from "./types";

interface Place {
  game: string | null;
  viewer: Color | null;
  cursor: number | null; // null: open on the first decision
}

/** One line on what the simulations are doing, with a small progress bar. */
function EngineStatus({ view, status, online, complete, send, shared }: { view: View; status: Status | null; online: boolean; complete: boolean; send(m: object): void; shared: boolean }) {
  const here = status?.queue.find((q) => q.game === view.id && q.viewer === view.viewer);
  const running = !!here && status!.queue[0] === here;
  const active = running && !status!.paused;
  // Before the first batch is back there is no rate yet: count up so the wait never looks frozen.
  const elapsed = useElapsed(active && !here!.secondsLeft ? `${view.id}/${view.viewer}/${here!.decisions[0]}` : null);
  if (!online) return <span>The review server is offline. Start it with start-app.cmd.</span>;
  const analyse = () => send({ t: "analyse", game: view.id, viewer: view.viewer, first: true });
  if (!here || here.fraction >= 1)
    return complete ? <span>Every decision is reviewed.</span> : (
      <>
        <span>This game isn't fully reviewed yet.</span>
        <button className="hbtn small primary" onClick={analyse}>Review it</button>
      </>
    );
  return (
    <>
      <span className={active ? "engine-bar active" : "engine-bar"}><i style={{ width: `${here.fraction * 100}%` }} /></span>
      <span className="num" aria-live="polite">
        {status!.paused ? "Paused" : running ? "Reviewing" : "Waiting"} · {here.decisions[0]} of {here.decisions[1]} decisions
        {active && (here.secondsLeft ? ` · about ${duration(here.secondsLeft)} left` : ` · simulating, ${clock(elapsed)}`)}
      </span>
      {shared ? (
        // On the public demo visitors can't pause the shared engine; asking for this review resumes it.
        status!.paused && <button className="hbtn small" onClick={analyse}>Resume</button>
      ) : (
        <button className="hbtn small" onClick={() => send({ t: "pause", paused: !status!.paused })}>{status!.paused ? "Resume" : "Pause"}</button>
      )}
      {!running && <button className="hbtn small" onClick={analyse}>Review this one first</button>}
    </>
  );
}

/** Seconds since `key` last changed; null stops the count. */
function useElapsed(key: string | null) {
  const since = useRef<{ key: string | null; at: number }>({ key: null, at: 0 });
  if (since.current.key !== key) since.current = { key, at: Date.now() };
  const [, tick] = useState(0);
  useEffect(() => {
    if (key === null) return;
    const id = setInterval(() => tick((n) => n + 1), 1000);
    return () => clearInterval(id);
  }, [key]);
  return Math.floor((Date.now() - since.current.at) / 1000);
}

const clock = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;

/** The artifact's subtitle: who won and where you finished. */
function subtitle(view: View) {
  const mine = view.finalVP[view.viewer] ?? 0;
  const vps = view.colors.map((c) => view.finalVP[c] ?? 0);
  const place = 1 + vps.filter((v) => v > mine).length;
  const tied = vps.filter((v) => v === mine).length > 1;
  const race = view.vpsToWin ? ` First to ${view.vpsToWin} points.` : "";
  if (!view.winner) return `Nobody won after ${view.turns} turns.${race}`;
  if (view.winner === view.viewer) return `You won with ${mine} victory points after ${view.turns} turns.${race}`;
  return `${name(view.winner)} won with ${view.finalVP[view.winner]} points after ${view.turns} turns. You finished ${tied ? "tied for " : ""}${["", "1st", "2nd", "3rd", "4th"][place]} with ${mine}.${race}`;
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
  const [only, setOnly] = useState<Label | null>(null);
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

  const loadGames = useCallback(async (start?: string | null) => {
    const list = await api<GameSummary[]>("games");
    setGames(list);
    setPlace((p) => {
      // The public demo always opens on its fully reviewed game.
      if (start && list.some((g) => g.id === start)) return p.game === start ? p : { game: start, viewer: null, cursor: HASH };
      return list.some((g) => g.id === p.game) ? p : { game: list[0]?.id ?? null, viewer: null, cursor: HASH };
    });
    return list;
  }, []);

  useEffect(() => {
    api<Meta>("meta")
      .then((m) => { setMeta(m); return loadGames(m.start); })
      .catch((e) => setNotice({ text: `The server can't be reached: ${e.message}`, bad: true }));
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
    if (direction > 0) player.start(d.i + 1);
    else manual(d.i + 1);
  }, [view, cursor, mainOnly, player.until, player.start, manual]);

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
  const here = ready ? results.positions[cursor] : undefined;
  const entry = ready ? view.log[cursor - 1] : undefined;

  const turnDice = ready && entry ? [...view.log.slice(0, cursor)].reverse().find((e) => e.turn === entry.turn && e.dice)?.dice : null;

  return (
    <div className="wrap">
      <header className="top">
        <div>
          <h1>Catan Game Review</h1>
          <p>{ready ? subtitle(view) : "Loading the game…"}</p>
        </div>
        <div className="views">
          <div className="pick">Game
            <button onClick={() => setPanel("library")} title="Choose or add a game"><span>{view?.name ?? "Choose a game"}</span><ChevronDown /></button>
          </div>
          {ready && (
            <details className="menu" onBlur={(e) => { if (!e.currentTarget.contains(e.relatedTarget)) e.currentTarget.open = false; }}>
              <summary className="hbtn" title="Download the game or the review">Export</summary>
              <div className="pop">
                <a href={`api/games/${view.id}/file`} download><span>Game file (.json)</span><small>The game itself, to add elsewhere</small></a>
                <button onClick={exportAnalysis}><span>Review so far (.json)</span><small>Win chances and ratings computed until now</small></button>
              </div>
            </details>
          )}
          <button className="hbtn icon" onClick={() => setPanel("settings")} title="Settings" aria-label="Settings"><Gear /></button>
        </div>
      </header>
      {ready && (
        <div className="demo-note">
          <span>You play {name(view.viewer)}.</span>
          <EngineStatus view={view} status={live.status} online={live.online} complete={complete} send={live.send} shared={!!meta?.public} />
        </div>
      )}

      {ready ? (
        <main className="desk">
          <EvalBar p={here?.p} viewer={view.viewer} />
          <div className="stage">
            <div className="boardbox">
              <Board view={view} cursor={cursor} moment={moment} showBest={showBest} hover={hover} />
              {turnDice && (
                <div className="dice" aria-label={`Rolled ${turnDice[0] + turnDice[1]}`}>
                  <Die value={turnDice[0]} size={26} rolling={step.rolling ? step.impact : 0} />
                  <Die value={turnDice[1]} size={26} rolling={step.rolling ? step.impact : 0} />
                  <span className="num">{turnDice[0] + turnDice[1]}</span>
                </div>
              )}
              <div className="lastmove">
                {entry ? <span><b>{name(view.colors[entry.by], view.viewer)}</b> {entry.text.replace(/^(You|Red|Blue|White|Orange) /, "")}</span> : <span>Board before the first placement</span>}
                {real(here) && <span className="chg num">{points(here!.d!)}</span>}
              </div>
            </div>
            <nav className="controls">
              <button className="ic" onClick={() => manual(0)} aria-label="Start" title="Start (Home)"><ChevronFirst /></button>
              <button className="ic" onClick={() => manual(cursor - 1)} aria-label="Previous action" title="Previous action (←)"><ChevronLeft /></button>
              <button className="ic" onClick={toggle} aria-label={player.playing ? "Pause" : "Play"} title="Play (Space)">{player.playing ? <Pause /> : <Play />}</button>
              <button className="ic" onClick={() => manual(cursor + 1)} aria-label="Next action" title="Next action (→)"><ChevronRight /></button>
              <button className="ic" onClick={() => manual(N)} aria-label="End" title="End of the game (End)"><ChevronLast /></button>
              <button onClick={() => jump(-1)} title="Previous decision (↑)">Previous<span className="long">&nbsp;decision</span></button>
              <button className="primary" onClick={() => jump(1)} title="Next decision (↓)">Next<span className="long">&nbsp;decision</span></button>
              <span className="pos num">{cursor === 0 ? "Start" : `Action ${cursor} of ${N} · turn ${entry!.turn}`}{here ? ` · ${pct(here.p)}` : ""}</span>
            </nav>
            <Graph view={view} cursor={cursor} results={results} rated={rated} go={manual} />
            <Players view={view} cursor={cursor} />
          </div>
          <aside className="panel">
            <Summary view={view} rated={rated} others={results.others} setViewer={setViewer} only={only} setOnly={(l) => { setOnly(l); if (l) setPrefs({ moves: "mine" }); }} />
            <Current view={view} cursor={cursor} results={results} moment={moment} isDecision={counted}
              busy={!!live.status && !live.status.paused && live.status.queue[0]?.game === view.id && live.status.queue[0]?.viewer === view.viewer}
              showBest={showBest} setShowBest={setShowBest} onHover={setHover}
              more={() => live.send({ t: "deepen", game: view.id, viewer: view.viewer, i: cursor - 1 })} />
            <Moves view={view} cursor={cursor} results={results} rated={rated} threshold={SWING}
              filter={prefs.moves} setFilter={(moves) => setPrefs({ moves })} only={only} setOnly={setOnly} go={manual} />
            <div className="box">
              <details className="how">
                <summary>How the review works</summary>
                <p>At each of your decisions the engine plays the game out many times from that moment, once for every option worth considering. The option that wins most often is marked as best.</p>
                <ul>
                  <li><strong>Only what you could see.</strong> Your hand, the board, how many cards each player held, and the bank. Opponents' hidden cards, the development deck and all future dice are drawn again in every simulation, so a move is never judged on information you didn't have.</li>
                  <li><strong>Luck isn't a mistake.</strong> Every option is played in the same simulated worlds with the same dice, and a move is only called an inaccuracy or worse when the gap is bigger than the noise.</li>
                  <li><strong>Decided</strong> means the game was already out of reach (or already won) at that point.</li>
                  <li>The line under the board is your chance to win after every action, with every player played by the bot{meta ? ` (${meta.bots.find((b) => b.id === meta.settings.bot)?.name ?? meta.settings.bot} suggests a move at each decision)` : ""}.</li>
                </ul>
              </details>
            </div>
          </aside>
        </main>
      ) : (
        <p className="loading">{games.length || !meta ? "Loading the review…" : "No games yet. Add one under Game."}</p>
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
          {notice.bad && <button className="hbtn small" onClick={() => setNotice(null)}>Close</button>}
        </div>
      )}
    </div>
  );
}

const EMPTY: View = { id: "", name: "", mode: "", seed: 0, vpsToWin: 0, colors: [], winner: null, turns: 0, actions: 0, finalVP: {}, viewer: "RED", board: { nodes: {}, tiles: [], ports: [] }, frames: [], log: [], decisions: [] };
