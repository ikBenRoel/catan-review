/** Everyone at the table as one compact row each, the way game clients show
 *  them: colour, name, what they hold, points. Your own row opens up into
 *  your hand. */

import { Axe, Gift, Route, Star, Swords, Wheat, type LucideIcon } from "lucide-react";
import type { CSSProperties } from "react";
import { PLAYER, RES, RESOURCES, name } from "../format";
import type { View } from "../types";
import { ResIcon } from "./Art";
import { CardBack, DevBack, House, Knight, Road } from "./Icons";

const DEVS: Record<string, { icon: LucideIcon; does: string }> = {
  Knight: { icon: Swords, does: "Move the robber and steal a card" },
  Monopoly: { icon: Axe, does: "Take all of one resource from everyone" },
  "Year of Plenty": { icon: Wheat, does: "Take two resources from the bank" },
  "Road Building": { icon: Route, does: "Build two roads for free" },
  "Victory Point": { icon: Star, does: "One hidden point" },
};

function Change({ by, at }: { by: number; at: number }) {
  if (!by) return null;
  return (
    <em key={at} className={by > 0 ? "change gain" : "change loss"}>
      {by > 0 ? "+" : "−"}
      {Math.abs(by)}
    </em>
  );
}

/** Cards of this kind bought during the current turn: playable from the next. */
function fresh(view: View, cursor: number, card: string) {
  const turn = view.frames[cursor].turn;
  let start = cursor;
  while (start > 0 && view.frames[start - 1].turn === turn) start--;
  return Math.max(0, (view.frames[cursor].devs[card] ?? 0) - (view.frames[start].devs[card] ?? 0));
}

function Row({ view, cursor, seat }: { view: View; cursor: number; seat: number }) {
  const color = view.colors[seat];
  const me = color === view.viewer;
  const frame = view.frames[cursor];
  const before = view.frames[Math.max(0, cursor - 1)];
  const p = frame.p[seat];
  const was = before.p[seat];
  const vp = me ? frame.vpTrue : p.vp;
  const vpWas = me ? before.vpTrue : was.vp;
  const active = view.log[cursor]?.by === seat;
  const devs = Object.entries(frame.devs);

  return (
    <div className={`player${active ? " active" : ""}${me ? " me" : ""}`} data-seat={color} style={{ "--player": PLAYER[color] } as CSSProperties}>
      <div className="line">
        <span className="plate">
          <House fill={PLAYER[color]} size={18} />
          <span className="who">{name(color, view.viewer)}</span>
        </span>
        <span className="stats">
          <span className="stat" data-cards="" title="Resource cards">
            <CardBack />
            <b className="num">{p.res}</b>
            <Change by={p.res - was.res} at={cursor} />
          </span>
          <span className="stat" title="Development cards">
            <DevBack />
            <b className="num">{p.dev}</b>
            <Change by={p.dev - was.dev} at={cursor} />
          </span>
          <span className={p.la ? "stat held" : "stat"} title={p.la ? "Largest Army (2 points)" : "Knights played"}>
            <Knight />
            <b className="num">{p.knights}</b>
          </span>
          <span className={p.lr ? "stat held" : "stat"} title={p.lr ? "Longest Road (2 points)" : "Longest road"}>
            <Road />
            <b className="num">{p.road}</b>
          </span>
        </span>
        <span className="vp" title={me ? "Victory points, hidden ones included" : "Visible victory points"}>
          <b className="num" key={vp}>{vp}</b>
          <small>/{view.vpsToWin}</small>
          <Change by={vp - vpWas} at={cursor} />
        </span>
      </div>
      {me && (
        <div className="hand">
          {RESOURCES.map((r, k) => {
            const n = frame.hand[k];
            return (
              <span key={r} data-res={k} className={n ? "rcard" : "rcard empty"} style={{ "--res": RES[r].fill } as CSSProperties} title={`${n} ${RES[r].name}`}>
                <ResIcon res={r} size={20} />
                <b className="num" key={n}>{n}</b>
                <Change by={n - before.hand[k]} at={cursor} />
              </span>
            );
          })}
          {devs.length > 0 && <span className="divider" />}
          {devs.map(([card, n]) => {
            const Icon = DEVS[card]?.icon ?? Gift;
            const waiting = card === "Victory Point" ? 0 : fresh(view, cursor, card);
            return (
              <span key={card} className={waiting === n ? "dcard waiting" : "dcard"} title={`${card}: ${waiting === n ? "bought this turn, playable next turn" : DEVS[card]?.does ?? ""}`}>
                <Icon />
                {n > 1 && <b className="num">{n}</b>}
                <Change by={n - (before.devs[card] ?? 0)} at={cursor} />
              </span>
            );
          })}
        </div>
      )}
    </div>
  );
}

export function Players({ view, cursor }: { view: View; cursor: number }) {
  const mine = view.colors.indexOf(view.viewer);
  const order = view.colors.map((_, i) => i).filter((i) => i !== mine);
  order.push(mine);
  return (
    <section className="players">
      {order.map((seat) => (
        <Row key={view.colors[seat]} view={view} cursor={cursor} seat={seat} />
      ))}
    </section>
  );
}
