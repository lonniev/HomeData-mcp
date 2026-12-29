/** Times as the viewer reads them: their zone, their language, always the year. */

import { formatDateTime, languageLocale } from "@tollbooth-dpyc/web";
import { span } from "./liveness.ts";

const WHEN: Intl.DateTimeFormatOptions = {
  year: "numeric",
  month: "short",
  day: "numeric",
  hour: "numeric",
  minute: "2-digit",
  timeZoneName: "short",
};

/** "Dec 29, 2026, 9:15 AM EST" in the viewer's zone. */
export function when(at: string | number, zone: string): string {
  const iso = typeof at === "number" ? new Date(at * 1000).toISOString() : at;
  return formatDateTime(iso, zone, WHEN);
}

/** "Dec 29, 2026" in the viewer's zone. */
export function day(at: number, zone: string): string {
  return formatDateTime(new Date(at * 1000).toISOString(), zone, { year: "numeric", month: "short", day: "numeric" });
}

/** "3 minutes ago", in the viewer's language. */
export function ago(seconds: number): string {
  const { value, unit } = span(seconds);
  return new Intl.RelativeTimeFormat(languageLocale(), { numeric: "auto" }).format(-value, unit);
}

/** "5 minutes", in the viewer's language. */
export function length(seconds: number): string {
  const { value, unit } = span(seconds);
  return new Intl.NumberFormat(languageLocale(), { style: "unit", unit, unitDisplay: "long" }).format(value);
}
