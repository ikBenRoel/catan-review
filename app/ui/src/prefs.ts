import { useEffect, useState, useSyncExternalStore } from "react";

export interface Prefs {
  theme: "system" | "dark" | "light";
  speed: number;
  sound: boolean;
  volume: number;
  stopAtMistake: boolean;
  autoAnalyse: boolean;
  /** Which rows the move list shows. */
  moves: "all" | "mine" | "errors";
}

export const DEFAULT_PREFS: Prefs = {
  theme: "system",
  speed: 1,
  sound: true,
  volume: 0.6,
  stopAtMistake: false,
  autoAnalyse: true,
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
  }, [prefs]);
  return [prefs, (patch) => setPrefs((p) => ({ ...p, ...patch }))];
}

const REDUCE = "(prefers-reduced-motion: reduce)";

/** The preferences as they apply: asking the system for less motion stops the
 *  dice and the flying cards. */
export type Playback = Prefs & { still: boolean };
export function useMotion(prefs: Prefs): Playback {
  const reduce = useSyncExternalStore(
    (changed) => {
      const query = window.matchMedia(REDUCE);
      query.addEventListener("change", changed);
      return () => query.removeEventListener("change", changed);
    },
    () => window.matchMedia(REDUCE).matches,
  );
  return { ...prefs, still: reduce };
}
