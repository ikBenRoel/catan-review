import { memo, useEffect, useMemo, useRef, useState } from "react";
import { PLAYER } from "../format";
import type { Board as BoardData, Label, Moment, Target, View } from "../types";
import { Mark } from "./Mark";

const S = 50;

/** Terrain colours of the Harbor board. */
export const LAND: Record<string, string> = {
  WOOD: "#3E7D4A",
  BRICK: "#C46A3C",
  SHEEP: "#8DC26B",
  WHEAT: "#E7C24A",
  ORE: "#8C93A0",
  DESERT: "#D9C89A",
};
const SAND = "var(--sand)";
const TOKEN = "#F7F1E1";
const INK = "#0F1B24";
const HOT = "#B3261E";
const ROPE = "#f3e7c4";

const hex = (x: number, y: number, r: number) =>
  Array.from({ length: 6 }, (_, k) => {
    const a = (Math.PI / 180) * (60 * k - 90);
    return `${(x + r * Math.cos(a)).toFixed(1)},${(y + r * Math.sin(a)).toFixed(1)}`;
  }).join(" ");

const Land = memo(function Land({ board }: { board: BoardData }) {
  const node = (id: number) => board.nodes[id].map((v) => v * S);
  return (
    <g>
      {board.tiles.map((t) => <polygon key={`s${t.id}`} points={hex(t.x * S, t.y * S, S * 1.12)} fill="var(--sea-deep)" />)}
      {board.tiles.map((t) => <polygon key={`b${t.id}`} points={hex(t.x * S, t.y * S, S * 1.04)} fill={SAND} />)}
      {board.tiles.map((t) => {
        const x = t.x * S;
        const y = t.y * S;
        const hot = t.num === 6 || t.num === 8;
        const pips = t.num ? 6 - Math.abs(7 - t.num) : 0;
        const ink = hot ? HOT : INK;
        return (
          <g key={t.id}>
            <polygon data-tile={t.id} points={hex(x, y, S * 0.96)} fill={LAND[t.res ?? "DESERT"]} stroke={SAND} strokeWidth="2" />
            {t.num && (
              <>
                <circle cx={x} cy={y} r={S * 0.33} fill={TOKEN} stroke="rgba(0,0,0,.25)" />
                <text x={x} y={y + 4} textAnchor="middle" fontFamily="Bricolage Grotesque, sans-serif" fontWeight="700" fontSize={S * 0.36} fill={ink}>{t.num}</text>
                {Array.from({ length: pips }, (_, k) => <circle key={k} cx={x + (k - (pips - 1) / 2) * 5} cy={y + S * 0.19} r="1.7" fill={ink} />)}
              </>
            )}
          </g>
        );
      })}
      {board.ports.map((p, k) => {
        const px = p.x * S;
        const py = p.y * S;
        return (
          <g key={`p${k}`}>
            {p.nodes.map((id) => {
              const [nx, ny] = node(id);
              return <line key={id} x1={px + (nx - px) * 0.25} y1={py + (ny - py) * 0.25} x2={px + (nx - px) * 0.82} y2={py + (ny - py) * 0.82} stroke={ROPE} strokeWidth="4" strokeLinecap="round" />;
            })}
            <circle cx={px} cy={py} r={S * 0.3} fill={p.res ? LAND[p.res] : TOKEN} stroke={ROPE} strokeWidth="2" />
            <text x={px} y={py + 4} textAnchor="middle" fontFamily="Bricolage Grotesque, sans-serif" fontWeight="600" fontSize="11" fill={p.res ? "#fff" : INK}>{p.res ? "2:1" : "3:1"}</text>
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
  const f = Math.max(10.5, 9.5 / unit);
  return (
    <g pointerEvents="none">
      <circle cx={x} cy={y} r={f * 0.72} fill="var(--Best)" stroke="#0F1B24" strokeWidth="1.5" />
      <text x={x} y={y + f * 0.34} textAnchor="middle" fontSize={f} fontFamily="Bricolage Grotesque, sans-serif" fontWeight="700" fill="#0F1B24">{n}</text>
    </g>
  );
}

/** The artifact's marker: a ring (dashed for the best move) round where a move went. */
function Spot({ board, target, kind, dashed, badge, later, unit = 1, lifted }: {
  board: BoardData; target: Target; kind: Label | "last" | "hover"; dashed?: boolean; badge?: Label; later?: number; unit?: number; lifted?: boolean;
}) {
  if (!target) return null;
  const { x, y, line, tile } = at(board, target);
  const color = `var(--${kind})`;
  const dash = dashed ? "7 6" : undefined;
  const r = tile ? S * 0.78 : later ? S * 0.24 : S * 0.34;
  return (
    <g pointerEvents="none" opacity={later ? 0.85 : 1}>
      {line ? (
        <line x1={line[0][0]} y1={line[0][1]} x2={line[1][0]} y2={line[1][1]} stroke={color} strokeWidth={later ? 9 : 13} strokeLinecap="round" strokeOpacity=".6" strokeDasharray={dash} />
      ) : (
        <circle cx={x} cy={y} r={r} fill="none" stroke={color} strokeWidth={later ? 3 : 4} strokeDasharray={dash} />
      )}
      {later && !lifted && <Step x={x} y={y} n={later} unit={unit} />}
      {badge && <Mark label={badge} x={x + (tile ? r * 0.75 : 15)} y={y - (tile ? r * 0.8 : 16)} r={9} />}
    </g>
  );
}

const same = (a: Target, b: Target) => JSON.stringify(a) === JSON.stringify(b);

const SETTLEMENT = "M-7 7 V-2 L0 -9 L7 -2 V7 Z";
const CITY = "M-11 8 V-4 L-4 -10 L2 -4 V-2 H11 V8 Z";

interface Props {
  view: View;
  cursor: number;
  moment: Moment | undefined;
  showBest: boolean;
  hover: Target;
}

export function Board({ view, cursor, moment, showBest, hover }: Props) {
  const { board, colors } = view;
  const ref = useRef<SVGSVGElement>(null);
  const [unit, setUnit] = useState(1);
  const frame = view.frames[cursor];
  const last = cursor > 0 ? view.log[cursor - 1] : null;

  // As the artifact: everything drawn plus a margin of sea.
  const box = useMemo(() => {
    const xs: number[] = [];
    const ys: number[] = [];
    board.tiles.forEach((t) => { xs.push(t.x); ys.push(t.y); });
    board.ports.forEach((p) => { xs.push(p.x); ys.push(p.y); });
    const pad = 0.75;
    return [(Math.min(...xs) - pad) * S, (Math.min(...ys) - pad) * S, (Math.max(...xs) - Math.min(...xs) + 2 * pad) * S, (Math.max(...ys) - Math.min(...ys) + 2 * pad) * S].map((v) => +v.toFixed(1));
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
  const planAt = shownBest?.planAt && !same(shownBest.planAt, shownBest.target) ? shownBest.planAt : null;
  const planMore = (shownBest?.planMore ?? []).filter((t) => t && !same(t, shownBest!.target) && !same(t, planAt));

  return (
    <svg ref={ref} className="board" viewBox={box.join(" ")} role="img" aria-label="Catan board at the selected moment">
      <Land board={board} />
      {rolled && rolled !== 7 &&
        board.tiles.filter((t) => t.num === rolled).map((t) => (
          <polygon key={t.id} points={hex(t.x * S, t.y * S, S * 0.96)} fill={t.id === frame.rob ? "#000" : "#fff"} opacity=".25" pointerEvents="none" />
        ))}
      {robber && (() => {
        const rx = robber.x * S - S * 0.52;
        const ry = robber.y * S + S * 0.05;
        return (
          <g aria-label="robber">
            <ellipse cx={rx} cy={ry + 14} rx="9" ry="3.5" fill="rgba(0,0,0,.35)" />
            <path d={`M ${rx - 8} ${ry + 13} Q ${rx - 7} ${ry - 4} ${rx} ${ry - 6} Q ${rx + 7} ${ry - 4} ${rx + 8} ${ry + 13} Z`} fill="#0F1B24" />
            <circle cx={rx} cy={ry - 10} r="6" fill="#0F1B24" />
          </g>
        );
      })()}
      {frame.r.map(([a, b, c]) => {
        const [x1, y1] = node(a);
        const [x2, y2] = node(b);
        const k = 0.14;
        const p = { x1: x1 + (x2 - x1) * k, y1: y1 + (y2 - y1) * k, x2: x2 - (x2 - x1) * k, y2: y2 - (y2 - y1) * k };
        return (
          <g key={`${a}-${b}`}>
            <line {...p} stroke="rgba(0,0,0,.55)" strokeWidth="9" strokeLinecap="round" />
            <line {...p} stroke={PLAYER[colors[c]]} strokeWidth="6" strokeLinecap="round" />
          </g>
        );
      })}
      {frame.b.map(([n, c, kind]) => {
        const [x, y] = node(n);
        return <path key={`${n}${kind}`} d={kind === "c" ? CITY : SETTLEMENT} transform={`translate(${x} ${y})`} fill={PLAYER[colors[c]]} stroke={INK} strokeWidth="1.8" strokeLinejoin="round" />;
      })}
      {last?.target && !played && <Spot board={board} target={last.target} kind="last" />}
      {showBest && planMore.map((t, k) => <Spot key={`m${k}`} board={board} target={t} kind="Best" dashed later={k + 2} unit={unit} lifted={!!played && same(t, played.target)} />)}
      {showBest && shownBest && shownBest.target && <Spot board={board} target={shownBest.target} kind="Best" dashed badge="Best" />}
      {showBest && planAt && <Spot board={board} target={planAt} kind="Best" dashed badge={shownBest?.target ? undefined : "Best"} />}
      {played && <Spot board={board} target={played.target} kind={rated!.label} badge={rated!.label} />}
      {showBest && played?.target && planMore.map((t, k) => {
        if (!t || !same(t, played.target)) return null;
        const { x, y } = at(board, t);
        return <Step key={`l${k}`} x={x - 15} y={y + 16} n={k + 2} unit={unit} />;
      })}
      {hover && <Spot board={board} target={hover} kind="hover" />}
    </svg>
  );
}
