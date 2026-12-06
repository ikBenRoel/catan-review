import type { Label, Position, Resource } from "./types";

export const PLAYER: Record<string, string> = { RED: "#E8604D", BLUE: "#5A8EE6", WHITE: "#EDEDED", ORANGE: "#DF9A2E" };
export const RESOURCES: Resource[] = ["WOOD", "BRICK", "SHEEP", "WHEAT", "ORE"];
export const RES: Record<Resource, { name: string; fill: string; ink: string }> = {
  WOOD: { name: "Lumber", fill: "#3E7D4A", ink: "#2c5a28" },
  BRICK: { name: "Brick", fill: "#C46A3C", ink: "#8a3f27" },
  SHEEP: { name: "Wool", fill: "#5C8F3E", ink: "#527a28" },
  WHEAT: { name: "Grain", fill: "#B58A12", ink: "#9a7414" },
  ORE: { name: "Ore", fill: "#6B7482", ink: "#50585e" },
};
export const LABELS: Label[] = ["Best", "Good", "Inaccuracy", "Mistake", "Blunder"];

/** Chess notation for a move's quality: short enough to sit on the board. */
export const GLYPH: Record<Label, string> = {
  Best: "★",
  Good: "✓",
  Inaccuracy: "?!",
  Mistake: "?",
  Blunder: "??",
  Decided: "–",
};

export const name = (color: string, viewer?: string) =>
  color === viewer ? "You" : color.charAt(0) + color.slice(1).toLowerCase();

export const pct = (x: number) => `${Math.round(x * 100)}%`;

/** A change in win chance, in percentage points. */
export const points = (x: number) => {
  const v = Math.abs(x * 100);
  const text = v < 9.95 ? v.toFixed(1) : String(Math.round(v));
  return (text === "0.0" ? "±" : x > 0 ? "+" : "−") + text;
};

/** Is this change bigger than the noise of the simulations? */
export const real = (p: Position | undefined) => p?.d !== undefined && p.dse !== undefined && Math.abs(p.d) > 2 * p.dse;
/** Changes this big (and real) are marked on the line and lingered on in playback. */
export const SWING = 0.05;
export const swing = (p: Position | undefined, threshold = SWING) => real(p) && Math.abs(p!.d!) >= threshold;

export function duration(seconds: number) {
  if (seconds < 90) return `${Math.max(1, Math.round(seconds))} s`;
  if (seconds < 5400) return `${Math.round(seconds / 60)} min`;
  return `${(seconds / 3600).toFixed(1)} h`;
}

export function download(filename: string, data: unknown) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(data)], { type: "application/json" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/** A step of a plan, short: "Bank trade: 4 Wool for 1 Ore" (or Port trade) reads "4 Wool → Ore". */
export const step = (text: string) => text.replace(/^(?:Bank|Port) trade: (\d+) (\w+) for 1 (\w+)$/, "$1 $2 → $3");
