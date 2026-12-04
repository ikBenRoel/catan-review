import { Trash2, Upload } from "lucide-react";
import { useRef, useState } from "react";
import { api } from "../api";
import { PLAYER, name } from "../format";
import type { GameSummary } from "../types";
import { Dialog } from "./Dialog";

const SOURCE = { upload: "Added by you", saved: "Saved bot game", review: "Earlier review" };

interface Props {
  games: GameSummary[];
  current: string | null;
  open(id: string): void;
  changed(): Promise<unknown>;
  onClose(): void;
}

export function Library({ games, current, open, changed, onClose }: Props) {
  const [search, setSearch] = useState("");
  const [message, setMessage] = useState<{ text: string; bad?: boolean } | null>(null);
  const [over, setOver] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const shown = games.filter((g) => `${g.name} ${g.mode} ${g.seed}`.toLowerCase().includes(search.toLowerCase()));

  const add = async (file: File) => {
    setMessage({ text: `Checking ${file.name} by replaying every action` });
    try {
      let doc: unknown;
      try {
        doc = JSON.parse(await file.text());
      } catch {
        throw new Error("this isn't a JSON file");
      }
      const { id } = await api<{ id: string }>("games", { method: "POST", body: doc });
      await changed();
      open(id);
    } catch (e) {
      setMessage({ text: `Couldn't add ${file.name}: ${(e as Error).message}`, bad: true });
    }
  };

  const remove = async (g: GameSummary) => {
    if (!confirm(`Remove “${g.name}” from this library?`)) return;
    try {
      await api(`games/${g.id}`, { method: "DELETE" });
      await changed();
    } catch (e) {
      setMessage({ text: (e as Error).message, bad: true });
    }
  };

  return (
    <Dialog title="Games" onClose={onClose}>
      <button
        className={over ? "drop over" : "drop"}
        onClick={() => input.current!.click()}
        onDragOver={(e) => { e.preventDefault(); setOver(true); }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => { e.preventDefault(); setOver(false); const f = e.dataTransfer.files[0]; if (f) add(f); }}
      >
        <Upload />
        <strong>Choose a file or drop it here</strong>
        <span>A game file or a review file. It is checked by replaying every action.</span>
      </button>
      <input ref={input} type="file" accept=".json,application/json" hidden onChange={(e) => { const f = e.target.files?.[0]; if (f) add(f); e.target.value = ""; }} />
      {message && <p className={message.bad ? "msg err" : "msg"}>{message.text}</p>}
      <input type="search" placeholder="Search" aria-label="Search games" value={search} onChange={(e) => setSearch(e.target.value)} />
      <div className="games">
        {shown.map((g) => (
          <div key={g.id} className="game" aria-current={g.id === current || undefined}>
            <button onClick={() => open(g.id)}>
              <span className="title">{g.name}</span>
              <span className="sub">{SOURCE[g.source]} · {g.mode === "1v1" ? "1 vs 1" : `${g.colors.length} players`} · {g.turns} turns</span>
              <span className="result num">
                {g.colors.map((c) => (
                  <span key={c} className={c === g.winner ? "won" : "muted"} title={`${name(c)}${c === g.winner ? " won" : ""}`}>
                    <i className="dot sm" style={{ background: PLAYER[c] }} />{g.finalVP[c]}
                  </span>
                ))}
              </span>
            </button>
            {g.source === "upload" && <button className="del" onClick={() => remove(g)} aria-label={`Remove ${g.name}`}><Trash2 /></button>}
          </div>
        ))}
        {!shown.length && <p className="muted">No games match.</p>}
      </div>
    </Dialog>
  );
}
