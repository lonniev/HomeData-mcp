/**
 * Status: free and public. Is the agent publishing, how often, and where?
 * One status call and one relay read per view, and again on Refresh; nothing
 * polls in the background. Signed-in owners see the selected home; a visitor
 * names an agent to look up. Nothing is assumed.
 */

import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ChartLine, House } from "lucide-react";
import { nip05Names } from "@tollbooth-dpyc/web";
import { InfoTip, NpubField, RefreshButton, useAppShell, useTimezone } from "@tollbooth-dpyc/web/react";
import AgentCard from "../components/AgentCard.tsx";
import EmptyHomes from "../components/EmptyHomes.tsx";
import Fact from "../components/Fact.tsx";
import LoadingQuotes from "../components/LoadingQuotes.tsx";
import ReadError from "../components/ReadError.tsx";
import RelayChips from "../components/RelayChips.tsx";
import Rhythm from "../components/Rhythm.tsx";
import { useLookupAgent } from "../lib/agent.ts";
import { useHomes } from "../lib/homes.ts";
import { pulse } from "../lib/liveness.ts";
import { agentStatus, type AgentStatus } from "../lib/mcp.ts";
import { readAgentPublic, type AgentPublic } from "../lib/nostr.ts";
import { ago, length, when } from "../lib/time.ts";
import { useT } from "../i18n/index.ts";

interface Seen {
  status: AgentStatus | null;
  error: string | null;
  pub: AgentPublic | null;
  nip05Ok: boolean | null;
  /** Epoch seconds when this was read: "now" for ages, so they hold still until Refresh. */
  at: number;
}

export default function Status() {
  const t = useT();
  const [, zone] = useTimezone();
  const { session } = useAppShell();
  const { selected, loading: homesLoading } = useHomes();
  const [lookup, chooseLookup] = useLookupAgent();
  const agent = session.signedIn ? (selected?.agent_npub ?? "") : lookup;
  const [seen, setSeen] = useState<Seen | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    if (!agent) {
      setSeen(null);
      return;
    }
    setBusy(true);
    const [status, pub] = await Promise.allSettled([agentStatus(agent), readAgentPublic(agent)]);
    const shown = pub.status === "fulfilled" ? pub.value : null;
    const nip05 = shown?.profile?.nip05;
    setSeen({
      status: status.status === "fulfilled" ? status.value : null,
      error: status.status === "rejected" ? t("status.error") : null,
      pub: shown,
      nip05Ok: nip05 ? await nip05Names(nip05, agent).catch(() => false) : null,
      at: Math.floor(Date.now() / 1000),
    });
    setBusy(false);
  }, [agent, t]);

  useEffect(() => {
    void load();
  }, [load]);

  const status = seen?.status;
  const newest = status?.times[0];
  const state = seen ? pulse(seen.at, newest, status?.typical_gap_seconds) : null;
  const relays = status?.relays.length ? status.relays : (seen?.pub?.relays ?? []);
  const gap = status?.typical_gap_seconds;

  if (session.signedIn && homesLoading && !selected) {
    return (
      <div className="page">
        <LoadingQuotes heading={t("homes.loading")} />
      </div>
    );
  }
  if (session.signedIn && !agent) return <EmptyHomes />;

  if (!agent) {
    return (
      <div className="page grid max-w-2xl gap-4">
        <h1 className="text-2xl font-semibold">{t("nav.status")}</h1>
        <p className="text-sm">{t("status.welcome")}</p>
        <div className="card p-4">
          <NpubField value="" label={t("status.changeLabel")} placeholder="name@domain" onChange={chooseLookup} />
        </div>
        <Link to="/signin" className="chip chip-accent w-fit">
          {t("nav.signIn")}
        </Link>
      </div>
    );
  }

  if (!seen) {
    return (
      <div className="page">
        <LoadingQuotes heading={t("status.loading")} />
      </div>
    );
  }

  return (
    <div className="page grid gap-3">
      <div className="grid gap-3 lg:grid-cols-[1fr_auto]">
        <AgentCard
          npub={agent}
          profile={seen?.pub?.profile ?? null}
          nip05Ok={seen?.nip05Ok ?? null}
          location={session.signedIn ? selected?.agent_location : null}
          onChoose={session.signedIn ? undefined : chooseLookup}
        />
        <section className="card flex items-center gap-4 p-4 sm:p-5" aria-live="polite">
          <span className={`pulse ${state ? `pulse-${state}` : "muted"}`} aria-hidden />
          <div className="grid gap-0.5">
            <span className="label">
              {t("status.health")}
              <InfoTip text={t("status.pulseTip")} />
            </span>
            <span className="text-2xl font-semibold">{state ? t(`pulse.${state}`) : t("app.loading")}</span>
            <span className="muted text-sm">{seen ? (newest !== undefined ? ago(seen.at - newest) : t("status.none")) : " "}</span>
          </div>
          <div className="ml-auto self-start">
            <RefreshButton onRefresh={load} busy={busy} label={t("status.refresh")} classNames={{ root: "chip" }} />
          </div>
        </section>
      </div>

      {seen?.error && <ReadError title={seen.error} />}
      {status && status.relays.length === 0 && <p className="card p-3 text-sm">{t("status.noRelays")}</p>}

      <div className="grid gap-3 sm:grid-cols-3">
        <Fact
          label={t("status.last")}
          tip={t("status.lastTip")}
          value={newest !== undefined ? when(newest, zone) : "—"}
          sub={seen && newest !== undefined ? ago(seen.at - newest) : undefined}
        />
        <Fact
          label={t("status.interval")}
          tip={t("status.intervalTip")}
          value={gap ? t("status.every", { span: length(gap) }) : t("status.intervalUnknown")}
        />
        <Fact
          label={t("status.held")}
          tip={t("status.heldTip")}
          value={status ? status.snapshots.toLocaleString() : "—"}
          sub={status?.oldest_at && status.newest_at ? t("status.since", { when: when(status.oldest_at, zone) }) : undefined}
        />
      </div>

      <div className="grid gap-3 lg:grid-cols-2">
        <section className="card grid content-start gap-3 p-4">
          <span className="label">
            {t("status.relays")}
            <InfoTip text={t("status.relaysTip")} />
          </span>
          {relays.length ? <RelayChips relays={relays} holding={status?.newest_on ?? []} answers={status?.relay_answers} /> : <span className="muted text-sm">—</span>}
        </section>
        <section className="card grid content-start gap-3 p-4">
          <span className="label">
            {t("status.rhythm")}
            <InfoTip text={t("status.rhythmTip")} />
          </span>
          {seen && <Rhythm times={status?.times ?? []} now={seen.at} label={t("status.rhythmTip")} />}
        </section>
      </div>

      <nav className="flex flex-wrap gap-2" aria-label={t("status.owners")}>
        <span className="label mr-1">{t("status.owners")}</span>
        <Link to="/home" className="chip">
          <House size={16} aria-hidden />
          {t("nav.home")}
        </Link>
        <Link to="/history" className="chip">
          <ChartLine size={16} aria-hidden />
          {t("nav.history")}
        </Link>
        {!session.signedIn && (
          <Link to="/signin" className="chip chip-accent">
            {t("nav.signIn")}
          </Link>
        )}
      </nav>
    </div>
  );
}
