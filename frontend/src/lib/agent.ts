/**
 * Which HomeData agent this page looks at. The house's live agent unless the
 * visitor chose another, which this browser remembers.
 */

import { useCallback, useState } from "react";
import { isNpub } from "@tollbooth-dpyc/web";

/** The live agent, home-data-agent@tollbooth-dpyc.org. */
export const DEFAULT_AGENT = "npub144pd4djdcxfu0af7quvl9tyqpgpaqd8dl76tdt8rhggr0704k26sg6qjfe";

/** Where to read an agent's profile and relay list before its own list is known: the app's defaults. */
export const DEFAULT_RELAYS = ["wss://relay.tollbooth-dpyc.org", "wss://relay.primal.net", "wss://offchain.pub"];

const KEY = "homedata.agent";

function storedAgent(): string {
  const saved = globalThis.localStorage?.getItem(KEY) ?? "";
  return isNpub(saved) ? saved : DEFAULT_AGENT;
}

/** `[agent npub, choose another]`; choosing the default forgets the choice. */
export function useAgent(): [string, (npub: string) => void] {
  const [agent, setAgent] = useState(storedAgent);
  const choose = useCallback((npub: string) => {
    if (!isNpub(npub)) return;
    if (npub === DEFAULT_AGENT) globalThis.localStorage?.removeItem(KEY);
    else globalThis.localStorage?.setItem(KEY, npub);
    setAgent(npub);
  }, []);
  return [agent, choose];
}
