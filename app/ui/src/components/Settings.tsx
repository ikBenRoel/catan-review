import { RotateCcw } from "lucide-react";
import { useState, type ReactNode } from "react";
import { api } from "../api";
import type { Prefs } from "../prefs";
import type { Meta, Settings as Values } from "../types";
import { play } from "../sound";
import { Dialog } from "./Dialog";

function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return (
    <div className="field">
      <div>
        <span>{label}</span>
        {hint && <small className="muted">{hint}</small>}
      </div>
      {children}
    </div>
  );
}

function Choice<T extends string | number | boolean>({ value, options, onChange }: { value: T; options: [T, string][]; onChange(v: T): void }) {
  return (
    <div className="seg" role="radiogroup">
      {options.map(([v, text]) => (
        <button key={String(v)} type="button" role="radio" aria-checked={v === value} onClick={() => onChange(v)}>{text}</button>
      ))}
    </div>
  );
}

const SWITCH: [boolean, string][] = [[true, "On"], [false, "Off"]];
const ENGINE_NAMES: Record<string, string> = { rust: "Rust", python: "Python", planner: "Planner (1 vs 1)" };

interface Props {
  meta: Meta;
  prefs: Prefs;
  setPrefs(p: Partial<Prefs>): void;
  onSaved(s: Values): void;
  onReset(): void;
  onClose(): void;
}

export function Settings({ meta, prefs, setPrefs, onSaved, onReset, onClose }: Props) {
  const [draft, setDraft] = useState<Record<string, string | number>>({ ...meta.settings });
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const changed = Object.entries(draft).some(([k, v]) => String(meta.settings[k as keyof Values]) !== String(v));
  const set = (key: keyof Values) => (v: string | number) => setDraft((d) => ({ ...d, [key]: v }));

  const number = (key: keyof Values, step = 1) => (
    <input type="number" className="num" aria-label={key} step={step} min={meta.limits[key]?.[0]} max={meta.limits[key]?.[1]} value={draft[key]} onChange={(e) => set(key)(e.target.value)} />
  );

  const apply = async () => {
    setSaving(true);
    setError("");
    try {
      // Only what changed: on the public demo the rest may lie outside the visitors' bounds.
      const body = Object.fromEntries(Object.entries(draft).filter(([k, v]) => String(meta.settings[k as keyof Values]) !== String(v)));
      onSaved(await api<Values>("settings", { method: "PUT", body }));
      onClose();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog
      title="Settings"
      side
      onClose={onClose}
      footer={
        <>
          {error && <p className="error">{error}</p>}
          <button className="hbtn" onClick={() => setDraft({ ...meta.defaults, ...Object.fromEntries(meta.fixed.map((k) => [k, meta.settings[k as keyof Values]])) })}><RotateCcw /> Analysis defaults</button>
          <button className="hbtn primary" disabled={!changed || saving} onClick={apply}>Apply to analysis</button>
        </>
      }
    >
      <h3>View</h3>
      <Field label="Theme"><Choice value={prefs.theme} onChange={(theme) => setPrefs({ theme })} options={[["system", "System"], ["dark", "Dark"], ["light", "Light"]]} /></Field>
      <Field label="Sound">
        <input type="range" aria-label="Volume" min="0" max="1" step="0.05" value={prefs.sound ? prefs.volume : 0}
          onChange={(e) => { const v = Number(e.target.value); setPrefs(v > 0 ? { volume: v, sound: true } : { sound: false }); }}
          onPointerUp={() => play("settlement")} />
      </Field>
      <Field label="Playback speed"><Choice value={prefs.speed} onChange={(speed) => setPrefs({ speed })} options={[[0.5, "0.5×"], [1, "1×"], [2, "2×"], [4, "4×"]]} /></Field>
      <Field label="Stop playback at my mistakes"><Choice value={prefs.stopAtMistake} onChange={(stopAtMistake) => setPrefs({ stopAtMistake })} options={SWITCH} /></Field>
      <Field label="Analyse a game when it opens"><Choice value={prefs.autoAnalyse} onChange={(autoAnalyse) => setPrefs({ autoAnalyse })} options={SWITCH} /></Field>

      <h3>Analysis</h3>
      {meta.public && <p className="muted">On this demo these settings are shared by everyone who visits.</p>}
      <Field label="Bot that suggests a move" hint={meta.bots.find((b) => b.id === draft.bot)?.hint}>
        <select aria-label="Bot" value={String(draft.bot)} onChange={(e) => set("bot")(e.target.value)}>
          {meta.bots.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
        </select>
      </Field>
      <Field label="Options per decision" hint="Your move is always included">{number("candidates")}</Field>
      <Field label="Decisions"><Choice value={String(draft.decisions)} onChange={set("decisions")} options={[["all", "All"], ["main", "Main only"]]} /></Field>
      <details className="advanced">
        <summary>Advanced</summary>
        <Field label="Worlds per decision" hint={draft.method === "adaptive" ? "More only where the best move is unclear" : "The same number everywhere"}>
          <Choice value={String(draft.method)} onChange={set("method")} options={[["adaptive", "Adaptive"], ["fixed", "Fixed"]]} />
        </Field>
        {draft.method === "adaptive" ? (
          <>
            <Field label="Start with">{number("start", 16)}</Field>
            <Field label="Add per round">{number("step", 16)}</Field>
            <Field label="At most">{number("cap", 64)}</Field>
            <Field label="Certainty" hint="Standard errors ahead to stop; 2 ≈ 95%">{number("z", 0.5)}</Field>
          </>
        ) : (
          <Field label="Worlds">{number("worlds", 64)}</Field>
        )}
        <Field label="Worlds per point of the line" hint="More is steadier and slower">{number("curveWorlds", 32)}</Field>

        {!meta.fixed.includes("threads") && <Field label="Threads" hint={`This machine has ${meta.cores}`}>{number("threads")}</Field>}
        <Field label="Engine" hint={`Who plays the simulated games: the value bot (Rust fast${meta.engines.includes("python") ? ", Python the reference" : ""}) or the much stronger planner, 1 vs 1 only`}>
          <Choice value={String(draft.engine)} onChange={set("engine")} options={meta.engines.map((e) => [e, ENGINE_NAMES[e] ?? e] as [string, string])} />
        </Field>
        <Field label="Seed" hint="Which hidden worlds are drawn">{number("seed")}</Field>
        {!meta.public && (
          <Field label="This game's results" hint="Throw them away and simulate again">
            <button className="hbtn" onClick={() => { if (confirm("Throw away the simulations of this game from this seat?")) { onReset(); onClose(); } }}>Start over</button>
          </Field>
        )}
      </details>
    </Dialog>
  );
}
