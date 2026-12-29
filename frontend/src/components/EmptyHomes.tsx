/** Signed-in, no homes: how to install the app and allowlist this reader. */

import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { readerIdentity } from "../lib/mcp.ts";
import { useT } from "../i18n/index.ts";

export default function EmptyHomes() {
  const t = useT();
  const [reader, setReader] = useState("");

  useEffect(() => {
    void readerIdentity()
      .then((id) => setReader(id.reader_npub))
      .catch(() => setReader(""));
  }, []);

  return (
    <div className="page grid max-w-2xl gap-4">
      <h1 className="text-2xl font-semibold">{t("homes.emptyTitle")}</h1>
      <p className="text-sm">{t("homes.emptyLead")}</p>
      <ol className="card grid list-decimal gap-2 p-5 pl-8 text-sm">
        <li>{t("homes.stepInstall")}</li>
        <li>{t("homes.stepOwners")}</li>
        <li>
          {t("homes.stepReader")}
          {reader ? (
            <code className="mt-2 block break-all rounded-lg bg-[var(--tb-surface-2)] p-2 text-xs">{reader}</code>
          ) : (
            <span className="muted mt-2 block text-xs">{t("app.loading")}</span>
          )}
        </li>
        <li>{t("homes.stepAdd")}</li>
      </ol>
      <Link to="/homes" className="chip chip-accent w-fit">
        {t("nav.homes")}
      </Link>
    </div>
  );
}
