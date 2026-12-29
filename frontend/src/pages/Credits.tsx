/** Tollbooth credits for this operator: balance, top-up and statement, from the package. */

import { Wallet } from "@tollbooth-dpyc/web/react";
import { useT } from "../i18n/index.ts";

export default function Credits() {
  const t = useT();
  return (
    <div className="page grid gap-3">
      <p className="muted text-sm">{t("wallet.lead")}</p>
      <Wallet />
    </div>
  );
}
