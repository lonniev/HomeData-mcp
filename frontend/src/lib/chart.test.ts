import { describe, expect, it } from "vitest";
import { spark } from "./chart.ts";

describe("spark", () => {
  it("draws nothing without points or time", () => {
    expect(spark([], 0, 10, 100, 40)).toBeNull();
    expect(spark([[5, 1]], 10, 10, 100, 40)).toBeNull();
  });
  it("holds each value until the next, high values high", () => {
    expect(spark([[0, 10], [5, 20], [10, 10]], 0, 10, 104, 44)).toBe("M2,42H52V2H102V42H102");
  });
  it("holds the last value to the end of the window", () => {
    expect(spark([[0, 10], [5, 20]], 0, 10, 104, 44)).toBe("M2,42H52V2H102");
  });
  it("draws a flat series through the middle", () => {
    expect(spark([[0, 3.5]], 0, 10, 104, 44)).toBe("M2,22H102");
  });
});
