import { memo, useMemo, type CSSProperties } from "react";
import { GLYPH, PLAYER, RES } from "../format";
import type { Step } from "../replay";
import type { Board as BoardData, Label, Moment, Target, View } from "../types";
import { GLYPHS } from "./Art";

const S = 50;
const DESERT = { fill: "#dcc48e", ink: "#b49a5f" };
const SAND = "#f1e4bf";

const hex = (x: number, y: number, r: number) =>
  Array.from({ length: 6 }, (_, k) => {
    const a = (Math.PI / 180) * (60 * k - 90);
    return `${(x + r * Math.cos(a)).toFixed(1)},${(y + r * Math.sin(a)).toFixed(1)}`;
  }).join(" ");

/** The parts of the board that never change. */
const Land = memo(function Land({ board }: { board: BoardData }) {
  return (
    <g>
      {/* the island: a sand rim under every tile */}
      {board.tiles.map((t) => (
        <polygon key={`r${t.id}`} points={hex(t.x * S, t.y * S, S * 1.13)} fill={SAND} stroke={SAND} strokeWidth="6" strokeLinejoin="round" />
      ))}
      {board.ports.map((p, k) => {
        const px = p.x * S;
        const py = p.y * S;
        return (
          <g key={`p${k}`} className="port">
            {p.nodes.map((id) => {
              const [nx, ny] = board.nodes[id].map((v) => v * S);
              return <line key={id} x1={px} y1={py} x2={px + (nx - px) * 0.86} y2={py + (ny - py) * 0.86} stroke="#b99662" strokeWidth="5" strokeLinecap="round" />;
            })}
            <circle cx={px} cy={py} r={S * 0.29} fill={p.res ? RES[p.res].fill : "#fbf6e9"} stroke="#fff" strokeWidth="2.5" />
            {p.res ? (
              <g fill="#fff" transform={`translate(${px - 8} ${py - 11}) scale(${16 / 24})`}>{GLYPHS[p.res]}</g>
            ) : null}
            <text x={px} y={p.res ? py + 11 : py + 4.5} textAnchor="middle" className={p.res ? "port-ratio on-res" : "port-ratio"}>
              {p.res ? "2:1" : "3:1"}
            </text>
          </g>
        );
      })}
      {board.tiles.map((t) => {
        const x = t.x * S;
        const y = t.y * S;
        const hot = t.num === 6 || t.num === 8;
        const pips = t.num ? 6 - Math.abs(7 - t.num) : 0;
        const look = t.res ? RES[t.res] : DESERT;
        const ty = y + 10;
        return (
          <g key={t.id}>
            <polygon data-tile={t.id} points={hex(x, y, S * 0.93)} fill={look.fill} stroke="rgba(0,0,0,.12)" strokeWidth="1" />
            <polygon points={hex(x, y, S * 0.93)} fill="url(#shine)" />
            <g fill={look.ink} transform={`translate(${x - 13} ${y - (t.num ? 39 : 15)}) scale(${26 / 24})`}>{GLYPHS[t.res ?? "DESERT"]}</g>
            {t.num && (
              <g className={hot ? "token hot" : "token"}>
                <circle cx={x} cy={ty + 1.5} r={S * 0.31} fill="rgba(0,0,0,.25)" />
                <circle cx={x} cy={ty} r={S * 0.31} fill="#fbf6e9" />
                <text x={x} y={ty + 3.5} textAnchor="middle">{t.num}</text>
                {Array.from({ length: pips }, (_, k) => (
                  <circle key={k} cx={x + (k - (pips - 1) / 2) * 3.6} cy={ty + 9.5} r="1.25" />
                ))}
              </g>
            )}
          </g>
        );
      })}
    </g>
  );
});

function at(board: BoardData, target: NonNullable<Target>): { x: number; y: number; r: number; line?: number[][] } {
  const node = (id: number) => board.nodes[id].map((v) => v * S);
  if ("node" in target) {
    const [x, y] = node(target.node);
    return { x, y, r: S * 0.36 };
  }
  if ("tile" in target) {
    const t = board.tiles.find((q) => q.id === target.tile)!;
    return { x: t.x * S, y: t.y * S, r: S * 0.78 };
  }
  const line = [node(target.edge[0]), node(target.edge[1])];
  return { x: (line[0][0] + line[1][0]) / 2, y: (line[0][1] + line[1][1]) / 2, r: 11, line };
}

/** A ring on the board with the move's chess-style glyph. */
function Marker({ board, target, kind }: { board: BoardData; target: Target; kind: Label | "hover" }) {
  if (!target) return null;
  const { x, y, r, line } = at(board, target);
  const glyph = kind === "hover" ? null : GLYPH[kind];
  const bx = x + r * 0.75;
  const by = y - r * 0.75;
  return (
    <g className={`marker m-${kind}`}>
      {line ? (
        <line x1={line[0][0]} y1={line[0][1]} x2={line[1][0]} y2={line[1][1]} className="ring thick" />
      ) : (
        <circle cx={x} cy={y} r={r} className="ring" />
      )}
      {glyph && (
        <g>
          <circle cx={bx} cy={by} r="10" className="badge-dot" />
          <text x={bx} y={by + 4} textAnchor="middle" className="badge-glyph">{glyph}</text>
        </g>
      )}
    </g>
  );
}

function Spot({ board, target, color, delay }: { board: BoardData; target: Target; color: string; delay: number }) {
  if (!target) return null;
  let { x, y, r } = at(board, target);
  if ("edge" in target) r = S * 0.5;
  else if ("node" in target) r = S * 0.4;
  else r = S * 0.8;
  return (
    <g className="spot" style={{ "--player": color, animationDelay: `${delay}ms` } as CSSProperties}>
      <circle cx={x} cy={y} r={r} className="halo" style={{ animationDelay: `${delay}ms`, transformOrigin: `${x}px ${y}px` }} />
      <circle cx={x} cy={y} r={r} className="edge" />
    </g>
  );
}

const SETTLEMENT = "M-8.5 8.5 V-2 L0 -10.5 L8.5 -2 V8.5 Z";
const CITY = "M-13 9.5 V-3.5 L-5.5 -11 L2 -3.5 V-1.5 H13 V9.5 Z";

interface Props {
  view: View;
  cursor: number;
  step: Step;
  moment: Moment | undefined;
  hover: Target;
  marks: boolean;
}

export function Board({ view, cursor, step, moment, hover, marks }: Props) {
  const { board, colors } = view;
  const frame = view.frames[cursor];
  const before = view.frames[Math.max(0, cursor - 1)];
  const last = cursor > 0 ? view.log[cursor - 1] : null;

  const box = useMemo(() => {
    const xs = [...board.tiles, ...board.ports].map((t) => t.x);
    const ys = [...board.tiles, ...board.ports].map((t) => t.y);
    const pad = 0.45;
    return [Math.min(...xs) - pad, Math.min(...ys) - pad, Math.max(...xs) - Math.min(...xs) + 2 * pad, Math.max(...ys) - Math.min(...ys) + 2 * pad]
      .map((v) => v * S)
      .join(" ");
  }, [board]);

  const node = (id: number) => board.nodes[id].map((v) => v * S);
  const had = new Set(before.b.map(([n, , k]) => `${n}${k}`));
  const hadRoad = new Set(before.r.map(([a, b]) => `${a}-${b}`));
  const robber = board.tiles.find((t) => t.id === frame.rob);
  const rolled = last?.dice ? last.dice[0] + last.dice[1] : null;
  const producing = rolled && rolled !== 7 ? board.tiles.filter((t) => t.num === rolled) : [];

  const mine = marks && moment && moment.label !== "Decided" ? moment : null;
  const played = mine?.options.find((o) => o.played);
  const best = mine?.options.find((o) => o.best);

  return (
    <div className="board">
      <svg viewBox={box} role="img" aria-label="Catan board at the selected moment">
        <defs>
          <linearGradient id="shine" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#fff" stopOpacity=".16" />
            <stop offset=".55" stopColor="#fff" stopOpacity="0" />
            <stop offset="1" stopColor="#000" stopOpacity=".1" />
          </linearGradient>
        </defs>
        <Land board={board} />
        {producing.map((t) => (
          <polygon key={`${cursor}-${t.id}`} points={hex(t.x * S, t.y * S, S * 0.88)} className={t.id === frame.rob ? "produce blocked" : "produce"} />
        ))}
        {frame.r.map(([a, b, c]) => {
          const [x1, y1] = node(a);
          const [x2, y2] = node(b);
          const k = 0.17;
          const d = `M${x1 + (x2 - x1) * k} ${y1 + (y2 - y1) * k} L${x2 - (x2 - x1) * k} ${y2 - (y2 - y1) * k}`;
          return (
            <g key={`${a}-${b}`} className={hadRoad.has(`${a}-${b}`) ? "road" : "road new"}>
              <path d={d} stroke="#1b1a18" strokeWidth="10" />
              <path d={d} stroke={PLAYER[colors[c]]} strokeWidth="6.5" />
            </g>
          );
        })}
        {frame.b.map(([n, c, kind]) => {
          const [x, y] = node(n);
          const shape = kind === "c" ? CITY : SETTLEMENT;
          return (
            <g key={`${n}${kind}`} transform={`translate(${x} ${y})`}>
              <g className={had.has(`${n}${kind}`) ? "piece" : "piece new"}>
                <path d={shape} transform="translate(0 2.5)" fill="rgba(0,0,0,.32)" />
                <path d={shape} fill={PLAYER[colors[c]]} stroke="#1b1a18" strokeWidth="2" strokeLinejoin="round" />
              </g>
            </g>
          );
        })}
        {robber && (
          <g className="robber" style={{ transform: `translate(${robber.x * S - S * 0.5}px, ${robber.y * S + 6}px)` }} aria-label="robber">
            <ellipse cy="14" rx="9" ry="3" fill="rgba(0,0,0,.35)" />
            <path d="M-7.5 13 Q-6.5 -3 0 -5 Q6.5 -3 7.5 13 Z" fill="#2a2826" />
            <circle cy="-9" r="5.5" fill="#2a2826" />
          </g>
        )}
        {last?.target && !(mine && played) && <Spot key={cursor} board={board} target={last.target} color={PLAYER[colors[last.by]]} delay={step.impact} />}
        {mine && best && !best.played && <Marker board={board} target={best.target} kind="Best" />}
        {mine && played && <Marker board={board} target={played.target} kind={mine.label} />}
        {hover && <Marker board={board} target={hover} kind="hover" />}
      </svg>
    </div>
  );
}
