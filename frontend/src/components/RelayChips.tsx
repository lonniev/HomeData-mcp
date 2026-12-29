/** The agent's relays, each ticked when it returned the newest snapshot. */

import { Check, X } from "lucide-react";
import { useT } from "../i18n/index.ts";

export default function RelayChips({ relays, holding }: { relays: string[]; holding: string[] }) {
  const t = useT();
  return (
    <ul className="flex flex-wrap gap-2">
      {relays.map((url) => {
        const holds = holding.includes(url);
        return (
          <li
            key={url}
            className={`chip ${holds ? "border-[var(--tb-ok)]" : "opacity-80"}`}
            title={holds ? t("status.holdsNewest") : t("status.missingNewest")}
          >
            {holds ? (
              <Check size={16} className="text-[var(--tb-ok)]" aria-label={t("status.holdsNewest")} />
            ) : (
              <X size={16} className="text-[var(--hd-roof)]" aria-label={t("status.missingNewest")} />
            )}
            <span className="font-mono text-xs">{url.replace(/^wss?:\/\//, "")}</span>
          </li>
        );
      })}
    </ul>
  );
}
