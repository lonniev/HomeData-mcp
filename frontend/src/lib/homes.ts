/**
 * The signed-in patron's homes, from `my_homes`, and which one this browser
 * is looking at. Selection is per browser; the list itself comes from the MCP.
 */

import { createContext, createElement, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { isNpub } from "@tollbooth-dpyc/web";
import { useAppShell } from "@tollbooth-dpyc/web/react";
import { myHomes, type HomeSummary } from "./mcp.ts";

const KEY = "homedata.home";

export function storedHome(): string {
  const saved = globalThis.localStorage?.getItem(KEY) ?? "";
  return isNpub(saved) ? saved : "";
}

export function saveHome(npub: string) {
  if (isNpub(npub)) globalThis.localStorage?.setItem(KEY, npub);
  else globalThis.localStorage?.removeItem(KEY);
}

export interface HomesState {
  homes: HomeSummary[];
  selected: HomeSummary | null;
  loading: boolean;
  error: boolean;
  select: (npub: string) => void;
  reload: () => Promise<void>;
}

const HomesContext = createContext<HomesState | null>(null);

function pick(homes: HomeSummary[], wanted: string): HomeSummary | null {
  return homes.find((h) => h.agent_npub === wanted) ?? homes[0] ?? null;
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
    if (selected) saveHome(selected.agent_npub);
  }, [selected]);

  const select = useCallback((npub: string) => {
    if (!isNpub(npub)) return;
    setWanted(npub);
    saveHome(npub);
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
