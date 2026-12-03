import { useEffect, useRef, useState } from "react";
import type { Results } from "../api";
import { GLYPH, LABELS, PLAYER, pct, points, real } from "../format";
import type { Label, View } from "../types";

/** Keeps the current row visible by scrolling only its own list. */
function useFollow(cursor: number, tab: string) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const box = ref.current;
    const row = box?.querySelector<HTMLElement>("[aria-current]");
    if (!box || !row) return;
    if (row.offsetTop < box.scrollTop) box.scrollTop = row.offsetTop - 24;
    else if (row.offsetTop + row.offsetHeight > box.scrollTop + box.clientHeight) box.scrollTop = row.offsetTop + row.offsetHeight - box.clientHeight + 24;
  }, [cursor, tab]);
  return ref;
}

/** The move list, as in a chess analysis board: your decisions with their
 *  verdicts, or every action with what it did to your chances. */
export function Lists({ view, cursor, results, mainOnly, go }: { view: View; cursor: number; results: Results; mainOnly: boolean; go(i: number): void }) {
  const [tab, setTab] = useState<"decisions" | "log">("decisions");
  const [filter, setFilter] = useState<Label | null>(null);
  const ref = useFollow(cursor, tab);
  const decisions = view.decisions.filter((d) => !mainOnly || d.main);
  const rated = decisions.map((d) => results.moments[d.i]).filter(Boolean);
  const scored = rated.filter((m) => m.accuracy !== null);
  const accuracy = scored.length ? scored.reduce((a, m) => a + m.accuracy!, 0) / scored.length : null;
  const shown = decisions.filter((d) => !filter || results.moments[d.i]?.label === filter);

  return (
    <section className="moves">
      <div className="summary">
        <span className="acc" title={`Accuracy over ${rated.length} of ${decisions.length} decisions rated`}>
          <b className="num">{accuracy === null ? "–" : accuracy.toFixed(1)}</b>
          <small>accuracy</small>
        </span>
        <span className="counts">
          {LABELS.map((l) => (
            <button key={l} className={`count ${l}`} aria-pressed={filter === l} onClick={() => { setFilter(filter === l ? null : l); setTab("decisions"); }} title={filter === l ? "Show all" : `Only ${l}`}>
              <span className="g">{GLYPH[l]}</span>
              <b className="num">{rated.filter((m) => m.label === l).length}</b>
            </button>
          ))}
        </span>
      </div>
      <div className="tabs" role="tablist">
        <button role="tab" aria-selected={tab === "decisions"} onClick={() => setTab("decisions")}>Your decisions</button>
        <button role="tab" aria-selected={tab === "log"} onClick={() => setTab("log")}>All actions</button>
      </div>
      <div className="rows" ref={ref}>
        {tab === "decisions" ? (
          shown.length ? (
            shown.map((d, k) => {
              const m = results.moments[d.i];
              const newTurn = k === 0 || shown[k - 1].turn !== d.turn;
              return (
                <button key={d.i} className={`row ${m?.label ?? "pending"}`} aria-current={cursor === d.i + 1 || undefined} onClick={() => go(d.i + 1)}>
                  <span className="num turn">{newTurn ? d.turn : ""}</span>
                  <span className="text">{d.text}</span>
                  <span className="g">{m ? GLYPH[m.label] : "·"}</span>
                  <span className="num pc">{m && m.label !== "Decided" ? pct(m.playedWin) : ""}</span>
                </button>
              );
            })
          ) : (
            <p className="muted empty">Nothing here yet.</p>
          )
        ) : (
          view.log.map((l, i) => {
            const r = results.positions[i + 1];
            const newTurn = i === 0 || view.log[i - 1].turn !== l.turn;
            const d = real(r) && Math.abs(r!.d!) >= 0.01 ? r!.d! : null;
            return (
              <button key={i} className="row log" aria-current={cursor === i + 1 || undefined} onClick={() => go(i + 1)}>
                <span className="num turn">{newTurn ? l.turn : ""}</span>
                <span className="text"><i className="swatch" style={{ background: PLAYER[view.colors[l.by]] }} />{l.text}</span>
                <span className={`num pc ${d === null ? "" : d > 0 ? "up" : "down"}`}>{d === null ? "" : points(d)}</span>
              </button>
            );
          })
        )}
      </div>
    </section>
  );
}
