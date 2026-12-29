import { describe, expect, it } from "vitest";
import { DEFAULT_GAP_SECONDS, pulse, rhythm, span } from "./liveness.ts";

describe("pulse", () => {
  const now = 1_000_000;
  it("is silent with no snapshot", () => expect(pulse(now, undefined, 300)).toBe("silent"));
  it("is live within two intervals and a minute's grace", () => {
    expect(pulse(now, now - 660, 300)).toBe("live");
    expect(pulse(now, now - 661, 300)).toBe("late");
  });
  it("is late within six intervals, then silent", () => {
    expect(pulse(now, now - 1800, 300)).toBe("late");
    expect(pulse(now, now - 1801, 300)).toBe("silent");
  });
  it("assumes the app's default interval until one is known", () => {
    expect(pulse(now, now - 2 * DEFAULT_GAP_SECONDS - 60, null)).toBe("live");
    expect(pulse(now, now - 2 * DEFAULT_GAP_SECONDS - 61, 0)).toBe("late");
  });
  it("follows a longer interval the owner chose", () => expect(pulse(now, now - 3000, 1800)).toBe("live"));
});

describe("rhythm", () => {
  const now = 1_000_000;
  it("counts snapshots per bucket, oldest bucket first", () => {
    const counts = rhythm([now - 10, now - 20, now - 7300, now - 120 * 3600 + 1], now, 120, 60);
    expect(counts).toHaveLength(60);
    expect(counts[59]).toBe(2);
    expect(counts[58]).toBe(1);
    expect(counts[0]).toBe(1);
    expect(counts.reduce((a, b) => a + b)).toBe(4);
  });
  it("leaves out times outside the window or in the future", () => {
    expect(rhythm([now + 5, now - 120 * 3600], now, 120, 60).every((c) => c === 0)).toBe(true);
  });
});

describe("span", () => {
  it("picks the largest unit", () => {
    expect(span(42)).toEqual({ value: 42, unit: "second" });
    expect(span(90)).toEqual({ value: 1.5, unit: "minute" });
    expect(span(300)).toEqual({ value: 5, unit: "minute" });
    expect(span(7200)).toEqual({ value: 2, unit: "hour" });
    expect(span(5 * 86400)).toEqual({ value: 5, unit: "day" });
  });
  it("never goes negative", () => expect(span(-5)).toEqual({ value: 0, unit: "second" }));
});
