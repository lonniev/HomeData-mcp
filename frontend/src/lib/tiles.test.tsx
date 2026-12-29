import { describe, expect, it } from "vitest";
import { LANGUAGES, setLanguage } from "@tollbooth-dpyc/web";
import { registerHomeData } from "../i18n/index.ts";
import { decorateTile, decorateTranche } from "./tiles.tsx";

await registerHomeData();

const tranche = (amount_sats: number) => ({
  id: `t-${amount_sats}`,
  amount_sats,
  remaining_sats: amount_sats,
  expires_at: null,
  created_at: null,
});

describe("wallet tile decoration", () => {
  it("labels each preset amount and leaves unknown amounts plain", () => {
    expect([100, 500, 1_000, 5_000, 25_000].map((n) => decorateTile(n)?.name)).toEqual([
      "Porch light",
      "Locked door",
      "Closed windows",
      "Watchful eye",
      "Sentinel",
    ]);
    expect(decorateTile(250)).toBeUndefined();
    expect(decorateTile(100)?.mark).toBeTruthy();
  });

  it("gives active tranches bought at a preset the same name", () => {
    expect(decorateTranche(tranche(5_000))?.name).toBe("Watchful eye");
    expect(decorateTranche(tranche(750))).toBeUndefined();
  });

  it("translates the labels in every language", async () => {
    for (const { code } of LANGUAGES) {
      await setLanguage(code);
      const locale = (await import(`../i18n/${code}.ts`)).default as Record<string, string>;
      for (const key of ["tiles.porchLight", "tiles.lockedDoor", "tiles.closedWindows", "tiles.watchfulEye", "tiles.sentinel"]) {
        expect(locale[key], `${code} ${key}`).toBeTruthy();
      }
      expect(decorateTile(100)?.name, code).toBe(locale["tiles.porchLight"]);
    }
    await setLanguage("en");
  });
});
