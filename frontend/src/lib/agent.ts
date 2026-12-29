/**
 * Which HomeData agent a public Status lookup is looking at. Signed-in pages
 * use the selected home from `my_homes` instead. Nothing is assumed: a
 * visitor who has not named an agent sees an empty lookup, never a hardcoded
 * house.
 */

import { useCallback, useState } from "react";
import { isNpub } from "@tollbooth-dpyc/web";

/** Where to read an agent's profile and relay list before its own list is known: the app's defaults. */
export const DEFAULT_RELAYS = ["wss://relay.tollbooth-dpyc.org", "wss://relay.primal.net", "wss://offchain.pub"];

const KEY = "homedata.lookup";

function storedLookup(): string {
  const saved = globalThis.localStorage?.getItem(KEY) ?? "";
  return isNpub(saved) ? saved : "";
}

/** `[agent npub or "", choose one]` for the public Status lookup. */
export function useLookupAgent(): [string, (npub: string) => void] {
  const [agent, setAgent] = useState(storedLookup);
  const choose = useCallback((npub: string) => {
    if (!isNpub(npub)) return;
    globalThis.localStorage?.setItem(KEY, npub);
    setAgent(npub);
  }, []);
  return [agent, choose];
}

/** The selected home's agent npub, or "" when none is selected. */
export { useSelectedAgent as useAgent } from "./homes.ts";
