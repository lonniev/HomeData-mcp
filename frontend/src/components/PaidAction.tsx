/** A button for a metered read, with its (i) info-tip. Prices stay off the button. */

import { type ReactNode } from "react";
import { InfoTip } from "@tollbooth-dpyc/web/react";

export default function PaidAction({
  label,
  tip,
  icon,
  busy,
  primary,
  onRun,
}: {
  label: string;
  tip: string;
  icon: ReactNode;
  busy: boolean;
  primary?: boolean;
  onRun: () => void;
}) {
  return (
    <span className="inline-flex items-center gap-1">
      <button type="button" className={primary ? "chip chip-accent" : "chip"} disabled={busy} onClick={onRun}>
        {icon}
        {label}
      </button>
      <InfoTip text={tip} />
    </span>
  );
}
