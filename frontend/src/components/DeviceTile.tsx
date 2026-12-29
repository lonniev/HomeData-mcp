/** One accessory as the Home app draws it: its lead reading big, the rest small. */

import type { ComponentType } from "react";
import {
  BatteryLow, DoorClosed, DoorOpen, Droplets, Flame, Gauge, PersonStanding, Power, Sun, Thermometer, Waves, Wind, WifiOff,
} from "lucide-react";
import { languageLocale } from "@tollbooth-dpyc/web";
import { kindOf, lead, shown, type Kind, type TempUnit } from "../lib/home.ts";
import type { Device, Reading } from "../lib/mcp.ts";
import { useT, type Translate } from "../i18n/index.ts";

const ICONS: Record<Kind, ComponentType<{ size?: number; className?: string }>> = {
  temperature: Thermometer,
  humidity: Droplets,
  contact: DoorClosed,
  motion: PersonStanding,
  occupancy: PersonStanding,
  light: Sun,
  co2: Wind,
  airQuality: Wind,
  leak: Waves,
  smoke: Flame,
  power: Power,
  other: Gauge,
};

export function readingText(reading: Pick<Reading, "characteristic_type" | "value" | "unit">, temp: TempUnit, t: Translate): string {
  const s = shown(reading, temp, languageLocale());
  return "state" in s ? t(`state.${s.state}`) : `${s.value}${s.unit && !s.unit.startsWith("°") ? " " : ""}${s.unit}`;
}

export default function DeviceTile({ device, temp }: { device: Device; temp: TempUnit }) {
  const t = useT();
  const { first, rest } = lead(device);
  const kind = first ? kindOf(first) : "other";
  const open = kind === "contact" && first && (first.value === 1 || first.value === true);
  const Icon = open ? DoorOpen : ICONS[kind];
  const off = !device.reachable;
  const level = device.battery?.level;
  const charge = typeof level === "number" ? t("home.battery", { level }) : null;
  return (
    <article className={`tile ${off ? "tile-off" : ""}`} aria-disabled={off || undefined}>
      <div className="flex items-start justify-between gap-2">
        <Icon size={22} className={open ? "text-[var(--hd-roof)]" : "text-[var(--hd-gold)]"} />
        {off ? (
          <WifiOff size={16} className="muted" aria-label={t("home.unreachable")} />
        ) : (
          device.battery?.low && <BatteryLow size={16} className="text-[var(--hd-roof)]" aria-label={t("home.batteryLow")} />
        )}
      </div>
      <div className="text-xl font-semibold leading-tight">
        {off ? <span className="muted text-sm font-normal">{t("home.unreachable")}</span> : first ? readingText(first, temp, t) : "—"}
      </div>
      <div className="truncate text-sm font-medium" title={device.accessory}>
        {device.accessory}
      </div>
      {!off && (rest.length > 0 || charge) && (
        <div className="muted flex flex-wrap gap-x-2 text-xs">
          {rest.slice(0, 3).map((r) => (
            <span key={`${r.service}/${r.characteristic_type}`}>{readingText(r, temp, t)}</span>
          ))}
          {charge && <span>{charge}</span>}
        </div>
      )}
    </article>
  );
}
