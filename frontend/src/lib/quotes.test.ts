import { describe, expect, it } from "vitest";
import { QUOTES } from "./quotes.ts";

describe("HomeData quotes", () => {
  it("keeps a wait's worth of attributed lines, and never the penny-earned misquote", () => {
    expect(QUOTES.length).toBeGreaterThanOrEqual(30);
    expect(QUOTES.length).toBeLessThanOrEqual(40);
    for (const quote of QUOTES) {
      expect(quote.text.trim(), quote.author).not.toBe("");
      expect(quote.author.trim(), quote.text).not.toBe("");
    }
    expect(QUOTES.some((q) => /penny earned/i.test(q.text))).toBe(false);
    expect(QUOTES.some((q) => q.text === "A penny saved is two pence clear." && q.author === "Benjamin Franklin")).toBe(
      true,
    );
    expect(QUOTES.some((q) => /eternal vigilance/i.test(q.text) && q.author === "John Philpot Curran")).toBe(true);
    expect(QUOTES.filter((q) => q.author === "English proverb").length).toBeGreaterThan(0);
  });
});
