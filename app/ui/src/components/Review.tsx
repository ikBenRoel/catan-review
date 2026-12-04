import { useEffect, useMemo, useRef, type PointerEvent } from "react";
import type { Results } from "../api";
import { LABELS, PLAYER, RES, RESOURCES, name, pct, points, real, swing } from "../format";
import type { Label, Moment, Target, View } from "../types";
import { Die } from "./Die";
import { Mark, MarkIcon } from "./Mark";

const WORD: Record<Label, string> = {
  Best: "Best",
  Good: "Good",
  Inaccuracy: "Inaccuracy",
  Mistake: "Mistake",
  Blunder: "Blunder",
  Decided: "Decided",
};

/** The rated decisions of the viewer, in order. */
export function useRated(view: View, results: Results, mainOnly: boolean) {
  return useMemo(() => {
    const list = view.decisions
      .filter((d) => !mainOnly || d.main)
      .map((d) => ({ d, m: results.moments[d.i] as Moment | undefined }));
    // Weighted by stakes, as analyze.game_accuracy: decisions where every
    // option is about as good count little (MIN_STAKES = 0.02).
    const scored = list.filter((x) => x.m && x.m.accuracy !== null && (x.m.stakes ?? 1) >= 0.02);
    const weight = scored.reduce((s, x) => s + (x.m!.stakes ?? 1), 0);
    const accuracy = weight > 0 ? scored.reduce((s, x) => s + x.m!.accuracy! * (x.m!.stakes ?? 1), 0) / weight : null;
    const counts = Object.fromEntries(LABELS.map((l) => [l, list.filter((x) => x.m?.label === l).length])) as Record<Label, number>;
    const done = list.filter((x) => x.m).length;
    return { list, accuracy, counts, done, total: list.length };
  }, [view, results.moments, mainOnly]);
}
export type Rated = ReturnType<typeof useRated>;

/** chess.com's eval bar: the viewer's chance to win, from the bottom. */
export function EvalBar({ p, viewer, flat }: { p: number | undefined; viewer: string; flat?: boolean }) {
  const v = p ?? 0.5;
  return (
    <div className={flat ? "evalbar flat" : "evalbar"} title={p === undefined ? "Not simulated yet" : `${name(viewer)}: ${pct(v)} estimated chance to win`}>
      <i style={{ [flat ? "width" : "height"]: `${v * 100}%`, background: p === undefined ? "var(--line)" : undefined }} />
      <b className={v >= 0.5 ? "low" : "high"}>{p === undefined ? "" : Math.round(v * 100)}</b>
    </div>
  );
}

/** The viewer's win chance over the whole game, with the rated mistakes on it. */
export function Graph({ view, cursor, results, rated, go }: { view: View; cursor: number; results: Results; rated: Rated; go(i: number): void }) {
  const N = view.log.length;
  const W = 400;
  const H = 72;
  const xs = (i: number) => (i / Math.max(1, N)) * W;
  const ys = (p: number) => H - p * H;
  const path = useMemo(() => {
    const pts: string[] = [];
    for (let i = 0; i <= N; i++) {
      const q = results.positions[i];
      if (q) pts.push(`${xs(i).toFixed(1)},${ys(q.p).toFixed(1)}`);
    }
    return pts;
  }, [results.positions, N]);
  const area = path.length ? `M${path[0].split(",")[0]},${H} L${path.join(" L")} L${path[path.length - 1].split(",")[0]},${H} Z` : "";
  const svg = useRef<SVGSVGElement>(null);
  const scrub = (e: PointerEvent<SVGSVGElement>) => {
    if (e.type === "pointermove" && !e.buttons) return;
    const r = svg.current!.getBoundingClientRect();
    go(Math.round(((e.clientX - r.left) / r.width) * N));
  };
  // Turn boundaries every ten turns, for orientation only.
  const ticks = useMemo(() => {
    const out: { i: number; t: number }[] = [];
    view.log.forEach((e, i) => {
      if (e.turn % 10 === 0 && e.turn > 0 && (i === 0 || view.log[i - 1].turn !== e.turn)) out.push({ i, t: e.turn });
    });
    return out;
  }, [view]);
  return (
    <div className="graph">
      <svg ref={svg} viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" onPointerDown={scrub} onPointerMove={scrub}>
        <rect width={W} height={H} className="g-bg" />
        {area && <path d={area} className="g-area" />}
        <line x1="0" x2={W} y1={H / 2} y2={H / 2} className="g-mid" />
        {ticks.map((t) => <line key={t.i} x1={xs(t.i)} x2={xs(t.i)} y1={H - 4} y2={H} className="g-tick" />)}
        <line x1={xs(cursor)} x2={xs(cursor)} y1="0" y2={H} className="g-cursor" />
      </svg>
      <div className="g-marks">
        {rated.list.map(({ d, m }) =>
          m && (m.label === "Mistake" || m.label === "Blunder" || m.label === "Inaccuracy") ? (
            <button key={d.i} style={{ left: `${(xs(d.i + 1) / W) * 100}%`, top: `${(1 - (results.positions[d.i + 1]?.p ?? 0.5)) * 100}%` }}
              onClick={() => go(d.i + 1)} aria-label={`${m.label}, turn ${d.turn}`} className={`g-dot l-${m.label}`} />
          ) : null,
        )}
      </div>
    </div>
  );
}

/** Accuracy and the count of each rating, for the seat under review. */
export function Summary({ view, rated, setViewer }: { view: View; rated: Rated; setViewer(c: string): void }) {
  return (
    <section className="summary">
      <div className="seats">
        {view.colors.map((c) => {
          const me = c === view.viewer;
          return (
            <button key={c} className={me ? "seat on" : "seat"} onClick={() => setViewer(c)} title={me ? undefined : `Review from ${name(c)}'s seat`}>
              <i className="sq" style={{ background: PLAYER[c] }} />
              <span>{name(c)}{c === view.winner ? <small> won</small> : null}</span>
              <b className="num">{me ? (rated.accuracy === null ? "–" : rated.accuracy.toFixed(1)) : "–"}</b>
            </button>
          );
        })}
      </div>
      <div className="counts">
        {LABELS.map((l) => (
          <span key={l} title={l}>
            <MarkIcon label={l} size={15} />
            <b className="num">{rated.counts[l]}</b>
          </span>
        ))}
        <span className="muted num right">{rated.done < rated.total ? `${rated.done}/${rated.total} rated` : `${rated.total} decisions`}</span>
      </div>
    </section>
  );
}

/** What the selected action was worth, and what was better. */
export function Current({ view, cursor, results, moment, isDecision, showBest, setShowBest, onHover, more }: {
  view: View; cursor: number; results: Results; moment: Moment | undefined; isDecision: boolean;
  showBest: boolean; setShowBest(v: boolean): void; onHover(t: Target): void; more(): void;
}) {
  const entry = view.log[cursor - 1];
  const here = results.positions[cursor];
  if (!entry) return <section className="current"><p className="muted">Start of the game</p></section>;
  const who = name(view.colors[entry.by], view.viewer);

  if (!isDecision || !moment) {
    return (
      <section className="current">
        <div className="c-head">
          <i className="sq" style={{ background: PLAYER[view.colors[entry.by]] }} />
          <span className="c-text">{who} · {entry.text}</span>
          {real(here) && <b className={here!.d! > 0 ? "num up" : "num down"}>{points(here!.d!)}</b>}
        </div>
        {isDecision && <p className="muted">Not rated yet</p>}
      </section>
    );
  }

  const options = [...moment.options].sort((a, b) => b.win - a.win);
  const best = moment.options.find((o) => o.best)!;
  const advice = moment.advice;
  return (
    <section className="current">
      <div className="c-head">
        <MarkIcon label={moment.label} size={20} />
        <b className={`c-label t-${moment.label}`}>{WORD[moment.label]}</b>
        {moment.label !== "Decided" && moment.loss > 0.0005 && <b className="num down">{points(-moment.loss)}</b>}
        <span className="spacer" />
        {!best.played && (
          <button className={showBest ? "tog on" : "tog"} onClick={() => setShowBest(!showBest)} aria-pressed={showBest}>Best on board</button>
        )}
      </div>
      <table className="opts">
        <tbody>
          {options.map((o, k) => (
            <tr key={k} className={o.played ? "played" : undefined} onPointerEnter={() => onHover(o.target)} onPointerLeave={() => onHover(null)}>
              <td className="o-mark">{o.played ? <MarkIcon label={moment.label} size={14} /> : o.best ? <MarkIcon label="Best" size={14} /> : null}</td>
              <td className="o-text">
                {o.text}
                {o.suggested && <small className="bot" title={`${advice?.bot ?? "The bot"} suggests this`}>bot</small>}
              </td>
              <td className="num o-win">{pct(o.win)}</td>
              <td className="num o-d muted">{o.best ? "" : points(o.win - best.win)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className="c-foot muted">
        <span className="num">{moment.n ? `${moment.n} worlds` : ""}</span>
        {advice?.reason && <span title={advice.reason}>{advice.bot}: {advice.reason}</span>}
        <span className="spacer" />
        {moment.done && <button className="link" onClick={more}>More worlds</button>}
      </div>
    </section>
  );
}

/** Every action, grouped by turn; the viewer's rated decisions carry their mark. */
export function Moves({ view, cursor, results, rated, threshold, go }: { view: View; cursor: number; results: Results; rated: Rated; threshold: number; go(i: number): void }) {
  const labels = useMemo(() => new Map(rated.list.filter((x) => x.m).map((x) => [x.d.i, x.m!.label])), [rated]);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const row = box.current?.querySelector<HTMLElement>("[aria-current]");
    if (!row || !box.current) return;
    const b = box.current.getBoundingClientRect();
    const r = row.getBoundingClientRect();
    if (r.top < b.top || r.bottom > b.bottom) box.current.scrollTop += r.top - b.top - b.height / 3;
  }, [cursor]);
  return (
    <div className="moves" ref={box}>
      {view.log.map((e, k) => {
        const first = k === 0 || view.log[k - 1].turn !== e.turn;
        const label = labels.get(k);
        const q = swing(results.positions[k + 1], threshold) ? results.positions[k + 1] : undefined;
        const mine = view.colors[e.by] === view.viewer;
        return (
          <button key={k} className={mine ? "mv mine" : "mv"} aria-current={k === cursor - 1 || undefined} onClick={() => go(k + 1)}>
            <span className="mv-turn num">{first ? e.turn : ""}</span>
            <i className="sq" style={{ background: PLAYER[view.colors[e.by]] }} />
            <span className="mv-text">{e.dice ? `Rolled ${e.dice[0] + e.dice[1]}` : e.text}</span>
            <span className="mv-mark">{label && label !== "Decided" && <MarkIcon label={label} size={14} />}</span>
            <span className={`mv-d num ${real(q) ? (q!.d! > 0 ? "up" : "down") : ""}`}>{real(q) ? points(q!.d!) : ""}</span>
          </button>
        );
      })}
    </div>
  );
}

/** A player as chess.com shows one above or below the board. */
export function Strip({ view, cursor, seat, rolling }: { view: View; cursor: number; seat: number; rolling: number }) {
  const color = view.colors[seat];
  const frame = view.frames[cursor];
  const p = frame.p[seat];
  const me = color === view.viewer;
  const vp = me ? frame.vpTrue : p.vp;
  const last = view.log[cursor - 1];
  const dice = last && view.colors[last.by] === color ? [...view.log.slice(0, cursor)].reverse().find((e) => e.turn === last.turn && e.dice)?.dice : null;
  const devs = Object.entries(frame.devs ?? {}).filter(([, n]) => n > 0);
  return (
    <div className={me ? "strip me" : "strip"} data-seat={color}>
      <i className="sq big" style={{ background: PLAYER[color] }} />
      <span className="s-name">{name(color, view.viewer)}</span>
      <span className="s-stat num" data-cards><small>cards</small>{p.res}</span>
      <span className="s-stat num"><small>dev</small>{p.dev}</span>
      <span className="s-stat num"><small>knights</small>{p.knights}</span>
      <span className="s-stat num"><small>road</small>{p.road}</span>
      {p.lr && <span className="tag" title="Longest road"><span className="long">Longest road</span><span className="short">LR</span></span>}
      {p.la && <span className="tag" title="Largest army"><span className="long">Largest army</span><span className="short">LA</span></span>}
      <span className="spacer" />
      {dice && <span className="dice"><Die value={dice[0]} size={20} rolling={rolling} /><Die value={dice[1]} size={20} rolling={rolling} /></span>}
      <span className="s-vp num"><b>{vp}</b><small>/{view.vpsToWin}</small></span>
      {me && (
        <div className="hand">
          {RESOURCES.map((r, k) => (
            <span key={r} className={frame.hand[k] ? "card" : "card none"} data-res={k} title={RES[r].name} style={frame.hand[k] ? { background: RES[r].fill, color: r === "WOOD" || r === "BRICK" ? "#fff" : "#1c1b19" } : undefined}>
              <b className="num">{frame.hand[k]}</b>
            </span>
          ))}
          {devs.map(([d, n]) => <span key={d} className="devcard num">{n} {d.replace(/_/g, " ").toLowerCase()}</span>)}
        </div>
      )}
    </div>
  );
}

export { Mark };
