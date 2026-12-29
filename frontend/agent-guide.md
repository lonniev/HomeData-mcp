## What HomeData is

A HomeData app on an iPad or Mac in the house reads every HomeKit accessory
and publishes a snapshot to Nostr every few minutes, gift-wrapped (NIP-59) to
each npub on its reader allowlist. This operator is one of those readers. It
reads on demand and never controls a device.

## Tools

- `homedata_agent_status(agent_npub)` — free. Whether the agent is
  publishing: snapshot times, the typical gap, and which relays hold the
  newest. No readings.
- `homedata_latest_snapshot(agent_npub, npub)` — the newest snapshot, every
  device and reading. Owners only.
- `homedata_list_devices(agent_npub, room?, npub)` — devices without readings.
- `homedata_live_snapshot(agent_npub, npub)` — wakes the app and returns its
  fresh snapshot.
- `homedata_snapshot_history(agent_npub, npub)` — each device's numeric
  readings over the five days the relays keep.

Metered tools serve only the npubs the app lists as owners, and a call that
finds nothing costs nothing. The event format is SPEC.md in
[HomeData-agent](https://github.com/lonniev/HomeData-agent/blob/main/SPEC.md).
