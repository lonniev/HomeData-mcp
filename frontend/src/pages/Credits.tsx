/** Tollbooth credits for this operator: balance, top-up and statement, from the package. */

import { Wallet, useBalance } from "@tollbooth-dpyc/web/react";
import LoadingQuotes from "../components/LoadingQuotes.tsx";
import { useT } from "../i18n/index.ts";
import { decorateTile, decorateTranche } from "../lib/tiles.tsx";

export default function Credits() {
  const t = useT();
  const { bal, error } = useBalance({ fresh: true });
  if (!bal && !error) {
    return (
      <div className="page">
        <LoadingQuotes heading={t("wallet.loading")} />
      </div>
    );
  }
  return (
    <div className="page grid gap-3">
      <p className="muted text-sm">{t("wallet.lead")}</p>
      <Wallet decorateTile={decorateTile} decorateTranche={decorateTranche} />
    </div>
  );
}
