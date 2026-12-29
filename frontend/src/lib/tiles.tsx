/** HomeData names for the shared top-up tiles: a watched house, porch light to sentinel. */

import type { DecorateTile, DecorateTranche } from "@tollbooth-dpyc/web/react";
import { tr } from "../i18n/index.ts";
import type { MessageKey } from "../i18n/en.ts";

const LOOKS: Record<number, { name: MessageKey; mark: string }> = {
  100: { name: "tiles.porchLight", mark: "💡" },
  500: { name: "tiles.lockedDoor", mark: "🔒" },
  1_000: { name: "tiles.closedWindows", mark: "🪟" },
  5_000: { name: "tiles.watchfulEye", mark: "👁️" },
  25_000: { name: "tiles.sentinel", mark: "🛡️" },
};

function lookOf(sats: number) {
  const look = LOOKS[sats];
  return look && { name: tr(look.name), mark: <span aria-hidden>{look.mark}</span> };
}

/** The Lightning top-up tiles: emoji and a short name, with the sats amount beside them. */
export const decorateTile: DecorateTile = (sats) => lookOf(sats);

/** Active credit tranches bought at a preset amount carry the same name; custom amounts stay plain. */
export const decorateTranche: DecorateTranche = (tranche) => lookOf(tranche.amount_sats);
