/** A button for a metered read that says what it costs before it is pressed. */

import { useEffect, useState, type ReactNode } from "react";
import { InfoTip } from "@tollbooth-dpyc/web/react";
import { priceOf, type PaidTool } from "../lib/mcp.ts";
import { useT } from "../i18n/index.ts";

export default function PaidAction({
  tool,
  label,
  tip,
  icon,
  busy,
  primary,
  onRun,
}: {
  tool: PaidTool;
  label: string;
  tip: string;
  icon: ReactNode;
  busy: boolean;
  primary?: boolean;
  onRun: () => void;
}) {
  const t = useT();
  const [sats, setSats] = useState<number | null>(null);
  useEffect(() => {
    let live = true;
    void priceOf(tool).then((p) => live && setSats(p));
    return () => {
      live = false;
    };
  }, [tool]);
  return (
    <span className="inline-flex items-center gap-1">
      <button type="button" className={primary ? "chip chip-accent" : "chip"} disabled={busy} onClick={onRun}>
        {icon}
        {label}
        {sats !== null && <span className="opacity-80">· {t("price.sats", { sats })}</span>}
      </button>
      <InfoTip text={tip} />
    </span>
  );
}
