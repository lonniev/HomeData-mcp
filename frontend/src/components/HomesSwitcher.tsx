/** Header switcher: short label and a status dot for the selected home. */

import { Link } from "react-router-dom";
import { homeKey, useHomes } from "../lib/homes.ts";
import { useT } from "../i18n/index.ts";

const DOT: Record<string, string> = {
  live: "bg-[#4ade80]",
  late: "bg-[#f2b33d]",
  silent: "bg-[#f0525a]",
};

export default function HomesSwitcher() {
  const t = useT();
  const { homes, selected, select, loading } = useHomes();
  if (loading && homes.length === 0) {
    return <span className="chip muted">{t("app.loading")}</span>;
  }
  if (!selected) {
    return (
      <Link to="/homes" className="chip">
        {t("nav.homes")}
      </Link>
    );
  }
  return (
    <label className="flex min-w-0 items-center gap-1.5">
      <span className={`h-2.5 w-2.5 shrink-0 rounded-full ${DOT[selected.publishing] ?? DOT.silent}`} aria-hidden />
      <select
        className="field max-w-[10rem] truncate py-1 text-sm sm:max-w-[14rem]"
        aria-label={t("homes.switch")}
        value={homeKey(selected)}
        onChange={(e) => select(e.target.value)}
      >
        {homes.map((h) => (
          <option key={homeKey(h)} value={homeKey(h)}>
            {h.label || h.home || t("homes.unnamed")}
          </option>
        ))}
      </select>
    </label>
  );
}
