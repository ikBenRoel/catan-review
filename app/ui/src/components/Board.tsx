import { memo, useEffect, useMemo, useRef, useState } from "react";
import { PLAYER } from "../format";
import type { Board as BoardData, Label, Moment, Target, View } from "../types";
import { GLYPHS } from "./Art";
import { Mark } from "./Mark";

const S = 50;

/** Flat, muted land so the players' pieces carry the colour. */
export const LAND: Record<string, { fill: string; ink: string }> = {
  WOOD: { fill: "#4d6a45", ink: "#3f5939" },
  BRICK: { fill: "#a2593d", ink: "#8b4a31" },
  SHEEP: { fill: "#87a05c", ink: "#748b4d" },
  WHEAT: { fill: "#c7a24c", ink: "#b08d3c" },
  ORE: { fill: "#767d86", ink: "#666c74" },
  DESERT: { fill: "#a8987a", ink: "#958668" },
};

const hex = (x: number, y: number, r: number) =>
  Array.from({ length: 6 }, (_, k) => {
    const a = (Math.PI / 180) * (60 * k - 90);
    return `${(x + r * Math.cos(a)).toFixed(1)},${(y + r * Math.sin(a)).toFixed(1)}`;
  }).join(" ");

const Land = memo(function Land({ board }: { board: BoardData }) {
  return (
    <g>
      {board.ports.map((p, k) => {
        // A harbour: a shallow wedge from its two corners out to sea, and the
        // rate on a small square in the resource's colour (plain for 3:1).
        const [a, b] = p.nodes.map((id) => board.nodes[id].map((v) => v * S));
        const mx = (a[0] + b[0]) / 2;
        const my = (a[1] + b[1]) / 2;
        const tx = mx + (p.x * S - mx) * 0.62;
        const ty = my + (p.y * S - my) * 0.62;
        const look = p.res ? LAND[p.res] : null;
        return (
          <g key={`p${k}`} className="b-port">
            <polygon points={`${a[0]},${a[1]} ${b[0]},${b[1]} ${tx},${ty}`} className="b-dock" />
            <rect x={tx - 9} y={ty - 9} width="18" height="18" fill={look ? look.fill : "var(--port)"} />
            <text x={tx} y={ty + 3.3} textAnchor="middle" className={look ? "on-res" : undefined}>{p.res ? "2:1" : "3:1"}</text>
          </g>
        );
      })}
      {board.tiles.map((t) => {
        const x = t.x * S;
        const y = t.y * S;
        const hot = t.num === 6 || t.num === 8;
        const pips = t.num ? 6 - Math.abs(7 - t.num) : 0;
        const look = LAND[t.res ?? "DESERT"];
        return (
          <g key={t.id}>
            <polygon data-tile={t.id} points={hex(x, y, S * 0.95)} fill={look.fill} />
            <g fill={look.ink} transform={`translate(${x - 11} ${y - (t.num ? 36 : 11)}) scale(${22 / 24})`}>{GLYPHS[t.res ?? "DESERT"]}</g>
            {t.num && (
              <g className={hot ? "b-num hot" : "b-num"}>
                <circle cx={x} cy={y + 6} r={S * 0.3} fill="var(--token)" />
                <text x={x} y={y + 10} textAnchor="middle">{t.num}</text>
                {Array.from({ length: pips }, (_, k) => (
                  <circle key={k} cx={x + (k - (pips - 1) / 2) * 3.4} cy={y + 15.5} r="1.2" />
                ))}
              </g>
            )}
          </g>
        );
      })}
    </g>
  );
});

function at(board: BoardData, target: NonNullable<Target>) {
  const node = (id: number) => board.nodes[id].map((v) => v * S);
  if ("node" in target) {
    const [x, y] = node(target.node);
    return { x, y, line: null as number[][] | null, tile: false };
  }
  if ("tile" in target) {
    const t = board.tiles.find((q) => q.id === target.tile)!;
    return { x: t.x * S, y: t.y * S, line: null, tile: true };
  }
  const line = [node(target.edge[0]), node(target.edge[1])];
  return { x: (line[0][0] + line[1][0]) / 2, y: (line[0][1] + line[1][1]) / 2, line, tile: false };
}

/** A later build's step number: a small solid disc, at least ~9 px on screen. */
function Step({ x, y, n, unit }: { x: number; y: number; n: number; unit: number }) {
  const f = Math.max(10.5, 9.5 / unit); // font size in board units
  return (
    <g className="b-spot b-later">
      <circle cx={x} cy={y} r={f * 0.72} fill="var(--Best)" />
      <text x={x} y={y + f * 0.34} textAnchor="middle" fontSize={f}>{n}</text>
    </g>
  );
}

/** A filled patch where a move went, in its rating's colour, with the mark. */
function Spot({ board, target, kind, badge, later, unit = 1, lifted }: { board: BoardData; target: Target; kind: Label | "last" | "hover"; badge?: Label; later?: number; unit?: number; lifted?: boolean }) {
  if (!target) return null;
  if (later) {
    // A later build of the plan: smaller and fainter than its first step, with
    // its place in the plan (the first build carries the star). On the played
    // move's spot the number is drawn above the pieces instead (see Board).
    const { x, y, line } = at(board, target);
    return (
      <g className="b-spot">
        {line ? (
          <line x1={line[0][0]} y1={line[0][1]} x2={line[1][0]} y2={line[1][1]} stroke={`var(--${kind})`} strokeWidth="9" opacity=".4" />
        ) : (
          <circle cx={x} cy={y} r={S * 0.24} fill={`var(--${kind})`} opacity=".4" />
        )}
        {!lifted && <Step x={x} y={y} n={later} unit={unit} />}
      </g>
    );
  }
  const { x, y, line, tile } = at(board, target);
  const fill = `var(--${kind})`;
  return (
    <g className="b-spot" opacity={kind === "last" ? 1 : undefined}>
      {line ? (
        <line x1={line[0][0]} y1={line[0][1]} x2={line[1][0]} y2={line[1][1]} stroke={fill} strokeWidth="16" opacity=".55" />
      ) : tile ? (
        <polygon points={hex(x, y, S * 0.95)} fill={fill} opacity=".5" />
      ) : (
        <circle cx={x} cy={y} r={S * 0.36} fill={fill} opacity=".55" />
      )}
      {badge && <Mark label={badge} x={x + 13} y={y - 15} r={9} />}
    </g>
  );
}

const same = (a: Target, b: Target) => JSON.stringify(a) === JSON.stringify(b);

const SETTLEMENT = "M-7.5 7.5 V-2 L0 -9.5 L7.5 -2 V7.5 Z";
const CITY = "M-12 8.5 V-3.5 L-5 -10.5 L2 -3.5 V-1.5 H12 V8.5 Z";

interface Props {
  view: View;
  cursor: number;
  moment: Moment | undefined;
  showBest: boolean;
  hover: Target;
}

export function Board({ view, cursor, moment, showBest, hover }: Props) {
  const { board, colors } = view;
  // Screen pixels per board unit, so step numbers stay readable on a phone.
  const ref = useRef<SVGSVGElement>(null);
  const [unit, setUnit] = useState(1);
  const frame = view.frames[cursor];
  const last = cursor > 0 ? view.log[cursor - 1] : null;

  // Crop to what is drawn: the land hexes and the harbour squares, no open sea.
  const box = useMemo(() => {
    const xs: number[] = [];
    const ys: number[] = [];
    for (const t of board.tiles) {
      xs.push((t.x - 0.83) * S, (t.x + 0.83) * S);
      ys.push((t.y - 0.95) * S, (t.y + 0.95) * S);
    }
    for (const p of board.ports) {
      const [a, b] = p.nodes.map((id) => board.nodes[id].map((v) => v * S));
      const mx = (a[0] + b[0]) / 2;
      const my = (a[1] + b[1]) / 2;
      xs.push(mx + (p.x * S - mx) * 0.62 - 10, mx + (p.x * S - mx) * 0.62 + 10);
      ys.push(my + (p.y * S - my) * 0.62 - 10, my + (p.y * S - my) * 0.62 + 10);
    }
    const pad = 4;
    const x0 = Math.min(...xs) - pad;
    const y0 = Math.min(...ys) - pad;
    return [x0, y0, Math.max(...xs) + pad - x0, Math.max(...ys) + pad - y0].map((v) => +v.toFixed(1));
  }, [board]);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const measure = () => {
      const r = el.getBoundingClientRect();
      if (r.width && r.height) setUnit(Math.min(r.width / box[2], r.height / box[3]));
    };
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    return () => ro.disconnect();
  }, [box]);

  const node = (id: number) => board.nodes[id].map((v) => v * S);
  const robber = board.tiles.find((t) => t.id === frame.rob);
  const rolled = last?.dice ? last.dice[0] + last.dice[1] : null;

  const rated = moment && moment.label !== "Decided" ? moment : null;
  const played = rated?.options.find((o) => o.played);
  const best = rated?.options.find((o) => o.best);
  const shownBest = best && !best.played && rated!.clear !== false ? best : undefined;
  // A plan that starts with a trade still builds somewhere: show where.
  const planAt = shownBest?.planAt && !same(shownBest.planAt, shownBest.target) ? shownBest.planAt : null;
  const planMore = (shownBest?.planMore ?? []).filter((t) => t && !same(t, shownBest!.target) && !same(t, planAt));

  return (
    <svg ref={ref} className="board" viewBox={box.join(" ")} role="img" aria-label="Board at the selected action">
      <Land board={board} />
      {rolled && rolled !== 7 &&
        board.tiles.filter((t) => t.num === rolled).map((t) => (
          <polygon key={t.id} points={hex(t.x * S, t.y * S, S * 0.95)} className={t.id === frame.rob ? "b-roll blocked" : "b-roll"} />
        ))}
      {frame.r.map(([a, b, c]) => {
        const [x1, y1] = node(a);
        const [x2, y2] = node(b);
        const k = 0.2;
        return (
          <line key={`${a}-${b}`} x1={x1 + (x2 - x1) * k} y1={y1 + (y2 - y1) * k} x2={x2 - (x2 - x1) * k} y2={y2 - (y2 - y1) * k}
            stroke={PLAYER[colors[c]]} strokeWidth="7" />
        );
      })}
      {robber && (
        <g transform={`translate(${robber.x * S - 22} ${robber.y * S + 2})`} aria-label="robber">
          <path d="M-6.5 12 Q-5.5 -2 0 -4 Q5.5 -2 6.5 12 Z" fill="var(--robber)" />
          <circle cy="-8" r="5" fill="var(--robber)" />
        </g>
      )}
      {last?.target && !played && <Spot board={board} target={last.target} kind="last" />}
      {showBest && planMore.map((t, k) => <Spot key={`m${k}`} board={board} target={t} kind="Best" later={k + 2} unit={unit} lifted={!!played && same(t, played.target)} />)}
      {showBest && shownBest && shownBest.target && <Spot board={board} target={shownBest.target} kind="Best" badge="Best" />}
      {showBest && planAt && <Spot board={board} target={planAt} kind="Best" badge={shownBest?.target ? undefined : "Best"} />}
      {played && <Spot board={board} target={played.target} kind={rated!.label} />}
      {frame.b.map(([n, c, kind]) => {
        const [x, y] = node(n);
        return <path key={`${n}${kind}`} d={kind === "c" ? CITY : SETTLEMENT} transform={`translate(${x} ${y})`} fill={PLAYER[colors[c]]} className="b-piece" />;
      })}
      {played?.target && (() => { const { x, y } = at(board, played.target); return <Mark label={rated!.label} x={x + 13} y={y - 15} r={9} />; })()}
      {showBest && played?.target && planMore.map((t, k) => {
        // A later step on the played spot: its number sits opposite the mark.
        if (!t || !same(t, played.target)) return null;
        const { x, y } = at(board, t);
        return <Step key={`l${k}`} x={x - 13} y={y + 15} n={k + 2} unit={unit} />;
      })}
      {hover && <Spot board={board} target={hover} kind="hover" />}
    </svg>
  );
}
