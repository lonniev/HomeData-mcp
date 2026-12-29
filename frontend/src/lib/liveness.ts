/** Whether an agent is alive, from when it last published. Pure. */

/** The app's default publish interval, assumed until two snapshots say otherwise. */
export const DEFAULT_GAP_SECONDS = 300;

export type Pulse = "live" | "late" | "silent";

/**
 * Green while the newest snapshot is within two intervals (and a minute's
 * grace for a slow relay), amber within six, red beyond that or with none.
 */
export function pulse(nowSec: number, newestSec: number | undefined, gapSec?: number | null): Pulse {
  if (newestSec === undefined) return "silent";
  const gap = gapSec && gapSec > 0 ? gapSec : DEFAULT_GAP_SECONDS;
  const age = nowSec - newestSec;
  if (age <= 2 * gap + 60) return "live";
  if (age <= 6 * gap) return "late";
  return "silent";
}

/**
 * Snapshots per bucket across the last `hours`, oldest bucket first: the
 * publish rhythm a strip of bars draws.
 */
export function rhythm(times: number[], nowSec: number, hours = 120, buckets = 60): number[] {
  const span = hours * 3600;
  const width = span / buckets;
  const counts = new Array<number>(buckets).fill(0);
  for (const t of times) {
    const age = nowSec - t;
    if (age < 0 || age >= span) continue;
    counts[buckets - 1 - Math.floor(age / width)] += 1;
  }
  return counts;
}

export type Span = { value: number; unit: "second" | "minute" | "hour" | "day" };

/** A length of time in the largest whole-ish unit: 90 → 1.5 minutes, 7200 → 2 hours. */
export function span(seconds: number): Span {
  const s = Math.max(0, seconds);
  const round = (v: number) => (v >= 10 ? Math.round(v) : Math.round(v * 10) / 10);
  if (s < 60) return { value: Math.round(s), unit: "second" };
  if (s < 3600) return { value: round(s / 60), unit: "minute" };
  if (s < 86400) return { value: round(s / 3600), unit: "hour" };
  return { value: round(s / 86400), unit: "day" };
}
