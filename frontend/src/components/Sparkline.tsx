/** One series as a small line across the window. */

import { spark } from "../lib/chart.ts";

const W = 240;
const H = 40;

export default function Sparkline({ points, from, to, label }: { points: [number, number][]; from: number; to: number; label: string }) {
  const d = spark(points, from, to, W, H);
  if (!d) return null;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="h-10 w-full" preserveAspectRatio="none" role="img" aria-label={label}>
      <path d={d} fill="none" stroke="var(--hd-gold)" strokeWidth={1.75} vectorEffect="non-scaling-stroke" strokeLinejoin="round" />
    </svg>
  );
}
