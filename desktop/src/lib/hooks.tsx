import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import type { Change } from "../api/types";

// ------------------------------------------------------------------ toasts
type Toast = { id: number; text: string; tone: "" | "error" | "claude" };
const ToastContext = createContext<(text: string, tone?: Toast["tone"]) => void>(() => {});

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const show = useCallback((text: string, tone: Toast["tone"] = "") => {
    const id = Date.now() + Math.random();
    setToasts((t) => [...t, { id, text, tone }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), tone === "error" ? 7000 : 3800);
  }, []);
  return (
    <ToastContext.Provider value={show}>
      {children}
      <div className="toasts" aria-live="polite">
        {toasts.map((t) => <div key={t.id} className={`toast ${t.tone}`}>{t.text}</div>)}
      </div>
    </ToastContext.Provider>
  );
}

export const useToast = () => useContext(ToastContext);

// ------------------------------------------------------------------ data
export function useData<T>(key: unknown[], path: string | null) {
  return useQuery<T>({ queryKey: key, queryFn: () => api.get<T>(path as string), enabled: path !== null });
}

/** A write: runs fn, shows a toast, refreshes every query. Errors show as a red toast and are re-thrown
 * so forms can keep their state. */
export function useAction<A, R = unknown>(fn: (args: A) => Promise<R>, success?: string | ((r: R) => string | null)) {
  const qc = useQueryClient();
  const toast = useToast();
  const m = useMutation<R, Error, A>({
    mutationFn: fn,
    onSuccess: (r) => {
      const text = typeof success === "function" ? success(r) : success;
      if (text) toast(text);
      void qc.invalidateQueries();
    },
    onError: (e) => toast(e.message, "error"),
  });
  return { run: (args: A) => m.mutateAsync(args), busy: m.isPending, error: m.error };
}

// ------------------------------------------------------------------ live updates
/** Polls the change log. When anything changes (another window, or Claude through the MCP server),
 * every query refreshes; changes made by Claude are announced. */
export function useLiveUpdates(): boolean {
  const qc = useQueryClient();
  const toast = useToast();
  const last = useRef<number | null>(null);
  const [online, setOnline] = useState(true);
  useEffect(() => {
    let stopped = false;
    const tick = async () => {
      try {
        const { id } = await api.get<{ id: number }>("/api/changes/latest");
        setOnline(true);
        if (last.current !== null && id > last.current) {
          const recent = await api.get<Change[]>(`/api/history?limit=${Math.min(20, id - last.current)}`);
          const fromClaude = recent.filter((c) => c.actor === "claude");
          if (fromClaude.length) {
            toast(`Claude made ${fromClaude.length} change${fromClaude.length > 1 ? "s" : ""}: ${fromClaude[0].text}`, "claude");
          }
          void qc.invalidateQueries();
        }
        last.current = id;
      } catch {
        setOnline(false);
      }
      if (!stopped) setTimeout(tick, 4000);
    };
    void tick();
    return () => { stopped = true; };
  }, [qc, toast]);
  return online;
}

// ------------------------------------------------------------------ look
export const COLOURS = { blue: "Blue", aqua: "Aqua", green: "Green", violet: "Violet", rose: "Rose", grey: "Grey" };
export const MENUS = { top: "Top", bottom: "Bottom", left: "Left" };

/** Light or dark, the theme colour and where the menu sits. app.css reads all three from the root element. */
export function applyLook(ui: { theme?: string; colour?: string; menu?: string } = {}) {
  const root = document.documentElement;
  if (ui.theme === "light" || ui.theme === "dark") root.dataset.theme = ui.theme;
  else delete root.dataset.theme;
  root.dataset.colour = ui.colour ?? "blue";
  root.dataset.menu = ui.menu ?? "bottom";
}
