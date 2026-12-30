- Homes: every card gets **Remove**, with a confirm step. It takes that entry
  off your own Homes list only; no snapshot is deleted, and snapshots still
  expire after 5 days. A removed entry comes back if it publishes again, or
  if you add it again. `remove_home` (free) now takes `home_id` or
  `agent_npub` and hides the entry for the proven caller.
- `my_homes` folds an agent's older snapshots from before `home.id` into the
  home that same agent later published with an id, so they no longer show as
  a separate card. An agent that never published an id stays its own entry;
  Remove clears it.
- `my_homes` shows another of the home's agents' NIP-05 when the newest
  publisher has none.
