import { describe, expect, it } from "vitest";
import { spark } from "./chart.ts";

describe("spark", () => {
  it("draws nothing without points or time", () => {
    expect(spark([], 0, 10, 100, 40)).toBeNull();
    expect(spark([[5, 1]], 10, 10, 100, 40)).toBeNull();
  });
  it("draws a line across the box, high values high", () => {
    expect(spark([[0, 10], [10, 20]], 0, 10, 104, 44)).toBe("M2,42L102,2");
  });
  it("draws a two-state reading in steps", () => {
    expect(spark([[0, 0], [5, 1], [10, 0]], 0, 10, 104, 44)).toBe("M2,42H52V2H102V42");
  });
  it("draws a flat series through the middle", () => {
    expect(spark([[0, 3.5], [10, 3.5]], 0, 10, 104, 44)).toBe("M2,22L102,22");
  });
});
