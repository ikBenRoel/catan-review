import { Fragment, useEffect, useMemo, useRef, useState, type PointerEvent } from "react";
import type { Results, SeatSummary } from "../api";
import { LABELS, PLAYER, RES, RESOURCES, name, pct, points, real, step, swing } from "../format";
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
    const scored = list.filter((x) => x.m && x.m.accuracy !== null && x.m.stakes != null && x.m.stakes >= 0.02 - 1e-9);
    const weight = scored.reduce((s, x) => s + x.m!.stakes!, 0);
    const accuracy = weight > 0 ? scored.reduce((s, x) => s + x.m!.accuracy! * x.m!.stakes!, 0) / weight : null;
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
  const H = 100;
  const xs = (i: number) => (i / Math.max(1, N)) * W;
  // 1 unit inset, so a line at 0% or 100% stays visible.
  const ys = (p: number) => H - 1 - Math.max(0, Math.min(1, p)) * (H - 2);
  const { line, spread, range } = useMemo(() => {
    const pts: [number, number, number][] = [];
    for (let i = 0; i <= N; i++) {
      const q = results.positions[i];
      if (q) pts.push([xs(i), q.p, q.se]);
    }
    if (!pts.length) return { line: "", spread: "", range: 1 };
    const xy = (x: number, p: number) => `${x.toFixed(1)},${ys(p).toFixed(1)}`;
    const line = pts.map(([x, p]) => xy(x, p)).join(" L");
    const up = pts.map(([x, p, se]) => xy(x, p + 2 * se)).join(" L");
    const down = [...pts].reverse().map(([x, p, se]) => xy(x, p - 2 * se)).join(" L");
    // Height follows how far the game moved after the start (every game starts near even).
    const ps = pts.slice(1).map(([, p]) => p);
    return { line, spread: `M${up} L${down} Z`, range: ps.length ? Math.max(...ps) - Math.min(...ps) : 1 };
  }, [results.positions, N]);
  const svg = useRef<SVGSVGElement>(null);
  const scrub = (e: PointerEvent<SVGSVGElement>) => {
    if (e.type === "pointermove" && !e.buttons) return;
    const r = svg.current!.getBoundingClientRect();
    go(Math.round(((e.clientX - r.left) / r.width) * N));
  };
  // Every tenth turn, for orientation only.
  const ticks = useMemo(() => {
    const out: { i: number; t: number }[] = [];
    view.log.forEach((e, i) => {
      if (e.turn % 10 === 0 && e.turn > 0 && (i === 0 || view.log[i - 1].turn !== e.turn)) out.push({ i, t: e.turn });
    });
    return out;
  }, [view]);
  return (
    <div className="graph">
      {/* The axis is always 0-100%; a flat game just gets a shorter plot. */}
      <div className="g-plot" style={{ height: Math.round(76 + 56 * Math.min(1, range / 0.5)) }}>
        <span className="g-y y100 num">100</span>
        <span className="g-y y50 num">50</span>
        <span className="g-y y0 num">0</span>
        <svg ref={svg} viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" onPointerDown={scrub} onPointerMove={scrub}>
          <line x1="0" x2={W} y1={ys(1)} y2={ys(1)} className="g-grid" />
          <line x1="0" x2={W} y1={ys(0)} y2={ys(0)} className="g-base" />
          {spread && <path d={spread} className="g-band" />}
          <line x1="0" x2={W} y1={H / 2} y2={H / 2} className="g-mid" />
          {ticks.map((t) => <line key={t.i} x1={xs(t.i)} x2={xs(t.i)} y1="0" y2={H} className="g-grid" />)}
          {line && <path d={`M${line}`} className="g-line" />}
          <line x1={xs(cursor)} x2={xs(cursor)} y1="0" y2={H} className="g-cursor" />
        </svg>
        <div className="g-marks">
          {rated.list.map(({ d, m }) =>
            m && (m.label === "Mistake" || m.label === "Blunder" || m.label === "Inaccuracy") ? (
              <button key={d.i} style={{ left: `${(xs(d.i + 1) / W) * 100}%`, top: `${(1 - (results.positions[d.i + 1]?.p ?? 0.5)) * 100}%` }}
                onClick={() => go(d.i + 1)} aria-label={`${m.label}, turn ${d.turn}`} title={`${m.label}, turn ${d.turn}`} className={`g-dot l-${m.label}`} />
            ) : null,
          )}
          {results.positions[cursor] && (
            <i className="g-now" style={{ left: `${(xs(cursor) / W) * 100}%`, top: `${(1 - Math.max(0, Math.min(1, results.positions[cursor].p))) * 100}%` }} />
          )}
        </div>
      </div>
      <div className="g-axis num">
        {ticks.map((t) => <span key={t.i} style={{ left: `${(xs(t.i) / W) * 100}%` }}>{t.t}</span>)}
      </div>
    </div>
  );
}

/** Another seat's accuracy, from its own (background) analysis. */
function Other({ s }: { s?: SeatSummary }) {
  if (!s || s.accuracy === null) return <em>{s && (s.analysed ?? s.done) ? "Analysing" : "Not analysed yet"}</em>;
  return <b className="num">{s.accuracy.toFixed(1)}{s.done < s.total ? <small> {Math.round((100 * s.done) / s.total)}%</small> : null}</b>;
}

/** Accuracy and the count of each rating, for the seat under review. */
export function Summary({ view, rated, others, setViewer }: { view: View; rated: Rated; others: Record<string, SeatSummary>; setViewer(c: string): void }) {
  return (
    <section className="summary">
      <div className="seats">
        {view.colors.map((c) => {
          const me = c === view.viewer;
          return (
            <button key={c} className={me ? "seat on" : "seat"} onClick={() => setViewer(c)} title={me ? "Accuracy, weighted by how much each decision mattered" : `Analyse from ${name(c)}'s seat`}>
              <i className="sq" style={{ background: PLAYER[c] }} />
              <span>{name(c)}{c === view.winner ? <small> won</small> : null}</span>
              {me ? <b className="num">{rated.accuracy === null ? "–" : rated.accuracy.toFixed(1)}</b> : <Other s={others[c]} />}
            </button>
          );
        })}
      </div>
      <div className="counts">
        {LABELS.map((l) => (
          <span key={l} title={l}>
            <MarkIcon label={l} size={18} />
            <b className="num">{rated.counts[l]}</b>
          </span>
        ))}
        <span className="muted num right">{rated.done < rated.total ? `${rated.done}/${rated.total} rated` : `${rated.total} decisions`}</span>
      </div>
    </section>
  );
}

/** How the game ended: the winner and the final score, winner first. */
function Result({ view }: { view: View }) {
  if (!view.winner) return null;
  const order = [view.winner, ...view.colors.filter((c) => c !== view.winner)];
  return (
    <div className="result-line">
      <i className="sq" style={{ background: PLAYER[view.winner] }} />
      <b>{name(view.winner, view.viewer) === "You" ? "You won" : `${name(view.winner)} won`}</b>
      <span className="num">{order.map((c) => view.finalVP[c] ?? "–").join("–")}</span>
    </div>
  );
}

/** What the selected action was worth, and what was better. */
export function Current({ view, cursor, results, moment, isDecision, showBest, setShowBest, onHover, more }: {
  view: View; cursor: number; results: Results; moment: Moment | undefined; isDecision: boolean;
  showBest: boolean; setShowBest(v: boolean): void; onHover(t: Target): void; more(): void;
}) {
  const [all, setAll] = useState(false);
  const entry = view.log[cursor - 1];
  const here = results.positions[cursor];
  if (!entry) return <section className="current line"><p className="muted">Start of the game</p></section>;

  if (!isDecision || !moment) {
    return (
      <section className={isDecision ? "current" : "current line"}>
        <div className="c-head">
          <i className="sq" style={{ background: PLAYER[view.colors[entry.by]] }} />
          <span className="c-text">{entry.text}</span>
          {real(here) && <b className={here!.d! > 0 ? "num up" : "num down"}>{points(here!.d!)}</b>}
        </div>
        {isDecision && <p className="muted">Not rated yet</p>}
        {cursor === view.log.length && <Result view={view} />}
      </section>
    );
  }

  const options = [...moment.options].sort((a, b) => b.win - a.win);
  const top = options[0];
  const played = moment.options.find((o) => o.played);
  // Old saved analyses carry no `clear`: they always showed the best move.
  const clear = moment.clear !== false;
  const best = clear ? moment.options.find((o) => o.best && !o.played) : undefined;
  // The plan's first step is the best option itself: show only what follows.
  const then = best?.plan?.slice(1) ?? [];
  const short = options.filter((o, k) => k < 3 || o.played);
  // Folding away a single row saves nothing.
  const foldable = options.length > short.length + 1;
  const rows = all || !foldable ? options : short;
  const advice = moment.advice;
  return (
    <section className="current">
      <div className="c-head">
        <MarkIcon label={moment.label} size={24} />
        <b className={`c-label t-${moment.label}`}>{WORD[moment.label]}</b>
        {clear && moment.label !== "Decided" && moment.loss > 0.0005 && <b className="num down">{points(-moment.loss)}</b>}
        <span className="spacer" />
        {best && (best.target || best.planAt) && (
          <button className={showBest ? "tog on" : "tog"} onClick={() => setShowBest(!showBest)} aria-pressed={showBest}>Best on board</button>
        )}
      </div>
      {!clear && moment.label !== "Decided" && (
        <p className="c-note muted">
          {moment.label === "Good" || moment.label === "Best" ? "No clearly better move" : "Behind the top option, but within the noise"}
        </p>
      )}
      <table className="opts">
        <tbody>
          {rows.map((o, k) => (
            <Fragment key={k}>
              <tr className={o.played ? "played" : undefined} onPointerEnter={() => onHover(o.target ?? o.planAt ?? null)} onPointerLeave={() => onHover(null)}
                title={o === best ? "Highest estimated chance to win" : undefined}>
                <td className="o-mark">{o.played ? <MarkIcon label={moment.label} size={18} /> : o === best ? <MarkIcon label="Best" size={18} /> : null}</td>
                <td className="o-text">
                  {o.text}
                  {o.suggested && <small className="bot" title={`${advice?.bot ?? "The bot"} suggests this`}>bot</small>}
                </td>
                <td className="num o-win">{pct(o.win)}</td>
                <td className="num o-d muted">{o === top ? "" : points(o.win - top.win)}</td>
              </tr>
              {o === best && then.length > 0 && (
                <tr className="o-then" onPointerEnter={() => onHover(o.planAt ?? o.target)} onPointerLeave={() => onHover(null)}>
                  <td />
                  <td colSpan={3}><span className="muted">then</span> {then.map(step).join(" · ")}</td>
                </tr>
              )}
            </Fragment>
          ))}
        </tbody>
      </table>
      <div className="c-foot muted">
        <span className="num">{moment.n ? `${moment.n} worlds` : ""}</span>
        {foldable && <button className="link" onClick={() => setAll(!all)}>{all ? "Top 3" : `All ${options.length} options`}</button>}
        {advice?.reason && <span className="c-why" title={advice.reason}>{advice.bot}: {advice.reason}</span>}
        <span className="spacer" />
        {moment.done && <button className="link" onClick={more}>More worlds</button>}
      </div>
      {cursor === view.log.length && <Result view={view} />}
    </section>
  );
}

export type MoveFilter = "all" | "mine" | "errors";
const ERRORS = new Set<Label>(["Inaccuracy", "Mistake", "Blunder"]);

/** Every action, grouped by turn. The viewer's rated decisions carry their mark
 *  and what they cost; other rows show swings of the line. */
export function Moves({ view, cursor, results, rated, threshold, filter, setFilter, go }: {
  view: View; cursor: number; results: Results; rated: Rated; threshold: number;
  filter: MoveFilter; setFilter(f: MoveFilter): void; go(i: number): void;
}) {
  const moments = useMemo(() => new Map(rated.list.filter((x) => x.m).map((x) => [x.d.i, x.m!])), [rated]);
  const rows = useMemo(() => {
    if (filter === "all") return view.log.map((_, k) => k);
    if (filter === "mine") return rated.list.map((x) => x.d.i);
    return rated.list.filter((x) => x.m && ERRORS.has(x.m.label)).map((x) => x.d.i);
  }, [filter, view, rated]);
  const errors = useMemo(() => rated.list.filter((x) => x.m && ERRORS.has(x.m.label)).length, [rated]);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const row = box.current?.querySelector<HTMLElement>("[aria-current]");
    if (!row || !box.current) return;
    const b = box.current.getBoundingClientRect();
    const r = row.getBoundingClientRect();
    // Whole rows only: round to the row height so none is cut at the top.
    if (r.top < b.top || r.bottom > b.bottom) box.current.scrollTop = Math.round((box.current.scrollTop + r.top - b.top - b.height / 3) / r.height) * r.height;
  }, [cursor, filter]);
  const tabs: [MoveFilter, string, number][] = [["all", "All", view.log.length], ["mine", "Mine", rated.total], ["errors", "Errors", errors]];
  return (
    <div className="movelist">
      <div className="m-tabs" role="tablist">
        {tabs.map(([f, text, n]) => (
          <button key={f} role="tab" aria-selected={filter === f} onClick={() => setFilter(f)}>
            {text}<span className="num">{n}</span>
          </button>
        ))}
      </div>
      <div className="moves" ref={box}>
        {rows.map((k, n) => {
          const e = view.log[k];
          const first = n === 0 || view.log[rows[n - 1]].turn !== e.turn;
          const m = moments.get(k);
          const label = m && m.label !== "Decided" ? m.label : undefined;
          const q = !m && swing(results.positions[k + 1], threshold) ? results.positions[k + 1] : undefined;
          const mine = view.colors[e.by] === view.viewer;
          const cost = label && label !== "Best" && m!.loss >= 0.005 ? m!.loss : 0;
          return (
            <button key={k} className={mine ? "mv mine" : "mv"} aria-current={k === cursor - 1 || undefined} onClick={() => go(k + 1)}>
              <span className="mv-turn num">{first ? e.turn : ""}</span>
              <i className="sq" style={{ background: PLAYER[view.colors[e.by]] }} />
              <span className="mv-text">{e.dice ? `Rolled ${e.dice[0] + e.dice[1]}` : e.text}</span>
              <span className="mv-mark">{label && <MarkIcon label={label} size={18} />}</span>
              {cost ? (
                <span className={`mv-d num t-${label}`}>{points(-cost)}</span>
              ) : (
                <span className={`mv-d num ${real(q) ? (q!.d! > 0 ? "up" : "down") : ""}`}>{real(q) ? points(q!.d!) : ""}</span>
              )}
            </button>
          );
        })}
        {filter === "all" && <Result view={view} />}
        {!rows.length && <p className="muted m-none">{filter === "errors" ? "No inaccuracies, mistakes or blunders" : "No rated decisions yet"}</p>}
      </div>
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
