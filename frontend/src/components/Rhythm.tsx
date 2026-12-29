/** Five days of publishing as a strip of bars: one per two hours, gaps in red. */

import { useTimezone } from "@tollbooth-dpyc/web/react";
import { rhythm } from "../lib/liveness.ts";
import { day } from "../lib/time.ts";

const HOURS = 120;
const BARS = 60;

export default function Rhythm({ times, now, label }: { times: number[]; now: number; label: string }) {
  const [, zone] = useTimezone();
  const counts = rhythm(times, now, HOURS, BARS);
  const top = Math.max(1, ...counts);
  // Bars before the first snapshot are not gaps: the agent had not started.
  const first = counts.findIndex((c) => c > 0);
  return (
    <figure className="grid gap-1">
      <div className="flex h-16 items-end gap-[2px]" role="img" aria-label={label}>
        {counts.map((c, i) => (
          <span
            key={i}
            className="flex-1 rounded-t-sm"
            style={{
              height: c ? `${20 + (80 * c) / top}%` : "12%",
              background: c ? "var(--hd-gold)" : first >= 0 && i > first ? "var(--hd-roof)" : "var(--tb-line)",
              opacity: c ? 1 : 0.6,
            }}
          />
        ))}
      </div>
      <figcaption className="muted flex justify-between text-[11px]">
        <span>{day(now - HOURS * 3600, zone)}</span>
        <span>{day(now, zone)}</span>
      </figcaption>
    </figure>
  );
}
