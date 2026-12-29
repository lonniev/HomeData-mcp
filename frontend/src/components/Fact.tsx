/** One figure on a page: a small label with its (i), the figure, and a line under it. */

import type { ReactNode } from "react";
import { InfoTip } from "@tollbooth-dpyc/web/react";

export default function Fact({ label, tip, value, sub }: { label: string; tip: string; value: ReactNode; sub?: ReactNode }) {
  return (
    <section className="card grid content-start gap-1 p-4">
      <span className="label">
        {label}
        <InfoTip text={tip} />
      </span>
      <span className="text-xl font-semibold leading-tight">{value}</span>
      {sub && <span className="muted text-xs">{sub}</span>}
    </section>
  );
}
