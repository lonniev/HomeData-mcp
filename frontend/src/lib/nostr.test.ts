import { describe, expect, it } from "vitest";
import type { Event } from "nostr-tools";
import { newestSigned, profileOf, relaysOf } from "./nostr.ts";

const ev = (over: Partial<Event>): Event => ({
  id: "0",
  pubkey: "a",
  created_at: 1,
  kind: 0,
  tags: [],
  content: "",
  sig: "0",
  ...over,
});
const trust = () => true;

describe("the agent's public events", () => {
  it("take the newest of a kind that the agent signed", () => {
    const old = ev({ created_at: 1 });
    const fresh = ev({ created_at: 2 });
    const other = ev({ created_at: 3, pubkey: "b" });
    expect(newestSigned([old, fresh, other], 0, "a", trust)).toBe(fresh);
    expect(newestSigned([old, fresh], 0, "a", (e) => e !== fresh)).toBe(old);
    expect(newestSigned([old], 10002, "a", trust)).toBeNull();
  });
  it("read a profile, preferring the display name", () => {
    expect(profileOf(ev({ content: JSON.stringify({ name: "HomeData agent", nip05: "home-data-agent@tollbooth-dpyc.org" }) }))).toEqual({
      name: "HomeData agent",
      about: "",
      picture: "",
      nip05: "home-data-agent@tollbooth-dpyc.org",
    });
    expect(profileOf(ev({ content: JSON.stringify({ name: "x", display_name: "Barn" }) }))?.name).toBe("Barn");
    expect(profileOf(ev({ content: "not json" }))).toBeNull();
    expect(profileOf(ev({ content: "[1]" }))).toBeNull();
  });
  it("read a relay list's URLs once each", () => {
    const list = ev({ kind: 10002, tags: [["r", "wss://a"], ["r", "wss://a"], ["r", "https://x"], ["p", "wss://b"], ["r", "wss://c", "write"]] });
    expect(relaysOf(list)).toEqual(["wss://a", "wss://c"]);
  });
});
