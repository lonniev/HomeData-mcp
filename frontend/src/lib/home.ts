/**
 * A snapshot as the Home app lays it out: rooms, devices, and the reading each
 * tile leads with. HomeKit names characteristics by HAP UUID; the few kinds a
 * tile words specially are listed here, and every other reading still shows
 * its value and unit. Pure.
 */

import type { Device, Reading } from "./mcp.ts";

export type Kind =
  | "temperature" | "humidity" | "contact" | "motion" | "occupancy" | "light"
  | "co2" | "airQuality" | "leak" | "smoke" | "power" | "other";

/** Short HAP characteristic ids (the leading hex of the Apple-base UUID). */
const KINDS: Record<string, Kind> = {
  "11": "temperature",
  "10": "humidity",
  "6A": "contact",
  "22": "motion",
  "71": "occupancy",
  "6B": "light",
  "93": "co2",
  "95": "airQuality",
  "70": "leak",
  "76": "smoke",
  "25": "power",
};

/** Which reading a tile leads with, first match wins. */
const LEAD: Kind[] = ["temperature", "contact", "motion", "occupancy", "leak", "smoke", "humidity", "co2", "airQuality", "light", "power"];

const APPLE_BASE = "-0000-1000-8000-0026BB765291";

/** "00000011-0000-1000-8000-0026BB765291" → "11"; anything else as it is, upper case. */
export function shortType(uuid: string): string {
  const u = uuid.toUpperCase();
  return u.endsWith(APPLE_BASE) ? u.slice(0, 8).replace(/^0+(?=.)/, "") : u;
}

export function kindOf(reading: Pick<Reading, "characteristic_type">): Kind {
  return KINDS[shortType(reading.characteristic_type)] ?? "other";
}

export interface Room {
  room: string;
  devices: Device[];
}

/** Devices grouped by room, rooms and devices in name order. */
export function byRoom(devices: Device[]): Room[] {
  const rooms = new Map<string, Device[]>();
  for (const d of devices) rooms.set(d.room, [...(rooms.get(d.room) ?? []), d]);
  const order = (a: string, b: string) => a.localeCompare(b);
  return [...rooms.entries()]
    .sort(([a], [b]) => order(a, b))
    .map(([room, list]) => ({ room, devices: list.sort((a, b) => order(a.accessory, b.accessory)) }));
}

/** The reading a tile leads with, and the rest. */
export function lead(device: Device): { first?: Reading; rest: Reading[] } {
  for (const kind of LEAD) {
    const first = device.readings.find((r) => kindOf(r) === kind);
    if (first) return { first, rest: device.readings.filter((r) => r !== first) };
  }
  return { first: device.readings[0], rest: device.readings.slice(1) };
}

export type TempUnit = "C" | "F";

/** A state a tile words (translated by the page), or a value and its unit. */
export type Shown = { state: StateWord } | { value: string; unit: string };

export type StateWord =
  | "open" | "closed" | "motion" | "still" | "occupied" | "vacant" | "leak" | "dry" | "smoke" | "clear" | "on" | "off"
  | AirQuality;

/** HAP air quality, 1 to 5 (0 is "unknown", shown as a number). */
const AIR = ["excellent", "good", "fair", "inferior", "poor"] as const;
type AirQuality = (typeof AIR)[number];

const truthy = (v: unknown) => v === true || v === 1;

function number(v: number, digits: number, locale: string): string {
  return new Intl.NumberFormat(locale, { maximumFractionDigits: digits }).format(v);
}

/** What a tile shows for one reading. HomeKit reports temperature in °C. */
export function shown(reading: Pick<Reading, "characteristic_type" | "value" | "unit">, temp: TempUnit, locale: string): Shown {
  const v = reading.value;
  switch (kindOf(reading)) {
    // HAP contact state: 0 = contact detected (closed), 1 = not detected (open).
    case "contact":
      return { state: truthy(v) ? "open" : "closed" };
    case "motion":
      return { state: truthy(v) ? "motion" : "still" };
    case "occupancy":
      return { state: truthy(v) ? "occupied" : "vacant" };
    case "leak":
      return { state: truthy(v) ? "leak" : "dry" };
    case "smoke":
      return { state: truthy(v) ? "smoke" : "clear" };
    case "power":
      return { state: truthy(v) ? "on" : "off" };
    case "airQuality":
      if (typeof v === "number" && AIR[v - 1]) return { state: AIR[v - 1] };
      break;
    case "temperature":
      if (typeof v === "number") {
        return temp === "F" ? { value: number(v * 1.8 + 32, 1, locale), unit: "°F" } : { value: number(v, 1, locale), unit: "°C" };
      }
  }
  if (typeof v === "number") return { value: number(v, 1, locale), unit: reading.unit ?? "" };
  if (typeof v === "boolean") return { state: v ? "on" : "off" };
  return { value: String(v ?? "—"), unit: reading.unit ?? "" };
}

/** °F where people read Fahrenheit, else °C. */
export function defaultTempUnit(locale: string): TempUnit {
  return /-(US|LR|MM|BS|BZ|KY|PW)$/i.test(locale) ? "F" : "C";
}

const UNIT_KEY = "homedata.temp";

/** The unit this browser chose, else the one its language reads. */
export function storedTempUnit(locale: string): TempUnit {
  const saved = globalThis.localStorage?.getItem(UNIT_KEY);
  return saved === "C" || saved === "F" ? saved : defaultTempUnit(locale);
}

export function saveTempUnit(unit: TempUnit): void {
  globalThis.localStorage?.setItem(UNIT_KEY, unit);
}
