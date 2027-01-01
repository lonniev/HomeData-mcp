/**
 * The agent's relays: ticked when one returned the newest snapshot, dashed when
 * it answered without it, crossed only when it refused or did not answer.
 */

import { Check, Minus, X } from "lucide-react";
import { useT } from "../i18n/index.ts";
import type { RelayAnswer } from "../lib/mcp.ts";

interface Props {
  relays: string[];
  holding: string[];
  answers?: Record<string, RelayAnswer>;
}

export default function RelayChips({ relays, holding, answers = {} }: Props) {
  const t = useT();
  return (
    <ul className="flex flex-wrap gap-2">
      {relays.map((url) => {
        const answer = answers[url];
        const holds = holding.includes(url);
        const failed = !holds && (answer?.state === "refused" || answer?.state === "unreachable");
        const said = holds
          ? t("status.holdsNewest")
          : t(!failed ? "status.missingNewest" : answer.state === "refused" ? "status.relayRefused" : "status.relaySilent");
        const Icon = holds ? Check : failed ? X : Minus;
        return (
          <li
            key={url}
            className={`chip ${holds ? "border-[var(--tb-ok)]" : "opacity-80"}`}
            title={answer?.reason ? `${said}: ${answer.reason}` : said}
          >
            <Icon size={16} className={holds ? "text-[var(--tb-ok)]" : failed ? "text-[var(--hd-roof)]" : "muted"} aria-hidden />
            <span className="grid">
              <span className="font-mono text-xs">{url.replace(/^wss?:\/\//, "")}</span>
              <span className={holds ? "sr-only" : "muted text-xs"}>{said}</span>
            </span>
          </li>
        );
      })}
    </ul>
  );
}
