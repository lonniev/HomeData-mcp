- Snapshots are served only to their home's owners. Each metered tool takes
  the home's \`agent_npub\`, and the caller's proven npub must be in the
  \`owners\` the agent seals into its newest snapshot; anyone else is refused
  and refunded, and never wakes the app. The single \`HOMEDATA_AGENT_NPUB\`
  setting is gone, and reads ask the relays for the real time window, with
  no two-day lookback.
