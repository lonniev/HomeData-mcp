import { describe, expect, it } from "vitest";
import { ago, day, length, when } from "./time.ts";

describe("times", () => {
  it("always carry the four-digit year, in the viewer's zone", () => {
    const at = Date.UTC(2026, 11, 29, 14, 15) / 1000;
    expect(when(at, "America/New_York")).toMatch(/2026/);
    expect(when(at, "America/New_York")).toMatch(/9:15/);
    expect(when("2026-12-29T14:15:00Z", "Asia/Tokyo")).toMatch(/2026/);
    expect(day(Date.UTC(2026, 11, 31, 23, 30) / 1000, "Asia/Tokyo")).toMatch(/2027/);
  });
  it("say how long ago and how long, in words", () => {
    expect(ago(180)).toBe("3 minutes ago");
    expect(length(300)).toBe("5 minutes");
  });
});
