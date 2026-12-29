/**
 * History: a small chart per reading per device, across the snapshots the
 * relays still hold (up to five days). Owners only; read on request.
 */

import { useEffect, useState } from "react";
import { ChartLine } from "lucide-react";
import { useTimezone } from "@tollbooth-dpyc/web/react";
import EmptyHomes from "../components/EmptyHomes.tsx";
import LoadingQuotes from "../components/LoadingQuotes.tsx";
import PaidAction from "../components/PaidAction.tsx";
import ReadError from "../components/ReadError.tsx";
import Sparkline from "../components/Sparkline.tsx";
import { readingText } from "../components/DeviceTile.tsx";
import { useHomes } from "../lib/homes.ts";
import { storedTempUnit } from "../lib/home.ts";
import { snapshotHistory, type History as Past } from "../lib/mcp.ts";
import { when } from "../lib/time.ts";
import { useT } from "../i18n/index.ts";

let kept: { agent: string; past: Past } | null = null;

/** Drop the visit's kept history so one test cannot leak into the next. */
export function forgetHistory() {
  kept = null;
}

const epoch = (iso: string) => Math.floor(Date.parse(iso) / 1000);

export default function History() {
  const t = useT();
  const [, zone] = useTimezone();
  const { selected, loading: homesLoading } = useHomes();
  const agent = selected ? (selected.key || selected.home_id || selected.agent_npub) : "";
  const [past, setPast] = useState<Past | null>(kept?.agent === agent ? kept.past : null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const temp = storedTempUnit(navigator.language);

  useEffect(() => {
    setPast(kept?.agent === agent ? kept.past : null);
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

  const load = async () => {
    setBusy(true);
    setError(null);
    try {
      const next = await snapshotHistory(selected!);
      kept = { agent, past: next };
      setPast(next);
    } catch {
      setError(t("history.readFailed"));
    } finally {
      setBusy(false);
    }
  };

  const from = past ? epoch(past.oldest_at) : 0;
  const to = past ? epoch(past.newest_at) : 0;

  return (
    <div className="page grid gap-4">
      <header className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <div className="mr-auto min-w-0">
          <h1 className="truncate text-2xl font-semibold">{past?.home ? `${past.home} · ${t("nav.history")}` : t("nav.history")}</h1>
          {past && (
            <p className="muted text-sm">
              {t("history.span", { count: past.snapshots, from: when(past.oldest_at, zone), to: when(past.newest_at, zone) })}
            </p>
          )}
        </div>
        <PaidAction tool="snapshot_history" label={t("history.load")} tip={t("history.loadTip")} icon={<ChartLine size={16} aria-hidden />} busy={busy} primary onRun={load} />
      </header>

      {error && <ReadError title={error} />}
      {busy && <LoadingQuotes heading={t("history.loading")} />}
      {!past && !error && !busy && <p className="card muted p-6 text-center text-sm">{t("history.empty")}</p>}

      {past && !busy && (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {past.devices.map((d) => (
            <section key={`${d.accessory}\t${d.room}`} className="card grid content-start gap-2 p-3">
              <h2 className="flex items-baseline justify-between gap-2">
                <span className="truncate font-semibold">{d.accessory}</span>
                <span className="muted shrink-0 text-xs">{d.room}</span>
              </h2>
              {d.series.map((s) => {
                const values = s.points.map(([, v]) => v);
                const last = s.points[s.points.length - 1];
                const word = (v: number) => readingText({ ...s, value: v }, temp, t);
                return (
                  <div key={`${s.service}/${s.characteristic_type}`} className="grid gap-0.5">
                    <div className="flex items-baseline justify-between gap-2 text-xs">
                      <span className="muted truncate">{s.name}</span>
                      <span className="shrink-0">
                        <strong className="text-sm">{word(last[1])}</strong>
                        <span className="muted"> · {t("history.range", { min: word(Math.min(...values)), max: word(Math.max(...values)) })}</span>
                      </span>
                    </div>
                    <Sparkline points={s.points} from={from} to={to} label={`${d.accessory} · ${s.name}`} />
                  </div>
                );
              })}
            </section>
          ))}
        </div>
      )}
    </div>
  );
}
