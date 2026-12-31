/**
 * Homes: every home this patron owns or saved, with status and last seen.
 * Add by agent npub or NIP-05, rename, remove. Remove takes an entry off
 * this patron's list only, after a confirm; no snapshot is deleted.
 */

import { useEffect, useId, useRef, useState } from "react";
import { Plus } from "lucide-react";
import { NpubField, useTimezone } from "@tollbooth-dpyc/web/react";
import EmptyHomes from "../components/EmptyHomes.tsx";
import LoadingQuotes from "../components/LoadingQuotes.tsx";
import ReadError from "../components/ReadError.tsx";
import { homeKey, useHomes } from "../lib/homes.ts";
import { addHome, removeHome, renameHome } from "../lib/mcp.ts";
import { ago, when } from "../lib/time.ts";
import { useT } from "../i18n/index.ts";

const DOT: Record<string, string> = {
  live: "bg-[#4ade80]",
  late: "bg-[#f2b33d]",
  silent: "bg-[#f0525a]",
};

export default function Homes() {
  const t = useT();
  const [, zone] = useTimezone();
  const { homes, selected, loading, error, select, reload } = useHomes();
  const [addOpen, setAddOpen] = useState(false);
  const addId = useId();
  const addToggle = useRef<HTMLButtonElement>(null);
  const addPanel = useRef<HTMLElement>(null);
  const addFocus = useRef<"input" | "toggle" | null>(null);
  const [adding, setAdding] = useState("");
  const [label, setLabel] = useState("");
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const [renaming, setRenaming] = useState<string | null>(null);
  const [removing, setRemoving] = useState<string | null>(null);
  const [renameTo, setRenameTo] = useState("");
  const now = Math.floor(Date.now() / 1000);
  const waiting = loading && homes.length === 0;

  // A reload of an empty list briefly shows the loading page; focus once the page is back.
  useEffect(() => {
    if (waiting || !addFocus.current) return;
    if (addFocus.current === "input") {
      addPanel.current?.querySelector("input")?.focus();
    } else {
      if (busy) return;
      addToggle.current?.focus();
    }
    addFocus.current = null;
  }, [addOpen, waiting, busy]);

  const openAdd = () => {
    addFocus.current = "input";
    setAddOpen(true);
  };
  const closeAdd = () => {
    addFocus.current = "toggle";
    setAdding("");
    setLabel("");
    setAddOpen(false);
  };
  const cancelAdd = () => {
    setFailed(false);
    closeAdd();
  };

  const run = async (work: () => Promise<void>) => {
    setBusy(true);
    setFailed(false);
    try {
      await work();
      await reload();
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  };

  if (waiting) {
    return (
      <div className="page">
        <LoadingQuotes heading={t("homes.loading")} />
      </div>
    );
  }

  const addButton = (
    <button
      ref={addToggle}
      type="button"
      className={`chip w-fit ${addOpen ? "chip-on" : "chip-accent"}`}
      aria-expanded={addOpen}
      aria-controls={addOpen ? addId : undefined}
      disabled={busy}
      onClick={() => (addOpen ? cancelAdd() : openAdd())}
    >
      <Plus size={16} aria-hidden />
      {t("homes.addHome")}
    </button>
  );

  const addForm = addOpen && (
    <section
      ref={addPanel}
      id={addId}
      className="card grid gap-3 p-4"
      aria-labelledby={`${addId}-title`}
      onKeyDown={(e) => {
        if (e.key === "Escape" && !busy) {
          e.stopPropagation();
          cancelAdd();
        }
      }}
    >
      <div className="flex flex-wrap items-center gap-2">
        <h2 id={`${addId}-title`} className="text-sm font-semibold">{t("homes.addHome")}</h2>
        <div className="ml-auto flex flex-wrap justify-end gap-2">
          <button
            type="button"
            className="chip chip-accent w-fit"
            disabled={busy || !adding}
            onClick={() =>
              void run(async () => {
                await addHome(adding, label);
                closeAdd();
              })
            }
          >
            {t("homes.add")}
          </button>
          <button type="button" className="chip" disabled={busy} onClick={cancelAdd}>
            {t("homes.cancel")}
          </button>
        </div>
      </div>
      <NpubField value={adding} label={t("homes.addLabel")} placeholder="name@domain" onChange={setAdding} />
      <input
        className="field"
        value={label}
        onChange={(e) => setLabel(e.target.value)}
        placeholder={t("homes.labelPlaceholder")}
        aria-label={t("homes.label")}
      />
    </section>
  );

  if (!loading && homes.length === 0 && !error) {
    return (
      <>
        <EmptyHomes />
        <div className="page grid gap-4">
          {addButton}
          {failed && <ReadError title={t("homes.failed")} />}
          {addForm}
        </div>
      </>
    );
  }

  return (
    <div className="page grid gap-4">
      <header className="flex flex-wrap items-center gap-3">
        <h1 className="mr-auto text-2xl font-semibold">{t("nav.homes")}</h1>
        {addButton}
      </header>

      {(error || failed) && <ReadError title={t("homes.failed")} />}

      {addForm}

      <ul className="grid gap-2">
        {homes.map((h) => {
          const seen = h.last_snapshot_at ? Math.floor(Date.parse(h.last_snapshot_at) / 1000) : undefined;
          const on = selected ? homeKey(selected) === homeKey(h) : false;
          return (
            <li key={homeKey(h)} className={`card grid gap-2 p-4 ${on ? "border-[var(--tb-accent)]" : ""}`}>
              <div className="flex flex-wrap items-center gap-2">
                <span className={`h-2.5 w-2.5 shrink-0 rounded-full ${DOT[h.publishing] ?? DOT.silent}`} aria-hidden />
                <button type="button" className="mr-auto min-w-0 truncate text-left font-semibold" onClick={() => select(homeKey(h))}>
                  {h.label || h.home || t("homes.unnamed")}
                </button>
                <span className="muted text-sm">{t(`pulse.${h.publishing}`)}</span>
              </div>
              <div className="grid grid-cols-2 gap-2 text-sm sm:grid-cols-3">
                <p>
                  <span className="label">{t("homes.lastSeen")}</span>
                  <span className="mt-0.5 block text-right tabular-nums sm:text-center">
                    {seen !== undefined ? when(seen, zone) : "—"}
                  </span>
                  {seen !== undefined && <span className="muted block text-right text-xs sm:text-center">{ago(now - seen)}</span>}
                </p>
                <p>
                  <span className="label">{t("homes.devices")}</span>
                  <span className="mt-0.5 block text-right tabular-nums sm:text-center">
                    {h.device_count === null ? "—" : h.device_count.toLocaleString()}
                  </span>
                </p>
                <p className="col-span-2 sm:col-span-1">
                  <span className="label">{t("homes.nip05")}</span>
                  <span className="mt-0.5 block truncate text-right sm:text-center">{h.nip05 || "—"}</span>
                </p>
              </div>
              {!h.owned && <p className="muted text-sm">{t("homes.notOwner")}</p>}
              {renaming === homeKey(h) ? (
                <div className="flex flex-wrap gap-2">
                  <input className="field max-w-xs" value={renameTo} onChange={(e) => setRenameTo(e.target.value)} aria-label={t("homes.label")} />
                  <button
                    type="button"
                    className="chip chip-accent"
                    disabled={busy || !renameTo.trim()}
                    onClick={() =>
                      void run(async () => {
                        await renameHome(h.agent_npub, renameTo);
                        setRenaming(null);
                      })
                    }
                  >
                    {t("homes.save")}
                  </button>
                </div>
              ) : removing === homeKey(h) ? (
                <div className="flex flex-wrap items-center gap-2" role="group" aria-label={t("homes.remove")}>
                  <span className="muted text-sm">{t("homes.removeConfirm")}</span>
                  <button
                    type="button"
                    className="chip"
                    disabled={busy}
                    onClick={() =>
                      void run(async () => {
                        await removeHome(h);
                        setRemoving(null);
                      })
                    }
                  >
                    {t("homes.remove")}
                  </button>
                  <button type="button" className="chip" disabled={busy} onClick={() => setRemoving(null)}>
                    {t("homes.cancel")}
                  </button>
                </div>
              ) : (
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    className="chip"
                    onClick={() => {
                      setRenaming(homeKey(h));
                      setRenameTo(h.label);
                    }}
                  >
                    {t("homes.rename")}
                  </button>
                  <button
                    type="button"
                    className="chip"
                    onClick={() => {
                      setRemoving(homeKey(h));
                    }}
                  >
                    {t("homes.remove")}
                  </button>
                </div>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
