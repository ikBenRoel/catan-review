import { ChevronFirst, ChevronLast, ChevronLeft, ChevronRight, Pause, Play, SkipBack, SkipForward, Volume2, VolumeX } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import type { Results } from "../api";
import { pct, points, real, swing } from "../format";
import type { Prefs } from "../prefs";
import type { View } from "../types";

interface Props {
  view: View;
  cursor: number;
  results: Results;
  prefs: Prefs;
  setPrefs(p: Partial<Prefs>): void;
  mainOnly: boolean;
  playing: boolean;
  go(i: number): void;
  jump(direction: 1 | -1): void;
  toggle(): void;
}

const TOP = 6;
const BOTTOM = 20;
const LEFT = 34;
const RIGHT = 8;

export function Timeline({ view, cursor, results, prefs, setPrefs, mainOnly, playing, go, jump, toggle }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(800);
  // A lower chart on a low screen leaves the board more room.
  const [H, setH] = useState(() => (window.innerHeight < 860 ? 64 : 84));
  useEffect(() => {
    const fit = () => setH(window.innerHeight < 860 ? 64 : 84);
    window.addEventListener("resize", fit);
    return () => window.removeEventListener("resize", fit);
  }, []);
  const [hover, setHover] = useState<number | null>(null);
  const N = view.log.length;

  useEffect(() => {
    const watch = new ResizeObserver(([entry]) => setWidth(Math.max(240, entry.contentRect.width)));
    watch.observe(box.current!);
    return () => watch.disconnect();
  }, []);

  const X = (i: number) => LEFT + (i / N) * (width - LEFT - RIGHT);
  const Y = (v: number) => TOP + (1 - v) * (H - TOP - BOTTOM);
  const P = results.positions;

  // The line fills in while the game is analysed: one shape per stretch known.
  const shapes = useMemo(() => {
    const runs: number[][] = [];
    for (let i = 0; i <= N; i++) {
      if (!P[i]) continue;
      if (P[i - 1]) runs[runs.length - 1].push(i);
      else runs.push([i]);
    }
    const point = (i: number, v: number) => `${X(i).toFixed(1)} ${Y(v).toFixed(1)}`;
    return runs.map((run) => ({
      key: run[0],
      line: "M" + run.map((i) => point(i, P[i].p)).join("L"),
      band:
        "M" +
        [
          ...run.map((i) => point(i, Math.min(1, P[i].p + 1.96 * P[i].se))),
          ...[...run].reverse().map((i) => point(i, Math.max(0, P[i].p - 1.96 * P[i].se))),
        ].join("L") +
        "Z",
    }));
  }, [P, N, width, H]);

  const turns = useMemo(() => {
    const total = view.log[N - 1]?.turn ?? 0;
    const every = total > 100 ? 20 : 10;
    const marks: { i: number; turn: number }[] = [];
    view.log.forEach((l, i) => {
      if (l.turn && l.turn % every === 0 && l.turn !== view.log[i - 1]?.turn) marks.push({ i, turn: l.turn });
    });
    return marks;
  }, [view, N]);

  const at = (e: React.PointerEvent) => {
    const r = e.currentTarget.getBoundingClientRect();
    return Math.max(0, Math.min(N, Math.round(((e.clientX - r.left - LEFT) / (r.width - LEFT - RIGHT)) * N)));
  };

  return (
    <div className="timeline">
      <div className="transport">
        <button className="icon" onClick={() => go(0)} title="Start (Home)" aria-label="Start"><ChevronFirst /></button>
        <button className="icon" onClick={() => jump(-1)} title="Previous decision (↑)" aria-label="Previous decision"><SkipBack /></button>
        <button className="icon" onClick={() => go(cursor - 1)} title="Back one action (←)" aria-label="Back one action"><ChevronLeft /></button>
        <button className="icon primary playbtn" onClick={toggle} title="Play or pause (space)" aria-label={playing ? "Pause" : "Play"}>
          {playing ? <Pause /> : <Play />}
          {playing && <i key={cursor} className="until" />}
        </button>
        <button className="icon" onClick={() => go(cursor + 1)} title="Forward one action (→)" aria-label="Forward one action"><ChevronRight /></button>
        <button className="icon" onClick={() => jump(1)} title="Next decision (↓)" aria-label="Next decision"><SkipForward /></button>
        <button className="icon" onClick={() => go(N)} title="End (End)" aria-label="End"><ChevronLast /></button>
        <span className="where num" title={`Action ${cursor} of ${N}`}><b>Turn {view.frames[cursor].turn}</b><span className="muted"> · {cursor}/{N}</span></span>
        <span className="spacer" />
        <div className="seg speeds" role="radiogroup" aria-label="Playback speed">
          {[0.5, 1, 2, 4].map((s) => (
            <button key={s} role="radio" className="num" aria-checked={prefs.speed === s} onClick={() => setPrefs({ speed: s })}>{s}×</button>
          ))}
        </div>
        <button className="icon" onClick={() => setPrefs({ sound: !prefs.sound })} aria-label={prefs.sound ? "Turn sound off" : "Turn sound on"} title={prefs.sound ? "Sound on" : "Sound off"}>
          {prefs.sound ? <Volume2 /> : <VolumeX />}
        </button>
      </div>
      <div className="plot" ref={box}>
        <svg
          width={width}
          height={H}
          role="slider"
          tabIndex={0}
          aria-label="Win chance over the game"
          aria-valuemin={0}
          aria-valuemax={N}
          aria-valuenow={cursor}
          onPointerDown={(e) => { e.currentTarget.setPointerCapture(e.pointerId); go(at(e)); }}
          onPointerMove={(e) => { const i = at(e); setHover(i); if (e.buttons & 1) go(i); }}
          onPointerLeave={() => setHover(null)}
        >
          {[0, 0.25, 0.5, 0.75, 1].map((g) => (
            <g key={g}>
              <line x1={LEFT} x2={width - RIGHT} y1={Y(g)} y2={Y(g)} className={g === 0.5 ? "grid mid" : "grid"} />
              {g === 0.5 && <text x={LEFT - 8} y={Y(g) + 4} textAnchor="end" className="axis">{pct(g)}</text>}
            </g>
          ))}
          {turns.map((t) => <text key={t.i} x={X(t.i)} y={H - 3} textAnchor="middle" className="axis">{t.turn}</text>)}
          {prefs.band && shapes.map((s) => <path key={s.key} d={s.band} className="band" />)}
          {shapes.map((s) => <path key={s.key} d={s.line} className="line" />)}
          {Object.keys(P).map(Number).filter((i) => P[i - 1] && swing(P[i], prefs.swing)).map((i) => (
            <path key={i} d={`M${X(i - 1)} ${Y(P[i - 1].p)}L${X(i)} ${Y(P[i].p)}`} className={`swing ${P[i].d! > 0 ? "up" : "down"}`} />
          ))}
          {view.decisions.filter((d) => !mainOnly || d.main).map((d) => {
            const m = results.moments[d.i];
            const bad = m && (m.label === "Inaccuracy" || m.label === "Mistake" || m.label === "Blunder");
            return (
              <g key={d.i}>
                <rect x={X(d.i + 1) - 1} y={H - BOTTOM + 3} width="2" height={bad ? 9 : 5} rx="1" className={`tick ${m?.label ?? "pending"}`} />
                {bad && P[d.i + 1] && <circle cx={X(d.i + 1)} cy={Y(P[d.i + 1].p)} r="4" className={`point ${m.label}`} />}
              </g>
            );
          })}
          <g className="playhead" style={{ transform: `translateX(${X(cursor)}px)` }}>
            <line y1={TOP} y2={H - BOTTOM + 14} />
            {P[cursor] && <circle r="4.5" style={{ transform: `translateY(${Y(P[cursor].p)}px)` }} />}
          </g>
          {hover !== null && <line x1={X(hover)} x2={X(hover)} y1={TOP} y2={H - BOTTOM} className="ghost" />}
        </svg>
        {hover !== null && (
          <div className="tip" style={{ left: Math.max(140, Math.min(width - 140, X(hover))) }}>
            <span>{hover ? view.log[hover - 1].text : "Start"}</span>
            <b className="num">{P[hover] ? pct(P[hover].p) : "…"}</b>
            {real(P[hover]) && <b className="num">{points(P[hover].d!)}</b>}
          </div>
        )}
      </div>
    </div>
  );
}
