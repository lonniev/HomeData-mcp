/** The shared wait: HomeData's quotes, in this site's look, while a remote read is in flight. */

import { QuoteScroller } from "@tollbooth-dpyc/web/react";
import { QUOTES } from "../lib/quotes.ts";
import { quoteStyles } from "../lib/quoteStyles.ts";

export default function LoadingQuotes({ heading }: { heading: string }) {
  return <QuoteScroller quotes={QUOTES} heading={heading} spinner classNames={quoteStyles} />;
}
