import type { Label } from "../types";

const TEXT: Partial<Record<Label, string>> = { Inaccuracy: "?!", Mistake: "?", Blunder: "??", Decided: "–" };
const STAR = "M0-6.2 1.8-2.1 6.1-1.8 2.8 1.1 3.8 5.4 0 3.1-3.8 5.4-2.8 1.1-6.1-1.8-1.8-2.1Z";
const CHECK = "M-4.6 0.2 -1.5 3.3 4.6-2.9";

/** The rating of a move as a solid disc with chess notation, for inside an SVG. */
export function Mark({ label, x = 0, y = 0, r = 8 }: { label: Label; x?: number; y?: number; r?: number }) {
  const k = r / 8;
  return (
    <g transform={`translate(${x} ${y}) scale(${k})`} className="b-mark" aria-label={label}>
      <circle r="8" fill={`var(--${label})`} />
      {label === "Best" && <path d={STAR} fill="#fff" />}
      {label === "Good" && <path d={CHECK} fill="none" stroke="#fff" strokeWidth="2.2" />}
      {TEXT[label] && <text y="3.9" textAnchor="middle" className={TEXT[label]!.length > 1 ? "two" : undefined}>{TEXT[label]}</text>}
    </g>
  );
}

/** The same mark as an inline icon. */
export function MarkIcon({ label, size = 16 }: { label: Label; size?: number }) {
  return (
    <svg width={size} height={size} viewBox="-8 -8 16 16" className="mark-icon" role="img" aria-label={label}>
      <Mark label={label} />
    </svg>
  );
}

const SYMBOL: Record<Label, string> = { Best: "★", Good: "✓", Inaccuracy: "?!", Mistake: "?", Blunder: "??", Decided: "–" };

/** The artifact's round rating mark, as HTML. */
export function Disc({ label, small }: { label: Label; small?: boolean }) {
  return <span className={small ? `mark sm ${label}` : `mark ${label}`} title={label}>{SYMBOL[label]}</span>;
}
