/**
 * Every word HomeData's own pages say, in English.
 *
 * Keys are "<area>.<part>". A `{{name}}` is filled at render. A translation
 * keeps each one exactly as written. HomeData, Nostr, npub, NIP-05, NIP-65,
 * sats and Tollbooth stay as they are.
 */

export const en = {
  "app.loading": "Loading…",
  "app.welcome": "Sign in with an npub the HomeData app lists as an owner of the home.",
  "app.footer": "Monetized with Tollbooth DPYC™. Snapshots are encrypted to the readers the app allows.",
  "nav.status": "Status",
  "nav.home": "Home",
  "nav.history": "History",
  "nav.prices": "Prices",
  "nav.wallet": "Credits",
  "nav.profile": "Profile",
  "nav.signIn": "Sign in",
  "nav.balance": "{{sats}} sats",
  "price.sats": "{{sats}} sats",
  "signin.lead": "Owners sign in with the npub or NIP-05 address the HomeData app lists as an owner.",
  "status.unnamed": "HomeData agent",
  "status.nip05Verified": "{{domain}} confirms this address",
  "status.nip05Unverified": "{{domain}} does not list this key",
  "status.noNip05": "No NIP-05 address set",
  "status.copy": "Copy",
  "status.copied": "Copied",
  "status.change": "Change",
  "status.changeLabel": "Agent npub or NIP-05 address",
  "status.health": "Agent",
  "status.pulseTip": "Green while the newest snapshot is within two publish intervals, amber within six, red after that or when there is none.",
  "pulse.live": "Publishing",
  "pulse.late": "Running late",
  "pulse.silent": "Silent",
  "status.none": "No snapshots in the last 5 days",
  "status.refresh": "Refresh",
  "status.error": "The HomeData service did not answer: {{error}}",
  "status.noRelays": "The agent has published no relay list. Is the HomeData app running?",
  "status.last": "Last published",
  "status.lastTip": "When the newest snapshot the relays hold was taken, in your time zone.",
  "status.interval": "Publish interval",
  "status.intervalTip": "The typical gap between snapshots. The app's settings choose it.",
  "status.every": "Every {{span}}",
  "status.intervalUnknown": "Not known yet",
  "status.held": "Snapshots held",
  "status.heldTip": "Snapshots the relays still hold for this reader. Each expires five days after it is taken.",
  "status.since": "Since {{when}}",
  "status.relays": "Relays",
  "status.relaysTip": "The relays the agent lists (NIP-65). A tick means the relay returned the newest snapshot.",
  "status.holdsNewest": "Holds the newest snapshot",
  "status.missingNewest": "Did not return the newest snapshot",
  "status.rhythm": "Last 5 days",
  "status.rhythmTip": "Snapshots per two hours. Red bars are gaps when the agent was not publishing.",
  "status.owners": "Owners",
  "home.latest": "Latest",
  "home.latestTip": "The newest snapshot the relays hold. If none is found, it costs nothing.",
  "home.live": "Read now",
  "home.liveTip": "Asks the HomeData app to read every accessory now, and waits up to 30 seconds. No answer costs nothing.",
  "home.units": "Temperature unit",
  "home.takenAt": "Taken {{when}}",
  "home.deviceCount": "Devices: {{count}}",
  "home.partial": "Part of this snapshot is missing, so some devices may not show.",
  "home.empty": "Choose Latest or Read now to see the rooms.",
  "home.unreachable": "Not responding",
  "home.batteryLow": "Low battery",
  "home.battery": "Battery {{level}}%",
  "state.open": "Open",
  "state.closed": "Closed",
  "state.motion": "Motion",
  "state.still": "No motion",
  "state.occupied": "Occupied",
  "state.vacant": "Vacant",
  "state.leak": "Leak",
  "state.dry": "Dry",
  "state.smoke": "Smoke",
  "state.clear": "Clear",
  "state.on": "On",
  "state.off": "Off",
  "state.excellent": "Excellent",
  "state.good": "Good",
  "state.fair": "Fair",
  "state.inferior": "Inferior",
  "state.poor": "Poor",
  "history.load": "Load 5 days",
  "history.loadTip": "Each device's readings across the snapshots the relays still hold, up to five days. If none is found, it costs nothing.",
  "history.empty": "Load the history to see a small chart for each reading.",
  "history.span": "{{count}} snapshots · {{from}} → {{to}}",
  "history.range": "{{min}} – {{max}}",
  "wallet.lead": "Credits pay for Home and History reads. Status is free.",
  "profile.language": "Language",
} as const;

/** A key as written in the catalog, plural suffix and all. */
export type EnglishKey = keyof typeof en;
type StripPlural<K> = K extends `${infer Base}_${"zero" | "one" | "two" | "few" | "many" | "other"}` ? Base : K;
/** A key as code asks for it. */
export type MessageKey = StripPlural<EnglishKey>;
export type Messages = Record<EnglishKey, string>;
/** One language's words: English's keys. */
export type Translation = Partial<Messages>;

export default en as Messages;
