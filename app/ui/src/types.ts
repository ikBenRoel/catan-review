export type Color = "RED" | "BLUE" | "WHITE" | "ORANGE";
export type Resource = "WOOD" | "BRICK" | "SHEEP" | "WHEAT" | "ORE";
export type Label = "Best" | "Good" | "Inaccuracy" | "Mistake" | "Blunder" | "Decided";

export interface Settings {
  method: "adaptive" | "fixed";
  worlds: number;
  start: number;
  step: number;
  cap: number;
  z: number;
  candidates: number;
  decisions: "all" | "main";
  curveWorlds: number;
  threads: number;
  engine: string;
  bot: string;
  seed: number;
}

export interface Meta {
  cores: number;
  engines: string[];
  bots: { id: string; name: string; hint: string }[];
  defaults: Settings;
  limits: Record<string, [number, number]>;
  settings: Settings;
  /** The public demo: settings are shared by every visitor. */
  public: boolean;
  /** Settings visitors can't change there (not shown). */
  fixed: string[];
  /** Public demo: the fully reviewed game every visit opens on. */
  start: string | null;
}

export interface GameSummary {
  id: string;
  name: string;
  mode: string;
  seed: number;
  vpsToWin: number;
  colors: Color[];
  winner: Color | null;
  turns: number;
  actions: number;
  finalVP: Record<string, number>;
  source: "upload" | "saved" | "review";
  added: number;
}

export type Target = { node: number } | { edge: [number, number] } | { tile: number } | null;

export interface PlayerFrame {
  vp: number;
  res: number;
  dev: number;
  knights: number;
  road: number;
  lr: boolean;
  la: boolean;
}

export interface Frame {
  b: [number, number, "s" | "c"][];
  r: [number, number, number][];
  rob: number;
  p: PlayerFrame[];
  hand: number[];
  devs: Record<string, number>;
  vpTrue: number;
  turn: number;
}

export interface LogEntry {
  text: string;
  by: number;
  turn: number;
  type: string;
  kind: string;
  dice: [number, number] | null;
  target: Target;
}

export interface Decision {
  i: number;
  turn: number;
  kind: string;
  text: string;
  target: Target;
  main: boolean;
  options: number;
}

export interface Board {
  nodes: Record<string, [number, number]>;
  tiles: { id: number; x: number; y: number; res: Resource | null; num: number | null }[];
  ports: { x: number; y: number; res: Resource | null; nodes: number[] }[];
}

export interface View extends Omit<GameSummary, "source" | "added"> {
  viewer: Color;
  board: Board;
  frames: Frame[];
  log: LogEntry[];
  decisions: Decision[];
}

/** The viewer's chance to win before action i; d is what action i-1 changed. */
export interface Position {
  n: number;
  p: number;
  se: number;
  d?: number;
  dse?: number;
}

export interface Option {
  text: string;
  target: Target;
  win: number;
  se: number;
  played: boolean;
  best: boolean;
  suggested: boolean;
  /** Best option only: this move and the rest of the turn after it, one text per step. */
  plan?: string[];
  /** Best option with a plan: where the plan's first build goes (null: no build). */
  planAt?: Target;
  /** Best option with a plan: where its later builds go, in order. */
  planMore?: Target[];
}

/** The move the chosen bot would make; win is from the simulations. */
export interface Advice {
  text: string;
  target: Target;
  bot: string;
  by: string;
  reason: string | null;
  win: number;
  same: boolean;
  best: boolean;
}

export interface Moment {
  n: number;
  done: boolean;
  label: Label;
  accuracy: number | null;
  /** Best minus worst option win rate: how much the decision mattered. */
  stakes?: number;
  playedWin: number;
  bestWin: number;
  loss: number;
  lossSe: number;
  /** False: no option is clearly better than the played one (loss within 2 se);
   *  then `best` marks the played move and there is no plan. Missing in old saves: true. */
  clear?: boolean;
  advice: Advice | null;
  options: Option[];
}

export interface Progress {
  game: string;
  viewer: Color;
  name: string;
  decisions: [number, number];
  fraction: number;
  secondsLeft: number | null;
}

export interface Status {
  paused: boolean;
  rate: number;
  working: { game: string; viewer: Color; kind: string } | null;
  queue: Progress[];
}
