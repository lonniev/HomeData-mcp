/** Sign in: the package gate, with the language and theme choosers. */

import type { ReactNode } from "react";
import { LanguageChooser, ThemeToggle } from "@tollbooth-dpyc/web/react";
import { useT } from "../i18n/index.ts";

export default function SignIn({ gate }: { gate: ReactNode }) {
  const t = useT();
  return (
    <div className="page grid max-w-2xl gap-4">
      <div>
        <h1 className="text-2xl font-semibold">{t("nav.signIn")}</h1>
        <p className="muted mt-1 text-sm">{t("signin.lead")}</p>
      </div>
      <div className="card p-5 sm:p-6">{gate}</div>
      <LanguageChooser classNames={{ root: "flex flex-wrap gap-1.5", chip: "chip", active: "chip chip-on" }} />
      <ThemeToggle fallback="dark" classNames={{ root: "flex flex-wrap gap-1.5", chip: "chip", active: "chip chip-on" }} />
    </div>
  );
}
