/** One line under the board: who did what, and who got or lost what. */

import type { CSSProperties } from "react";
import type { Results } from "../api";
import { PLAYER, RESOURCES, name, points, swing } from "../format";
import { produced, type Step } from "../replay";
import type { Resource, View } from "../types";
import { Chip } from "./Art";
import { Die } from "./Die";

interface Effect {
  seat: number;
  got: [Resource, number][];
  lost: [Resource, number][];
  notes: { text: string; good: boolean }[];
}

/** What the last action changed, using only what your seat can see. */
function effects(view: View, cursor: number): Effect[] {
  if (cursor < 1) return [];
  const now = view.frames[cursor];
  const before = view.frames[cursor - 1];
  const made = produced(view, cursor);
  const list = view.colors.map((color, seat) => {
    const e: Effect = { seat, got: [], lost: [], notes: [] };
    const p = now.p[seat];
    const was = before.p[seat];
    const cards = p.res - was.res;
    const note = (text: string, good: boolean) => e.notes.push({ text, good });
    if (color === view.viewer) {
      RESOURCES.forEach((r, k) => {
        const d = now.hand[k] - before.hand[k];
        if (d > 0) e.got.push([r, d]);
        if (d < 0) e.lost.push([r, -d]);
      });
      for (const [card, n] of Object.entries(now.devs)) if (n > (before.devs[card] ?? 0)) note(card, true);
    } else {
      const mine = made.filter((m) => m.seat === seat);
      if (mine.length && mine.reduce((a, m) => a + m.n, 0) === cards) {
        for (const m of mine) {
          const same = e.got.find(([r]) => r === m.tile.res);
          if (same) same[1] += m.n;
          else e.got.push([m.tile.res!, m.n]);
        }
      } else if (cards) note(`${cards > 0 ? "+" : "−"}${Math.abs(cards)} ${Math.abs(cards) === 1 ? "card" : "cards"}`, cards > 0);
      if (p.dev > was.dev) note("+1 dev card", true);
    }
    const vp = p.vp - was.vp;
    if (vp) note(`${vp > 0 ? "+" : "−"}${Math.abs(vp)} VP`, vp > 0);
    if (p.lr && !was.lr) note("Longest Road", true);
    if (p.la && !was.la) note("Largest Army", true);
    return e;
  });
  return list.filter((e) => e.got.length || e.lost.length || e.notes.length);
}

export function Story({ view, cursor, results, threshold, step }: { view: View; cursor: number; results: Results; threshold: number; step: Step }) {
  const last = cursor > 0 ? view.log[cursor - 1] : null;
  const color = last ? view.colors[last.by] : null;
  const changed = effects(view, cursor);
  const here = results.positions[cursor];
  return (
    <div className="story" aria-live="polite" style={{ "--player": color ? PLAYER[color] : "transparent" } as CSSProperties}>
      {last?.dice && (
        <span className="roll" key={cursor}>
          <Die value={last.dice[0]} size={24} rolling={step.rolling ? step.impact : 0} />
          <Die value={last.dice[1]} size={24} rolling={step.rolling ? step.impact : 0} />
        </span>
      )}
      <span className="said" key={`s${cursor}`}>
        {color && <i className="swatch" />}
        {last ? <><b>{name(color!, view.viewer)}</b> {lower(last.text)}</> : "Start of the game"}
      </span>
      <span className="effects after" key={`e${cursor}`} style={{ animationDelay: `${step.impact + step.flight}ms` }}>
        {changed.map((e) => (
          <span key={e.seat} className="effect" style={{ "--player": PLAYER[view.colors[e.seat]] } as CSSProperties}>
            <i className="swatch" />
            {e.got.map(([r, n]) => <Chip key={`g${r}`} res={r} n={n} />)}
            {e.lost.length > 0 && <span className="lost">{e.lost.map(([r, n]) => <Chip key={`l${r}`} res={r} n={n} />)}</span>}
            {e.notes.map((n) => <span key={n.text} className={n.good ? "note gain" : "note loss"}>{n.text}</span>)}
          </span>
        ))}
      </span>
      {last && swing(here, threshold) && (
        <span className={`swing-chip num ${here!.d! > 0 ? "up" : "down"}`} key={`w${cursor}`} title="Change in your win chance">
          {points(here!.d!)}
        </span>
      )}
    </div>
  );
}

/** "You built a settlement" → "built a settlement", since the name goes first. */
function lower(text: string) {
  const m = text.match(/^(You|Red|Blue|White|Orange)\s+(.*)$/);
  return m ? m[2] : text;
}
