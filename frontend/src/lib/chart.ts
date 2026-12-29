/** A small line chart's geometry. Pure. */

/**
 * The SVG path, in a `width`×`height` box, of points (`[epoch, value]`, oldest first) across `[from, to]`. A reading that
 * is only ever 0 or 1 (a door, motion) is drawn in steps; others as a line.
 */
export function spark(points: [number, number][], from: number, to: number, width: number, height: number): string | null {
  if (points.length === 0 || to <= from) return null;
  const values = points.map(([, v]) => v);
  const min = Math.min(...values);
  const max = Math.max(...values);
  const pad = 2;
  const x = (t: number) => pad + ((t - from) / (to - from)) * (width - 2 * pad);
  const y = (v: number) => (max === min ? height / 2 : pad + (1 - (v - min) / (max - min)) * (height - 2 * pad));
  const stepped = values.every((v) => v === 0 || v === 1);
  const r = (n: number) => Math.round(n * 10) / 10;
  let d = `M${r(x(points[0][0]))},${r(y(points[0][1]))}`;
  for (const [t, v] of points.slice(1)) {
    d += stepped ? `H${r(x(t))}V${r(y(v))}` : `L${r(x(t))},${r(y(v))}`;
  }
  return d;
}
