/** The agent as Nostr knows it, on the app icon's night sky. */

import { useState } from "react";
import { BadgeCheck, CircleAlert, Copy, MapPin, Pencil } from "lucide-react";
import { NpubField, useTimezone } from "@tollbooth-dpyc/web/react";
import icon from "../assets/icon-320.png";
import AgentMap from "./AgentMap.tsx";
import type { AgentLocation } from "../lib/mcp.ts";
import type { AgentProfile } from "../lib/nostr.ts";
import { when } from "../lib/time.ts";
import { useT } from "../i18n/index.ts";

export default function AgentCard({
  npub,
  profile,
  nip05Ok,
  location,
  onChoose,
}: {
  npub: string;
  profile: AgentProfile | null;
  /** Whether the NIP-05's domain names this key; null until checked. */
  nip05Ok: boolean | null;
  /** Where the agent runs; only a signed-in owner or reader of its home has one. */
  location?: AgentLocation | null;
  onChoose?: (npub: string) => void;
}) {
  const t = useT();
  const [, zone] = useTimezone();
  const [editing, setEditing] = useState(false);
  const [copied, setCopied] = useState(false);
  const nip05 = profile?.nip05 ?? "";
  const domain = nip05.split("@")[1] ?? nip05;
  const copy = () => {
    void navigator.clipboard?.writeText(npub).then(() => setCopied(true));
  };
  return (
    <section className="card sky flex items-center gap-4 p-4 sm:p-5">
      <img src={icon} alt="" width={96} height={96} className="h-20 w-20 shrink-0 rounded-2xl shadow-lg sm:h-24 sm:w-24" />
      <div className="grid min-w-0 gap-1">
        <h1 className="truncate text-2xl font-semibold">{profile?.name || t("status.unnamed")}</h1>
        {nip05 ? (
          <p className="flex min-w-0 items-center gap-1.5 text-sm">
            <span className="truncate font-medium">{nip05}</span>
            {nip05Ok === true && (
              <span className="inline-flex items-center gap-1 text-[#4ade80]" title={t("status.nip05Verified", { domain })}>
                <BadgeCheck size={16} aria-label={t("status.nip05Verified", { domain })} />
              </span>
            )}
            {nip05Ok === false && (
              <span className="inline-flex items-center gap-1 text-[#f2b33d]">
                <CircleAlert size={16} aria-hidden />
                <span className="text-xs">{t("status.nip05Unverified", { domain })}</span>
              </span>
            )}
          </p>
        ) : (
          <p className="muted text-sm">{t("status.noNip05")}</p>
        )}
        <p className="flex items-center gap-2 text-xs">
          <code className="muted truncate">{npub.slice(0, 16)}…{npub.slice(-6)}</code>
          <button type="button" onClick={copy} className="muted inline-flex items-center gap-1 hover:text-white" aria-label={t("status.copy")}>
            <Copy size={13} aria-hidden />
            {copied ? t("status.copied") : t("status.copy")}
          </button>
          {onChoose && (
            <button type="button" onClick={() => setEditing((e) => !e)} className="muted inline-flex items-center gap-1 hover:text-white">
              <Pencil size={13} aria-hidden />
              {t("status.change")}
            </button>
          )}
        </p>
        {location && (
          <div className="mt-1 grid gap-1.5">
            <p className="flex items-center gap-1.5 text-sm">
              <MapPin size={15} aria-hidden />
              <span className="font-medium">{location.place ?? `${location.lat}, ${location.lon}`}</span>
            </p>
            <p className="muted text-xs">
              {location.precision === "city" && `${t("status.locationApprox")} · `}
              {t("status.locationAsOf", { when: when(location.at, zone) })}
            </p>
            <AgentMap location={location} label={t("status.locationMap")} />
          </div>
        )}
        {editing && onChoose && (
          <div className="mt-1 max-w-md rounded-xl bg-[var(--tb-surface)] p-2 text-[var(--tb-ink)]">
            <NpubField
              value=""
              label={t("status.changeLabel")}
              placeholder="name@domain"
              onChange={(next) => {
                onChoose(next);
                setEditing(false);
              }}
            />
          </div>
        )}
      </div>
    </section>
  );
}
