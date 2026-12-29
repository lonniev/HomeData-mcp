import { describe, expect, it } from "vitest";
import { byRoom, defaultTempUnit, kindOf, lead, shortType, shown } from "./home.ts";
import type { Device, Reading } from "./mcp.ts";

const hap = (short: string) => `${short.padStart(8, "0")}-0000-1000-8000-0026BB765291`;
const reading = (short: string, value: unknown, unit: string | null = null): Reading => ({
  service: "s",
  characteristic_type: hap(short),
  name: short,
  value,
  unit,
  observed_at: "2026-12-29T14:15:00Z",
});
const device = (accessory: string, room: string, readings: Reading[] = []): Device => ({
  device_id: accessory,
  accessory,
  room,
  reachable: true,
  battery: null,
  readings,
});

describe("HAP types", () => {
  it("shorten Apple's UUIDs and keep others", () => {
    expect(shortType("00000011-0000-1000-8000-0026BB765291")).toBe("11");
    expect(shortType("0000006a-0000-1000-8000-0026bb765291")).toBe("6A");
    expect(shortType("E863F10D-079E-48FF-8F27-9C2605A29F52")).toBe("E863F10D-079E-48FF-8F27-9C2605A29F52");
  });
  it("name the kinds a tile words", () => {
    expect(kindOf(reading("11", 1))).toBe("temperature");
    expect(kindOf(reading("6A", 1))).toBe("contact");
    expect(kindOf(reading("ABC", 1))).toBe("other");
  });
});

describe("rooms", () => {
  it("group devices, rooms and devices in name order", () => {
    const rooms = byRoom([device("Z", "Barn"), device("B", "Attic"), device("A", "Barn")]);
    expect(rooms.map((r) => [r.room, r.devices.map((d) => d.accessory)])).toEqual([
      ["Attic", ["B"]],
      ["Barn", ["A", "Z"]],
    ]);
  });
  it("lead with temperature before humidity, whatever the order", () => {
    const humid = reading("10", 41, "%");
    const temp = reading("11", 18.4, "°C");
    expect(lead(device("x", "r", [humid, temp]))).toEqual({ first: temp, rest: [humid] });
    expect(lead(device("x", "r", []))).toEqual({ first: undefined, rest: [] });
  });
});

describe("shown", () => {
  it("converts HomeKit's Celsius when Fahrenheit is chosen", () => {
    expect(shown(reading("11", 18.4, "°C"), "C", "en-US")).toEqual({ value: "18.4", unit: "°C" });
    expect(shown(reading("11", 18.4, "°C"), "F", "en-US")).toEqual({ value: "65.1", unit: "°F" });
  });
  it("words contact as HAP does: 0 closed, 1 open", () => {
    expect(shown(reading("6A", 0), "F", "en")).toEqual({ state: "closed" });
    expect(shown(reading("6A", 1), "F", "en")).toEqual({ state: "open" });
    expect(shown(reading("22", true), "F", "en")).toEqual({ state: "motion" });
    expect(shown(reading("95", 1), "F", "en")).toEqual({ state: "excellent" });
    expect(shown(reading("95", 0), "F", "en")).toEqual({ value: "0", unit: "" });
  });
  it("shows any other reading as its value and unit", () => {
    expect(shown(reading("10", 41, "%"), "F", "en")).toEqual({ value: "41", unit: "%" });
    expect(shown(reading("ABC", "eco"), "F", "en")).toEqual({ value: "eco", unit: "" });
  });
  it("defaults to Fahrenheit only where it is read", () => {
    expect(defaultTempUnit("en-US")).toBe("F");
    expect(defaultTempUnit("en-GB")).toBe("C");
    expect(defaultTempUnit("fr")).toBe("C");
  });
});
