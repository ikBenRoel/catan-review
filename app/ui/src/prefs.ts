import { useEffect, useState, useSyncExternalStore } from "react";

export interface Prefs {
  theme: "system" | "dark" | "light";
  motion: "off" | "normal" | "slow";
  speed: number;
  sound: boolean;
  volume: number;
  swing: number;
  atSwing: "hold" | "pause" | "carry";
  stopAtMistake: boolean;
  walk: boolean;
  autoAnalyse: boolean;
  band: boolean;
  marks: boolean;
  /** Which rows the move list shows. */
  moves: "all" | "mine" | "errors";
}

export const DEFAULT_PREFS: Prefs = {
  theme: "system",
  motion: "normal",
  speed: 1,
  sound: true,
  volume: 0.6,
  swing: 0.05,
  atSwing: "hold",
  stopAtMistake: false,
  walk: true,
  autoAnalyse: true,
  band: true,
  marks: true,
  moves: "all",
};

export function stored<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key);
    return raw ? { ...fallback, ...JSON.parse(raw) } : fallback;
  } catch {
    return fallback;
  }
}

export function usePrefs(): [Prefs, (p: Partial<Prefs>) => void] {
  const [prefs, setPrefs] = useState<Prefs>(() => stored("catan.prefs", DEFAULT_PREFS));
  useEffect(() => {
    localStorage.setItem("catan.prefs", JSON.stringify(prefs));
    const root = document.documentElement;
    if (prefs.theme === "system") delete root.dataset.theme;
    else root.dataset.theme = prefs.theme;
    root.dataset.motion = prefs.motion;
  }, [prefs]);
  return [prefs, (patch) => setPrefs((p) => ({ ...p, ...patch }))];
}

const REDUCE = "(prefers-reduced-motion: reduce)";

/** The preferences as they apply: asking the system for less motion also stops
 *  what is animated from script, which the style sheet can't reach. */
export function useMotion(prefs: Prefs): Prefs {
  const reduce = useSyncExternalStore(
    (changed) => {
      const query = window.matchMedia(REDUCE);
      query.addEventListener("change", changed);
      return () => query.removeEventListener("change", changed);
    },
    () => window.matchMedia(REDUCE).matches,
  );
  return reduce ? { ...prefs, motion: "off" } : prefs;
}
