import { ArrowDown, Plus } from "lucide-react";
import { useEffect, useRef, useState, type CSSProperties } from "react";
import type { Results } from "../api";
import type { Step } from "../replay";
import { GLYPH, PLAYER, name, pct, points, real } from "../format";
import type { Label, Moment, Target, View } from "../types";

/** A number that glides to its new value instead of jumping. */
function useGlide(value: number | undefined, ms: number, wait: number) {
  const [shown, setShown] = useState(value);
  const from = useRef(value);
  useEffect(() => {
    const start = from.current;
    if (value === undefined || start === undefined || !ms) {
      from.current = value;
      setShown(value);
      return;
    }
    const t0 = performance.now() + wait;
    let id = requestAnimationFrame(function tick(now) {
      const k = Math.max(0, Math.min(1, (now - t0) / ms));
      const v = start + (value - start) * (1 - Math.pow(1 - k, 3));
      from.current = v;
      setShown(v);
      if (k < 1) id = requestAnimationFrame(tick);
    });
    return () => cancelAnimationFrame(id);
  }, [value, ms]);
  return shown;
}

export function Badge({ label }: { label: Label }) {
  return <span className={`glyph ${label}`} title={label}>{GLYPH[label]}</span>;
}

/** The win chance as a tug of war between you and the rest. */
export function Chance({ view, cursor, results, glide, step }: { view: View; cursor: number; results: Results; glide: number; step: Step }) {
  const now = results.positions[cursor];
  const prev = results.positions[cursor - 1];
  const shown = useGlide(now?.p, glide, step.impact);
  const moved = real(now);
  const rival = view.colors.find((c) => c !== view.viewer)!;
  const tip = now
    ? `±${Math.max(1, Math.round(now.se * 196))} points (95%), from ${now.n} simulated games. The line assumes bot-level play by everyone, you included.`
    : "Simulating";
  const others = view.colors.filter((c) => c !== view.viewer);
  const mine = shown === undefined ? null : Math.round(shown * 100);
  return (
    <section className="chance" title={tip}>
      <div className="sides">
        <span className="side me" style={{ "--player": PLAYER[view.viewer] } as CSSProperties}>
          <i />You <b className="num">{mine ?? "–"}<small>%</small></b>
        </span>
        <span className={`delta num ${moved ? (now!.d! > 0 ? "up" : "down") : "flat"}`} key={cursor}>
          {now?.d !== undefined ? points(now.d) : ""}
        </span>
        <span className="side them" style={{ "--player": PLAYER[rival] } as CSSProperties}>
          <b className="num">{mine === null ? "–" : 100 - mine}<small>%</small></b> {others.length === 1 ? name(rival) : "Rest"}<i />
        </span>
      </div>
      <div className="meter" style={{ "--player": PLAYER[view.viewer], "--rival": PLAYER[rival] } as CSSProperties}>
        <i style={{ transform: `scaleX(${now?.p ?? 0.5})` }} />
        {prev && now && <u style={{ left: `${prev.p * 100}%` }} />}
        <s />
      </div>
    </section>
  );
}

interface CardProps {
  view: View;
  cursor: number;
  moment: Moment | undefined;
  mainOnly: boolean;
  onHover(t: Target): void;
  go(i: number): void;
  more(i: number): void;
}

export function DecisionCard({ view, cursor, moment, mainOnly, onHover, go, more }: CardProps) {
  const counted = view.decisions.filter((d) => !mainOnly || d.main);
  const decision = counted.find((d) => d.i === cursor - 1);
  if (!decision) {
    const next = counted.find((d) => d.i >= cursor);
    if (!next) return null;
    return (
      <button className="next-decision" onClick={() => go(next.i + 1)} title="Next decision (↓)">
        <span>Jump to your next decision</span>
        <span className="muted num">turn {next.turn}</span>
        <ArrowDown />
      </button>
    );
  }
  if (!moment)
    return (
      <section className="decision">
        <header className="verdict pending"><span className="g">…</span><b>Comparing</b></header>
        <div className="skeleton" /><div className="skeleton" /><div className="skeleton" />
      </section>
    );
  const max = Math.max(...moment.options.map((o) => o.win), 0.05);
  return (
    <section className={`decision is-${moment.label}`}>
      <header className={`verdict ${moment.label}`}>
        <span className="g">{GLYPH[moment.label]}</span>
        <b>{moment.label}</b>
        <span className="when">turn {decision.turn}{moment.done ? "" : " · refining"}</span>
        {moment.label !== "Decided" && moment.loss > 0.005 && <span className={`loss num ${moment.label === "Good" || moment.label === "Best" ? "quiet" : ""}`} title="Win chance lost against the best option">{points(-moment.loss)}</span>}
        {moment.done && moment.label !== "Decided" && (
          <button className="icon small" onClick={() => more(decision.i)} title="Simulate 256 more worlds" aria-label="Simulate 256 more worlds"><Plus /></button>
        )}
      </header>
      {moment.advice && (
        <p
          className="advice"
          onMouseEnter={() => onHover(moment.advice!.target)}
          onMouseLeave={() => onHover(null)}
          title={
            moment.advice.reason
              ? `${moment.advice.bot} had no answer (${moment.advice.reason}), so the value bot answered.`
              : "A bot's advice. The percentages come from games the value bot plays out, so they can disagree with it."
          }
        >
          <span className="muted">{moment.advice.by}{moment.advice.reason ? " (stand-in)" : ""} suggests</span>
          <b>{moment.advice.text}</b>
          {moment.advice.same && <span className="muted">· your move</span>}
        </p>
      )}
      {moment.label === "Decided" ? (
        <p className="muted note">{moment.playedWin > 0.98 ? "Won in every simulation, whatever you chose." : "Lost in every simulation, whatever you chose."}</p>
      ) : (
        <ol className="options" onMouseLeave={() => onHover(null)}>
          {moment.options.map((o, k) => (
            <li
              key={`${o.text}-${k}`}
              className={`${o.played ? "played" : ""} ${o.best ? "best" : ""}`}
              onMouseEnter={() => onHover(o.target)}
              onFocus={() => onHover(o.target)}
              onBlur={() => onHover(null)}
              tabIndex={0}
              title={`${o.text}: ${pct(o.win)} ± ${Math.round(o.se * 196)}`}
            >
              <span className="mark">{o.best ? "★" : o.played ? "●" : ""}</span>
              <span className="text">{o.text}{o.suggested && <em>bot</em>}</span>
              <span className="track"><i style={{ width: `${(o.win / max) * 100}%` }} /></span>
              <span className="num pc">{pct(o.win)}</span>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
