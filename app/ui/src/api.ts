import { useCallback, useEffect, useRef, useState } from "react";
import type { Moment, Position, Settings, Status } from "./types";

export async function api<T>(path: string, init?: { method?: string; body?: unknown }): Promise<T> {
  const res = await fetch("/api/" + path, {
    method: init?.method ?? "GET",
    headers: init?.body !== undefined ? { "Content-Type": "application/json" } : undefined,
    body: init?.body !== undefined ? JSON.stringify(init.body) : undefined,
  });
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new Error(typeof data?.detail === "string" ? data.detail : `the server answered ${res.status}`);
  return data as T;
}

export interface Results {
  key: string;
  positions: Record<number, Position>;
  moments: Record<number, Moment>;
  /** Accuracy of the other seats, from their own analyses. */
  others: Record<string, SeatSummary>;
}

export interface SeatSummary {
  accuracy: number | null;
  done: number;
  analysed?: number;
  total: number;
}

const empty = (key: string): Results => ({ key, positions: {}, moments: {}, others: {} });

interface Handlers {
  autoAnalyse: boolean;
  onSettings(s: Settings): void;
  onError(message: string): void;
  onFinished(name: string): void;
}

/** The live connection: watches one game from one seat and keeps its results. */
export function useLive(game: string | null, viewer: string | null, cursor: number, handlers: Handlers) {
  const key = game && viewer ? `${game}:${viewer}` : "";
  const [results, setResults] = useState<Results>(empty(""));
  const [status, setStatus] = useState<Status | null>(null);
  const [online, setOnline] = useState(false);
  const socket = useRef<WebSocket | null>(null);
  const latest = useRef({ game, viewer, cursor, key, handlers });
  latest.current = { game, viewer, cursor, key, handlers };

  const send = useCallback((message: object) => {
    if (socket.current?.readyState === WebSocket.OPEN) socket.current.send(JSON.stringify(message));
  }, []);

  const watch = useCallback(() => {
    const { game, viewer, cursor, handlers } = latest.current;
    if (!game || !viewer) return;
    send({ t: "watch", game, viewer });
    send({ t: "focus", i: cursor });
    if (handlers.autoAnalyse) send({ t: "analyse", game, viewer, first: true });
  }, [send]);

  useEffect(() => {
    let closed = false;
    let retry: number | undefined;
    // Many updates can arrive at once; apply them together.
    let waiting: any[] = [];
    let timer = 0;
    const flush = () => {
      timer = 0;
      const batch = waiting;
      waiting = [];
      setResults((old) => {
        const key = latest.current.key;
        let next = old.key === key ? old : empty(key);
        for (const m of batch) {
          if (`${m.game}:${m.viewer}` !== key) continue;
          next =
            m.t === "snapshot"
              ? { key, positions: m.positions, moments: m.moments, others: m.others ?? {} }
              : { ...next, positions: { ...next.positions, ...m.positions }, moments: { ...next.moments, ...m.moments } };
        }
        return next;
      });
    };
    const connect = () => {
      const ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/api/live`);
      socket.current = ws;
      ws.onopen = () => {
        setOnline(true);
        watch();
      };
      ws.onmessage = (event) => {
        const m = JSON.parse(event.data);
        const h = latest.current.handlers;
        if (m.t === "snapshot" || m.t === "update") {
          waiting.push(m);
          if (!timer) timer = window.setTimeout(flush, 80);
        } else if (m.t === "status") setStatus(m);
        else if (m.t === "settings") {
          h.onSettings(m.settings);
          watch();
        } else if (m.t === "error") h.onError(m.message);
        else if (m.t === "seat") {
          const { game, viewer } = latest.current;
          if (m.game === game && m.viewer !== viewer)
            setResults((old) => (old.key === latest.current.key ? { ...old, others: { ...old.others, [m.viewer]: m.summary } } : old));
        } else if (m.t === "finished") {
          const { game, viewer } = latest.current;
          if (m.viewer === viewer) h.onFinished(m.name);
          // Another seat of this game finished: fetch its accuracy (watch only, no analyse).
          if (m.game === game && m.viewer !== viewer) send({ t: "watch", game, viewer });
        }
      };
      ws.onclose = () => {
        if (socket.current !== ws) return;
        setOnline(false);
        if (!closed) retry = window.setTimeout(connect, 1500);
      };
    };
    connect();
    return () => {
      closed = true;
      clearTimeout(retry);
      clearTimeout(timer);
      socket.current?.close();
    };
  }, [watch]);

  useEffect(() => {
    setResults(empty(key));
    watch();
  }, [key, watch]);

  // Tell the server where we are, but not for every step of a fast scrub.
  useEffect(() => {
    const timer = window.setTimeout(() => send({ t: "focus", i: cursor }), 90);
    return () => clearTimeout(timer);
  }, [cursor, send]);

  return { results: results.key === key ? results : empty(key), status, online, send };
}
