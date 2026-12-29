/**
 * What an agent says about itself in public, read straight from the relays by
 * the browser: its profile (kind 0) and its relay list (kind 10002, NIP-65).
 * Only events the agent signed count; the newest of each kind wins.
 */

import { SimplePool, verifyEvent, type Event } from "nostr-tools";
import { npubToHex } from "@tollbooth-dpyc/web";
import { DEFAULT_RELAYS } from "./agent.ts";

export interface AgentProfile {
  name: string;
  about: string;
  picture: string;
  nip05: string;
}

export interface AgentPublic {
  profile: AgentProfile | null;
  /** The agent's own relays, from its NIP-65 list; empty when it has none. */
  relays: string[];
}

/** The newest event of `kind` that `hex` signed, or null. */
export function newestSigned(events: Event[], kind: number, hex: string, verify = verifyEvent): Event | null {
  return events
    .filter((e) => e.kind === kind && e.pubkey === hex && verify(e))
    .reduce<Event | null>((best, e) => (!best || e.created_at > best.created_at ? e : best), null);
}

const text = (v: unknown): string => (typeof v === "string" ? v : "");

/** A kind 0's fields, or null when its content is not a JSON object. */
export function profileOf(event: Event): AgentProfile | null {
  try {
    const p = JSON.parse(event.content) as Record<string, unknown>;
    if (!p || typeof p !== "object" || Array.isArray(p)) return null;
    return { name: text(p.display_name) || text(p.name), about: text(p.about), picture: text(p.picture), nip05: text(p.nip05) };
  } catch {
    return null;
  }
}

/** The relay URLs a NIP-65 list names, each once, in its order. */
export function relaysOf(event: Event): string[] {
  const urls = event.tags.filter((t) => t[0] === "r" && /^wss?:\/\//.test(t[1] ?? "")).map((t) => t[1]);
  return [...new Set(urls)];
}

/** Ask the relays once for the agent's profile and relay list. */
export async function readAgentPublic(npub: string, relays = DEFAULT_RELAYS): Promise<AgentPublic> {
  const hex = npubToHex(npub);
  const pool = new SimplePool();
  try {
    const events = await pool.querySync(relays, { kinds: [0, 10002], authors: [hex] }, { maxWait: 4000 });
    const kind0 = newestSigned(events, 0, hex);
    const list = newestSigned(events, 10002, hex);
    return { profile: kind0 && profileOf(kind0), relays: list ? relaysOf(list) : [] };
  } finally {
    pool.close(relays);
  }
}
