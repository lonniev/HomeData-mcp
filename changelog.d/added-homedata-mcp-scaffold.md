- HomeData-mcp reads a home's gift-wrapped HomeKit snapshots from the relays
  the HomeData agent names, on demand only. Tools: `reader_identity` (free),
  `latest_snapshot`, `list_devices` (by room) and `live_snapshot`, which wakes
  the agent and returns its answer. No snapshot tables: history is what the
  relays still hold, up to 5 days.
