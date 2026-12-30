/**
 * Home: the rooms and devices of the newest snapshot, laid out like Apple's
 * Home app. Owners only. Nothing is read until the owner picks a priced read.
 */

import { useEffect, useState } from "react";
import { RefreshCw, Zap } from "lucide-react";
import { useTimezone } from "@tollbooth-dpyc/web/react";
import DeviceTile from "../components/DeviceTile.tsx";
import LoadingQuotes from "../components/LoadingQuotes.tsx";
import PaidAction from "../components/PaidAction.tsx";
import EmptyHomes from "../components/EmptyHomes.tsx";
import ReadError from "../components/ReadError.tsx";
import { useHomes } from "../lib/homes.ts";
import { byRoom, saveTempUnit, storedTempUnit, type TempUnit } from "../lib/home.ts";
import { errorCode, latestSnapshot, liveSnapshot, type Snapshot } from "../lib/mcp.ts";
import { when } from "../lib/time.ts";
import { useT } from "../i18n/index.ts";

/** The last snapshot read this visit, so leaving the page and coming back costs nothing. */
let kept: { agent: string; snap: Snapshot } | null = null;

/** Drop the visit's kept snapshot so one test cannot leak into the next. */
export function forgetHomeSnapshot() {
  kept = null;
}

export default function Home() {
  const t = useT();
  const [, zone] = useTimezone();
  const { selected, loading: homesLoading } = useHomes();
  const agent = selected ? (selected.key || selected.home_id || selected.agent_npub) : "";
  const [snap, setSnap] = useState<Snapshot | null>(kept?.agent === agent ? kept.snap : null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<{ title: string; hint?: string } | null>(null);
  const [temp, setTemp] = useState<TempUnit>(() => storedTempUnit(navigator.language));

  useEffect(() => {
    setSnap(kept?.agent === agent ? kept.snap : null);
    setError(null);
  }, [agent]);

  if (homesLoading && !selected) {
    return (
      <div className="page">
        <LoadingQuotes heading={t("homes.loading")} />
      </div>
    );
  }
  if (!agent) return <EmptyHomes />;

  const read = (how: typeof latestSnapshot) => async () => {
    setBusy(true);
    setError(null);
    try {
      const next = await how(selected!);
      kept = { agent, snap: next };
      setSnap(next);
    } catch (e) {
      setError(
        errorCode(e) === "app_timeout"
          ? { title: t("home.appTimeout"), hint: t("home.appTimeoutHint") }
          : { title: t("home.readFailed") },
      );
    } finally {
      setBusy(false);
    }
  };
  const pickUnit = (u: TempUnit) => {
    saveTempUnit(u);
    setTemp(u);
  };

  return (
    <div className="page grid grid-cols-1 gap-4">
      <header className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <div className="mr-auto min-w-0">
          <h1 className="truncate text-2xl font-semibold">{snap?.home || t("nav.home")}</h1>
          {snap && (
            <p className="muted text-sm">
              {t("home.takenAt", { when: when(snap.taken_at, zone) })} · {t("home.deviceCount", { count: snap.devices.length })}
            </p>
          )}
        </div>
        <PaidAction tool="latest_snapshot" label={t("home.latest")} tip={t("home.latestTip")} icon={<RefreshCw size={16} aria-hidden />} busy={busy} primary onRun={read(latestSnapshot)} />
        <PaidAction tool="live_snapshot" label={t("home.live")} tip={t("home.liveTip")} icon={<Zap size={16} aria-hidden />} busy={busy} onRun={read(liveSnapshot)} />
        <span className="inline-flex rounded-full border border-[var(--tb-line)] p-0.5" role="group" aria-label={t("home.units")}>
          {(["F", "C"] as const).map((u) => (
            <button key={u} type="button" onClick={() => pickUnit(u)} aria-pressed={temp === u} className={`rounded-full px-3 py-1 text-sm ${temp === u ? "bg-[var(--tb-accent)] text-[var(--tb-on-accent)]" : ""}`}>
              °{u}
            </button>
          ))}
        </span>
      </header>

      {error && <ReadError title={error.title} hint={error.hint} />}
      {busy && <LoadingQuotes heading={t("home.loading")} />}
      {snap && !snap.complete && !busy && <p className="card p-3 text-sm">{t("home.partial")}</p>}
      {!snap && !error && !busy && <p className="card muted p-6 text-center text-sm">{t("home.empty")}</p>}

      {snap && !busy && (
        <div className="grid min-w-0 grid-cols-1 items-start gap-3 md:grid-cols-2 xl:grid-cols-3">
          {byRoom(snap.devices).map(({ room, devices }) => (
            <section key={room} className="card grid min-w-0 grid-cols-1 gap-2 p-3">
              <h2 className="min-w-0 text-sm font-semibold [overflow-wrap:anywhere]">{room}</h2>
              <div className="grid min-w-0 grid-cols-[repeat(auto-fill,minmax(min(8.5rem,100%),1fr))] gap-2">
                {devices.map((d) => (
                  <DeviceTile key={`${d.accessory}\t${d.room}`} device={d} temp={temp} />
                ))}
              </div>
            </section>
          ))}
        </div>
      )}
    </div>
  );
}
