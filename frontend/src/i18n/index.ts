/**
 * HomeData's words, handed to the shared web package. The package does the
 * translating; this site supplies English and the five translations.
 */

import { registerNamespace, type Vars } from "@tollbooth-dpyc/web";
import { useT as useWords } from "@tollbooth-dpyc/web/react";
import en, { type MessageKey } from "./en.ts";

export type { MessageKey };

export const WORDS = "homedata";

export function registerHomeData(): Promise<void> {
  return registerNamespace(WORDS, en, {
    fr: () => import("./fr.ts"),
    es: () => import("./es.ts"),
    ja: () => import("./ja.ts"),
    zh: () => import("./zh.ts"),
    hi: () => import("./hi.ts"),
  });
}

export type Translate = (key: MessageKey, vars?: Vars) => string;

export const useT = (): Translate => useWords<MessageKey>(WORDS);
