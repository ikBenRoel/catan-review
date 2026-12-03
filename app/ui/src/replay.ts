/** Replaying a game as a sequence you can follow: first what happens, then
 *  what it does to the table, then what it does to your chances. */

import { useCallback, useEffect, useRef, useState, type RefObject } from "react";
import type { Results } from "./api";
import { RES, RESOURCES, swing } from "./format";
import type { Prefs } from "./prefs";
import { play, type Cue } from "./sound";
import type { View } from "./types";

/** At normal speed, in ms: [until the action takes effect, until the next one]. */
const TIMES: Record<string, [number, number]> = {
  ROLL: [650, 2800],
  BUILD_SETTLEMENT: [300, 2000],
  BUILD_CITY: [300, 2100],
  BUILD_ROAD: [280, 1500],
  MOVE_ROBBER: [360, 2300],
  BUY_DEVELOPMENT_CARD: [120, 1700],
  MARITIME_TRADE: [120, 1900],
  CONFIRM_TRADE: [120, 1900],
  END_TURN: [60, 900],
  DISCARD_RESOURCE: [60, 800],
};
const CARDS: [number, number] = [160, 2300]; // playing a development card
const OTHER: [number, number] = [80, 1200];
const FLIGHT = 700;
const BAD = ["Mistake", "Blunder"];

const times = (type: string) => TIMES[type] ?? (type.startsWith("PLAY_") ? CARDS : OTHER);

/** Only putting a piece down makes a sound, besides the dice. */
const SOUND: Record<string, Cue> = {
  BUILD_ROAD: "road",
  BUILD_SETTLEMENT: "settlement",
  BUILD_CITY: "city",
  MOVE_ROBBER: "robber",
};

/** Whether the cursor just moved one action forward (and so should be acted
 *  out), and how long until that action takes effect. */
export function useStep(view: View | null, cursor: number, prefs: Prefs) {
  const key = view ? `${view.id}:${view.viewer}` : "";
  const [step, setStep] = useState({ key, cursor, forward: false, n: 0 });
  if (step.key !== key || step.cursor !== cursor)
    setStep({ key, cursor, forward: step.key === key && cursor === step.cursor + 1, n: step.n + 1 });
  const type = view?.log[cursor - 1]?.type ?? "";
  const still = prefs.motion === "off";
  const scale = (prefs.motion === "slow" ? 1.6 : 1) / Math.max(1, prefs.speed);
  const rolling = step.forward && type === "ROLL" && !still;
  return {
    ...step,
    type,
    rolling,
    impact: step.forward && !still ? Math.round(times(type)[0] * scale) : 0,
    flight: rolling ? Math.round(FLIGHT * scale) : 0,
  };
}
export type Step = ReturnType<typeof useStep>;

/** The cursor, but for the first ``delay`` ms of step ``n`` the one before. */
export function useLate(cursor: number, delay: number, n: number) {
  const [arrived, setArrived] = useState(-1);
  useEffect(() => {
    if (!delay) return;
    const t = setTimeout(() => setArrived(n), delay);
    return () => clearTimeout(t);
  }, [n, delay]);
  return delay && arrived !== n ? Math.max(0, cursor - 1) : cursor;
}

/** The sounds of a step, and cards flying from the tiles that produced them. */
export function useCues(view: View | null, step: Step) {
  const first = useRef(true);
  useEffect(() => {
    if (!view) return;
    if (first.current) {
      first.current = false;
      return;
    }
    const { cursor, forward, type, impact, flight } = step;
    if (!forward) return;
    const timers: number[] = [];
    const later = (ms: number, f: () => void) => timers.push(window.setTimeout(f, ms));
    const gone: Element[] = [];
    if (type === "ROLL") {
      play("dice");
      const dice = view.log[cursor - 1].dice;
      if (flight && dice && dice[0] + dice[1] !== 7) later(impact, () => gone.push(...fly(view, cursor, flight)));
    } else if (SOUND[type]) later(impact, () => play(SOUND[type]));
    return () => {
      timers.forEach(clearTimeout);
      gone.forEach((e) => e.remove());
    };
  }, [step.n]);
}

/** Which seat gets how many of what from this roll, as far as the board shows. */
export function produced(view: View, cursor: number) {
  const dice = view.log[cursor - 1]?.dice;
  const frame = view.frames[cursor];
  const before = view.frames[cursor - 1];
  const got: { tile: View["board"]["tiles"][number]; seat: number; n: number }[] = [];
  if (!dice) return got;
  for (const tile of view.board.tiles) {
    if (tile.num !== dice[0] + dice[1] || tile.id === frame.rob || !tile.res) continue;
    for (const [node, seat, kind] of frame.b) {
      const [x, y] = view.board.nodes[node];
      const corner = Math.abs(Math.hypot(x - tile.x, y - tile.y) - 1) < 0.1;
      // Nobody got anything when the bank ran out.
      if (corner && frame.p[seat].res > before.p[seat].res) got.push({ tile, seat, n: kind === "c" ? 2 : 1 });
    }
  }
  return got;
}

/** Cards from every producing tile to the player who got them. */
function fly(view: View, cursor: number, ms: number) {
  const made: HTMLElement[] = [];
  for (const { tile, seat, n } of produced(view, cursor)) {
    const color = view.colors[seat];
    const from = document.querySelector(`[data-tile="${tile.id}"]`)?.getBoundingClientRect();
    const target =
      (color === view.viewer ? document.querySelector(`[data-res="${RESOURCES.indexOf(tile.res!)}"]`) : null) ??
      document.querySelector(`[data-seat="${color}"] [data-cards]`);
    const to = target?.getBoundingClientRect();
    if (!from || !to) continue;
    for (let k = 0; k < n; k++) {
      const chip = document.createElement("i");
      chip.className = "flying";
      chip.style.background = RES[tile.res!].fill;
      chip.style.borderColor = "#fff";
      document.body.appendChild(chip);
      made.push(chip);
      const x0 = from.left + from.width / 2 - 14 + k * 14;
      const y0 = from.top + from.height / 2 - 20;
      const x1 = to.left + to.width / 2 - 14;
      const y1 = to.top + to.height / 2 - 20;
      chip.animate(
        [
          { transform: `translate(${x0}px, ${y0}px) scale(.4)`, opacity: 0 },
          { transform: `translate(${x0}px, ${y0 - 28}px) scale(1.2)`, opacity: 1, offset: 0.28 },
          { transform: `translate(${x1}px, ${y1}px) scale(1)`, opacity: 1 },
        ],
        { duration: ms, delay: k * 60, easing: "cubic-bezier(.45, 0, .25, 1)", fill: "both" },
      ).onfinish = () => chip.remove();
    }
  }
  return made;
}

interface Playing {
  view: View | null;
  cursor: number;
  prefs: Prefs;
  results: RefObject<Results>;
  mainOnly: boolean;
  go(i: number): void;
}

/** Plays action after action, to the end or ``until`` a chosen point. */
export function usePlayer({ view, cursor, prefs, results, mainOnly, go }: Playing) {
  const [run, setRun] = useState<{ until: number | null; from: number } | null>(null);
  const [wait, setWait] = useState(0);
  const N = view?.log.length ?? 0;

  const stop = useCallback(() => setRun(null), []);

  const start = useCallback(
    (until: number | null) => {
      const from = until === null && cursor >= N ? 0 : cursor;
      setRun({ until, from });
      // The first step answers the press at once.
      go(from === cursor ? cursor + 1 : 0);
    },
    [cursor, N, go],
  );

  useEffect(() => {
    if (!run || !view) {
      setWait(0);
      return;
    }
    if (cursor >= (run.until ?? N)) {
      setRun(null);
      return;
    }
    const here = results.current.positions[cursor];
    const decision = view.decisions.find((d) => d.i === cursor - 1 && (!mainOnly || d.main));
    const label = decision && results.current.moments[decision.i]?.label;
    const bad = !!label && BAD.includes(label);
    const big = swing(here, prefs.swing);
    if (run.until === null && cursor !== run.from && ((big && prefs.atSwing === "pause") || (bad && prefs.stopAtMistake))) {
      setRun(null);
      return;
    }
    const type = view.log[cursor - 1]?.type ?? "";
    let ms = times(type)[1] + ((big && prefs.atSwing === "hold") || bad ? 1500 : 0);
    // A long walk to the next decision moves along faster.
    const hurry = run.until === null ? 1 : Math.max(1, Math.min(2.5, (run.until - run.from) / 12));
    ms /= prefs.speed * hurry;
    if (prefs.motion === "slow") ms *= 1.4;
    setWait(Math.round(ms));
    const t = setTimeout(() => go(cursor + 1), ms);
    return () => clearTimeout(t);
  }, [run, cursor, view, N, prefs.speed, prefs.swing, prefs.atSwing, prefs.stopAtMistake, prefs.motion, mainOnly, go]);

  return { playing: run !== null, until: run?.until ?? null, wait, start, stop };
}
