/**
 * How HomeData's loading quotes look. @tollbooth-dpyc/web's QuoteScroller
 * brings only the mechanics (rotation, fade, reserved height); the look is
 * this site's, and lives here. Calm serif on the night-house backdrop, gold
 * marks, a small tracked byline. The measure stays readable from a phone to
 * a wide desktop, so a line neither stretches into one thin row nor drops a
 * single word onto its own.
 */

import type { QuoteScrollerClassNames } from "@tollbooth-dpyc/web/react";

export const quoteStyles: QuoteScrollerClassNames = {
  root: "px-3 py-8 text-center sm:px-4",
  heading:
    "mb-5 flex items-center justify-center gap-2 font-mono text-[11px] uppercase tracking-[0.16em] text-[var(--hd-gold)] sm:tracking-[0.26em]",
  spinner: "h-3.5 w-3.5",
  figure: "mx-auto flex w-full max-w-xl flex-col justify-center gap-3",
  text: "m-0 text-balance font-serif text-[16px] italic leading-relaxed text-[#efeaff] sm:text-[17px]",
  mark: "not-italic text-[var(--hd-gold)]",
  author:
    "text-pretty mx-auto max-w-[22rem] font-mono text-[10px] uppercase leading-relaxed tracking-[0.12em] text-[#c6bdf0] sm:max-w-none sm:tracking-[0.2em]",
};
