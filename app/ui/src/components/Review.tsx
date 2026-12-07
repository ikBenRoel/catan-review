import { useEffect, useMemo, useRef, useState, type PointerEvent } from "react";
import type { Results, SeatSummary } from "../api";
import { LABELS, PLAYER, RES, RESOURCES, name, pct, points, real, step, swing } from "../format";
import type { Label, Moment, Target, View } from "../types";
import { Disc, Mark } from "./Mark";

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
    const decided = list.filter((x) => x.m?.label === "Decided").length;
    return { list, accuracy, counts, done, decided, total: list.length };
  }, [view, results.moments, mainOnly]);
}
export type Rated = ReturnType<typeof useRated>;

const KIND: Record<string, string> = { trade: "Trade", robber: "Robber", build: "Building", dev: "Development card", turn: "Turn" };
const kindName = (k: string) => KIND[k] ?? k.charAt(0).toUpperCase() + k.slice(1);

/** The viewer's chance to win, filling from the bottom. */
export function EvalBar({ p, viewer }: { p: number | undefined; viewer: string }) {
  return (
    <div className="evalbar-wrap">
      <div className="evalbar" title={p === undefined ? "Not simulated yet" : `${name(viewer)}: ${pct(p)} estimated chance to win`}>
        <div className="you" style={{ height: `${(p ?? 0) * 100}%` }} />
        <div className="v num">{p === undefined ? "" : pct(p)}</div>
      </div>
    </div>
  );
}

/** The viewer's win chance over the whole game, with the rated mistakes on it. */
export function Graph({ view, cursor, results, rated, go }: { view: View; cursor: number; results: Results; rated: Rated; go(i: number): void }) {
  const N = view.log.length;
  const W = 1000;
  const H = 150;
  const xs = (i: number) => (i / Math.max(1, N)) * W;
  const ys = (p: number) => 4 + (1 - Math.max(0, Math.min(1, p))) * (H - 8);
  const { line, area, band, start, end } = useMemo(() => {
    const pts: [number, number, number][] = [];
    for (let i = 0; i <= N; i++) {
      const q = results.positions[i];
      if (q) pts.push([xs(i), q.p, q.se]);
    }
    if (!pts.length) return { line: "", area: "", band: "", start: undefined, end: undefined };
    const xy = (x: number, p: number) => `${x.toFixed(1)},${ys(p).toFixed(1)}`;
    const line = "M" + pts.map(([x, p]) => xy(x, p)).join(" L");
    const area = `${line} L${pts[pts.length - 1][0].toFixed(1)},${H} L${pts[0][0].toFixed(1)},${H} Z`;
    const up = pts.map(([x, p, se]) => xy(x, p + 2 * se)).join(" L");
    const down = [...pts].reverse().map(([x, p, se]) => xy(x, p - 2 * se)).join(" L");
    return { line, area, band: `M${up} L${down} Z`, start: results.positions[0]?.p, end: results.positions[N]?.p };
  }, [results.positions, N]);
  const svg = useRef<SVGSVGElement>(null);
  const scrub = (e: PointerEvent<SVGSVGElement>) => {
    if (e.type === "pointermove" && !e.buttons) return;
    const r = svg.current!.getBoundingClientRect();
    go(Math.round(((e.clientX - r.left) / r.width) * N));
  };
  const ticks = useMemo(() => {
    const out: { i: number; t: number }[] = [];
    view.log.forEach((e, i) => {
      if (e.turn % 10 === 0 && e.turn > 0 && (i === 0 || view.log[i - 1].turn !== e.turn)) out.push({ i, t: e.turn });
    });
    return out;
  }, [view]);
  return (
    <div className="graph">
      <h3>
        <span>Your chance to win, action by action</span>
        <span className="num">{start !== undefined ? `start ${pct(start)}` : "not simulated yet"}{end !== undefined ? ` · end ${pct(end)}` : ""}</span>
      </h3>
      <div className="g-plot">
        <svg ref={svg} viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" onPointerDown={scrub} onPointerMove={scrub}>
          {[0, 0.25, 0.75, 1].map((g) => <line key={g} x1="0" x2={W} y1={ys(g)} y2={ys(g)} className="g-grid" />)}
          <line x1="0" x2={W} y1={ys(0.5)} y2={ys(0.5)} className="g-mid" />
          {band && <path d={band} className="g-band" />}
          {area && <path d={area} className="g-area" />}
          {line && <path d={line} className="g-line" />}
          <line x1={xs(cursor)} x2={xs(cursor)} y1="0" y2={H} className="g-cursor" />
        </svg>
        <div className="g-marks">
          {rated.list.map(({ d, m }) =>
            m && (m.label === "Mistake" || m.label === "Blunder" || m.label === "Inaccuracy") ? (
              <button key={d.i} style={{ left: `${(xs(d.i + 1) / W) * 100}%`, top: `${(ys(results.positions[d.i + 1]?.p ?? 0.5) / H) * 100}%` }}
                onClick={() => go(d.i + 1)} aria-label={`${m.label}, turn ${d.turn}`} title={`${m.label}, turn ${d.turn}`} className={`g-dot l-${m.label}`} />
            ) : null,
          )}
        </div>
      </div>
      <div className="g-axis num">
        {ticks.map((t) => <span key={t.i} style={{ left: `${(xs(t.i) / W) * 100}%` }}>T{t.t}</span>)}
      </div>
    </div>
  );
}

/** Accuracy and the count of each rating; a count filters the decision list. */
export function Summary({ view, rated, others, setViewer, only, setOnly }: {
  view: View; rated: Rated; others: Record<string, SeatSummary>; setViewer(c: string): void;
  only: Label | null; setOnly(l: Label | null): void;
}) {
  const scored = rated.done - rated.decided;
  return (
    <div className="box summary">
      <div className="acc-row">
        <div className="acc num">{rated.accuracy === null ? "–" : rated.accuracy.toFixed(1)}</div>
        <div>
          <strong>Accuracy</strong>
          <small>
            {rated.done < rated.total ? `${rated.done} of ${rated.total} decisions rated so far` : `${scored} decisions scored`}
            {rated.decided ? `, ${rated.decided} after the game was decided` : ""}
          </small>
        </div>
      </div>
      <div className="counts">
        {LABELS.map((l) => (
          <button key={l} className="count" aria-pressed={only === l} onClick={() => setOnly(only === l ? null : l)}>
            <b className={`t-${l} num`}>{rated.counts[l]}</b>
            <span>{l}</span>
          </button>
        ))}
      </div>
      {view.colors.length > 1 && (
        <div className="seats">
          Review from
          {view.colors.map((c) => {
            const s = others[c];
            const acc = c === view.viewer ? rated.accuracy : s?.accuracy;
            return (
              <button key={c} className="chip" aria-pressed={c === view.viewer} onClick={() => setViewer(c)}
                title={c === view.viewer ? "The seat under review" : `Review from ${name(c)}'s seat`}>
                <span className="dot sm" style={{ background: PLAYER[c], marginRight: 6, verticalAlign: -1 }} />
                {name(c)}{acc != null ? ` · ${acc.toFixed(1)}` : ""}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}

/** How the game ended. */
function Result({ view }: { view: View }) {
  if (!view.winner) return null;
  const order = [view.winner, ...view.colors.filter((c) => c !== view.winner)];
  return (
    <div className="result-line">
      <span className="dot" style={{ background: PLAYER[view.winner] }} />
      {view.winner === view.viewer ? "You won" : `${name(view.winner)} won`}
      <span className="num">{order.map((c) => view.finalVP[c] ?? "–").join("–")}</span>
    </div>
  );
}

/** What the selected action was worth, and what was better. */
export function Current({ view, cursor, results, moment, isDecision, busy, showBest, setShowBest, onHover, more }: {
  view: View; cursor: number; results: Results; moment: Moment | undefined; isDecision: boolean; busy: boolean;
  showBest: boolean; setShowBest(v: boolean): void; onHover(t: Target): void; more(): void;
}) {
  const [all, setAll] = useState(false);
  const entry = view.log[cursor - 1];
  const here = results.positions[cursor];
  const next = view.decisions.find((d) => d.i + 1 > cursor);

  if (!entry || !isDecision || !moment) {
    return (
      <div className="box moment">
        <h2 className="small">
          {entry && isDecision && busy && <span className="spinner" aria-hidden />}
          {!entry ? "Start of the game" : isDecision ? (busy ? "Rating this decision…" : "Not rated yet") : "No decision of yours here"}
        </h2>
        <p className="sub">
          {entry && isDecision
            ? busy
              ? "The engine is playing out every option in simulated games. This can take a while."
              : "This decision is waiting for the engine."
            : `Step through the game, or jump to ${next ? `your next decision on turn ${next.turn}` : "a decision in the list"}.`}
        </p>
        {entry && (
          <div className="cmp">
            <div className="row">
              <span className="k">{name(view.colors[entry.by], view.viewer)}</span>
              <span>{entry.text}</span>
              {real(here) ? <span className={here!.d! > 0 ? "w num up" : "w num down"}>{points(here!.d!)}</span> : <span />}
            </div>
          </div>
        )}
        {cursor === view.log.length && <Result view={view} />}
      </div>
    );
  }

  const options = [...moment.options].sort((a, b) => b.win - a.win);
  const played = moment.options.find((o) => o.played);
  // Old saved analyses carry no `clear`: they always showed the best move.
  const clear = moment.clear !== false;
  const best = clear ? moment.options.find((o) => o.best && !o.played) : undefined;
  const then = best?.plan?.slice(1) ?? [];
  const short = options.filter((o, k) => k < 4 || o.played);
  const foldable = options.length > short.length + 1;
  const rows = all || !foldable ? options : short;
  const advice = moment.advice;
  const lost = Math.round(moment.loss * 100);

  let why: string;
  if (moment.label === "Decided") why = (played?.win ?? 0) > 0.98 ? "You were winning in every simulation, whatever you chose here." : "No option won in any simulation from here, so this move isn't scored.";
  else if (!best && played && options[0] === played) why = "You chose the option with the highest estimated chance to win, based on what you could see at that moment.";
  else if (!clear) why = moment.label === "Good" || moment.label === "Best" ? "No option is clearly better: the gap is within the noise of the simulations." : "Behind the top option, but the gap is within the noise of the simulations.";
  else if (moment.label === "Good") why = `The best option was played out the same way. The gap of ${lost} points is small, so your move counts as good.`;
  else why = `Every option was played out in the same simulated worlds. Your move gave up about ${lost} points of win chance.`;

  return (
    <div className="box moment">
      <h2><Disc label={moment.label} /><span className={`t-${moment.label}`}>{moment.label}</span></h2>
      <div className="sub">Turn {entry.turn} · {kindName(entry.kind)}{moment.n ? ` · ${moment.n} worlds` : ""}</div>
      <div className="cmp">
        <div className="row" onPointerEnter={() => onHover(played?.target ?? null)} onPointerLeave={() => onHover(null)}>
          <span className="k">You</span><span>{played?.text ?? entry.text}</span><span className="w num">{played ? pct(played.win) : ""}</span>
        </div>
        {best && (
          <div className="row" onPointerEnter={() => onHover(best.target ?? best.planAt ?? null)} onPointerLeave={() => onHover(null)}>
            <span className="k t-Best">Best</span><span>{best.text}</span><span className="w num t-Best">{pct(best.win)}</span>
            {then.length > 0 && <span className="then">then {then.map(step).join(" · ")}</span>}
          </div>
        )}
      </div>
      <p className="why">{why}</p>
      <div className="alts">
        <h3>Options compared</h3>
        {rows.map((o, k) => (
          <div key={k} className={o.played ? "alt played" : "alt"} onPointerEnter={() => onHover(o.target ?? o.planAt ?? null)} onPointerLeave={() => onHover(null)}>
            <div className="lbl">
              <i style={{ width: `${Math.max(2, o.win * 100)}%` }} />
              <span>{o.text}{o.played ? " · your move" : ""}{o.suggested && <small className="bot" title={`${advice?.bot ?? "The bot"} suggests this`}>bot</small>}</span>
            </div>
            <span className="p num">{pct(o.win)}</span>
          </div>
        ))}
      </div>
      <div className="m-foot">
        {foldable && <button className="link" onClick={() => setAll(!all)}>{all ? "Fewer options" : `All ${options.length} options`}</button>}
        {best && (best.target || best.planAt) && (
          <button className="chip" aria-pressed={showBest} onClick={() => setShowBest(!showBest)}>Best move on the board</button>
        )}
        <span className="spacer" />
        {moment.done && <button className="link" onClick={more}>Simulate more worlds</button>}
        {advice?.reason && <span className="reason">{advice.bot}: {advice.reason}</span>}
      </div>
      {cursor === view.log.length && <Result view={view} />}
    </div>
  );
}

export type MoveFilter = "all" | "mine" | "errors";
const ERRORS = new Set<Label>(["Inaccuracy", "Mistake", "Blunder"]);

/** Scrolls only the list itself, never the page. */
function useKeepInView(box: React.RefObject<HTMLDivElement | null>, deps: unknown[]) {
  useEffect(() => {
    const el = box.current;
    const row = el?.querySelector<HTMLElement>(".on");
    if (!el || !row) return;
    const top = row.getBoundingClientRect().top - el.getBoundingClientRect().top + el.scrollTop;
    if (top < el.scrollTop) el.scrollTop = top - 8;
    else if (top + row.offsetHeight > el.scrollTop + el.clientHeight) el.scrollTop = top + row.offsetHeight - el.clientHeight + 8;
  }, deps);
}

/** Your decisions (with a filter), or the whole game log. */
export function Moves({ view, cursor, results, rated, threshold, filter, setFilter, only, setOnly, go }: {
  view: View; cursor: number; results: Results; rated: Rated; threshold: number;
  filter: MoveFilter; setFilter(f: MoveFilter): void; only: Label | null; setOnly(l: Label | null): void; go(i: number): void;
}) {
  const decisionsTab = filter !== "all";
  const moments = useMemo(() => new Map(rated.list.filter((x) => x.m).map((x) => [x.d.i, x.m!])), [rated]);
  const shown = useMemo(() => rated.list.filter(({ m }) => {
    if (only) return m?.label === only;
    if (filter === "errors") return m && ERRORS.has(m.label);
    return true;
  }), [rated, filter, only]);
  const list = useRef<HTMLDivElement>(null);
  const log = useRef<HTMLDivElement>(null);
  useKeepInView(list, [cursor, filter, only]);
  useKeepInView(log, [cursor, filter]);

  const tab = (decisions: boolean) => { setOnly(null); setFilter(decisions ? "mine" : "all"); };
  const chip = (f: MoveFilter) => { setOnly(null); setFilter(f); };
  let lastTurn: number | null = null;
  return (
    <div className="box">
      <div className="tabs" role="tablist">
        <button className="tab" role="tab" aria-selected={decisionsTab} onClick={() => tab(true)}>Your decisions<span className="num">{rated.total}</span></button>
        <button className="tab" role="tab" aria-selected={!decisionsTab} onClick={() => tab(false)}>Game log<span className="num">{view.log.length}</span></button>
      </div>
      {decisionsTab ? (
        <>
          <div className="list-head">
            <button className="chip" aria-pressed={filter === "mine" && !only} onClick={() => chip("mine")}>All</button>
            <button className="chip" aria-pressed={filter === "errors" && !only} onClick={() => chip("errors")}>Inaccuracies and worse</button>
            {only && <button className="chip" aria-pressed onClick={() => setOnly(null)}>Only {only} ×</button>}
          </div>
          <div className="list" ref={list}>
            {shown.map(({ d, m }) => (
              <button key={d.i} className={d.i === cursor - 1 ? "item on" : "item"} onClick={() => go(d.i + 1)}>
                {m ? <Disc label={m.label} /> : <span className="mark Decided" title="Not rated yet">·</span>}
                <span className="tx"><span className="tn">Turn {d.turn}</span>{d.text}</span>
                <span className="wv num">
                  {m && m.label !== "Decided" && m.label !== "Best" && m.loss >= 0.005 ? <span className={`t-${m.label}`}>{points(-m.loss)}</span> : m && m.label !== "Decided" ? pct(m.playedWin) : ""}
                </span>
              </button>
            ))}
            {!shown.length && <p className="none">{rated.total ? "No decisions in this group." : "No rated decisions yet."}</p>}
          </div>
        </>
      ) : (
        <div className="log" ref={log}>
          {view.log.map((e, k) => {
            const head = e.turn !== lastTurn ? <div className="turnrow">Turn {e.turn}</div> : null;
            lastTurn = e.turn;
            const m = moments.get(k);
            const q = !m && swing(results.positions[k + 1], threshold) ? results.positions[k + 1] : undefined;
            return (
              <div key={k} style={{ display: "contents" }}>
                {head}
                <button className={k === cursor - 1 ? "on" : undefined} onClick={() => go(k + 1)}>
                  <span className="tn num">{k + 1}</span>
                  <span className="dot sm" style={{ background: PLAYER[view.colors[e.by]] }} />
                  {m && <Disc label={m.label} small />}
                  <span className="tx">{e.text}</span>
                  {q && <span className={q.d! > 0 ? "chg num up" : "chg num down"}>{points(q.d!)}</span>}
                </button>
              </div>
            );
          })}
          <Result view={view} />
        </div>
      )}
    </div>
  );
}

/** One card per player, as in the artifact; yours shows your hand. */
export function Players({ view, cursor }: { view: View; cursor: number }) {
  const frame = view.frames[cursor];
  const turnSeat = view.log[cursor]?.by ?? -1;
  // The viewer first.
  const seats = view.colors.map((_, k) => k).sort((a, b) => Number(view.colors[b] === view.viewer) - Number(view.colors[a] === view.viewer));
  return (
    <div className="players">
      {seats.map((seat) => {
        const color = view.colors[seat];
        const p = frame.p[seat];
        const me = color === view.viewer;
        const devs = Object.entries(frame.devs ?? {}).filter(([, n]) => n > 0);
        return (
          <div key={color} className={seat === turnSeat ? "pl turn" : "pl"} data-seat={color}>
            <div className="name">
              <span className="dot" style={{ background: PLAYER[color] }} />
              {name(color, view.viewer)}
              <span className="vp num" title={me ? "Victory points, hidden ones included" : "Visible victory points"}>
                {me ? frame.vpTrue : p.vp}<small>/{view.vpsToWin}</small>
              </span>
            </div>
            <div className="stats num">
              <span data-cards>{p.res} cards</span><span>{p.dev} dev</span><span>{p.knights} knights</span><span>road {p.road}</span>
              {p.lr && <span className="badge">Longest road</span>}
              {p.la && <span className="badge">Largest army</span>}
            </div>
            {me && (
              <div className="hand">
                {RESOURCES.map((r, k) => frame.hand[k] ? (
                  <span key={r} className="card num" data-res={k} style={{ background: RES[r].fill }}>{frame.hand[k]} {RES[r].name}</span>
                ) : null)}
                {!frame.hand.some(Boolean) && <span className="stats">No cards</span>}
                {devs.map(([d, n]) => <span key={d} className="badge num">{n}× {d.replace(/_/g, " ").toLowerCase()}</span>)}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}

export { Mark };
