/**
 * The signed-in patron's homes, from `my_homes`, and which one this browser
 * is looking at. Selection is per browser; the list itself comes from the MCP.
 */

import { createContext, createElement, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { useAppShell } from "@tollbooth-dpyc/web/react";
import { myHomes, type HomeSummary } from "./mcp.ts";

const KEY = "homedata.home";

/** A home key is an opaque ``home.id`` or, for older snapshots, an agent npub. */
export function isHomeKey(value: string): boolean {
  return value.length > 0 && value.length <= 256 && !/\s/.test(value);
}

export function homeKey(home: { key?: string; home_id?: string; agent_npub: string }): string {
  return home.key || home.home_id || home.agent_npub;
}

export function storedHome(): string {
  const saved = globalThis.localStorage?.getItem(KEY) ?? "";
  return isHomeKey(saved) ? saved : "";
}

export function saveHome(key: string) {
  if (isHomeKey(key)) globalThis.localStorage?.setItem(KEY, key);
  else globalThis.localStorage?.removeItem(KEY);
}

export interface HomesState {
  homes: HomeSummary[];
  selected: HomeSummary | null;
  loading: boolean;
  error: boolean;
  select: (key: string) => void;
  reload: () => Promise<void>;
}

const HomesContext = createContext<HomesState | null>(null);

function pick(homes: HomeSummary[], wanted: string): HomeSummary | null {
  return homes.find((h) => homeKey(h) === wanted) ?? homes[0] ?? null;
}

export function HomesProvider({ children }: { children: ReactNode }) {
  const { session } = useAppShell();
  const [homes, setHomes] = useState<HomeSummary[]>([]);
  const [wanted, setWanted] = useState(storedHome);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(false);

  const reload = useCallback(async () => {
    if (!session.signedIn) {
      setHomes([]);
      setError(false);
      return;
    }
    setLoading(true);
    setError(false);
    try {
      const page = await myHomes();
      setHomes(page.homes);
    } catch {
      setHomes([]);
      setError(true);
    } finally {
      setLoading(false);
    }
  }, [session.signedIn]);

  useEffect(() => {
    void reload();
  }, [reload]);

  const selected = useMemo(() => pick(homes, wanted), [homes, wanted]);

  useEffect(() => {
    if (selected) saveHome(homeKey(selected));
  }, [selected]);

  const select = useCallback((key: string) => {
    if (!isHomeKey(key)) return;
    setWanted(key);
    saveHome(key);
  }, []);

  const value = useMemo<HomesState>(
    () => ({ homes, selected, loading, error, select, reload }),
    [homes, selected, loading, error, select, reload],
  );

  return createElement(HomesContext.Provider, { value }, children);
}

export function useHomes(): HomesState {
  const ctx = useContext(HomesContext);
  if (!ctx) {
    return { homes: [], selected: null, loading: false, error: false, select: () => {}, reload: async () => {} };
  }
  return ctx;
}

/** The selected home's agent npub, or "" when the patron has none. */
export function useSelectedAgent(): string {
  return useHomes().selected?.agent_npub ?? "";
}
