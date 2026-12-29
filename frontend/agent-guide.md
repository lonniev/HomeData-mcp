## What HomeData is

A HomeData app on an iPad or Mac in the house reads every HomeKit accessory
and publishes a snapshot to Nostr every few minutes, gift-wrapped (NIP-59) to
each npub on its reader allowlist. This operator is one of those readers. It
reads on demand and never controls a device.

## Tools

- `homedata_my_homes(npub, limit?, offset?)` — free. The homes whose
  snapshots name the caller as an owner or a reader, plus homes they saved. Snapshots
  that carry the same opaque `home.id` (`home: {id, name}`) are one home,
  even from several agents. Older snapshots with no `home.id` group by
  agent npub. Each row has `key`, `home_id`, `agent_npub`, `agent_npubs`,
  `label`, `home`, `nip05`, `last_snapshot_at`, `device_count`,
  `publishing`, `role` (owner, reader, or empty for a bookmark),
  `owned`, `registered`. `agent_npub` is the newest publisher.
- `homedata_home_status(home_id?, agent_npub?, npub)` — metered. A home
  at a glance for its owners and readers: `publishing` (live, late or
  silent across its agents), `last_snapshot_at`, `agents` newest first,
  and `summary` (device counts, temperature and humidity ranges, active
  contact/motion/occupancy/leak/smoke sensors). Only owners get
  `summary.attention` with device names. Cache it for a few minutes.
- `homedata_add_home(agent_npub, label?, npub)` — free. Save a home.
  Saving never grants a read.
- `homedata_rename_home(agent_npub, label, npub)` — free. Set a short label.
- `homedata_remove_home(agent_npub, npub)` — free. Drop a saved home.
- `homedata_agent_status(agent_npub)` — free. Whether the agent is
  publishing: snapshot times, the typical gap, and which relays hold the
  newest. No readings.
- `homedata_latest_snapshot(home_id?, agent_npub?, npub)` — the newest
  snapshot, every device and reading. Owners only. Pass `home_id` when the
  snapshot carries one; `agent_npub` still works for older snapshots.
- `homedata_list_devices(home_id?, agent_npub?, room?, npub)` — devices
  without readings.
- `homedata_live_snapshot(home_id?, agent_npub?, npub)` — wakes the
  publishing agents and returns the newest fresh snapshot.
- `homedata_snapshot_history(home_id?, agent_npub?, npub)` — each device's
  numeric readings over the five days the relays keep, merged across
  agents that share a `home.id`. Devices match by accessory name and
  room, not `device_id`.

`home_status` serves the npubs the app lists as owners or readers; the other
metered tools serve only owners. A call that
finds nothing costs nothing. The event format is SPEC.md in
[HomeData-agent](https://github.com/lonniev/HomeData-agent/blob/main/SPEC.md).
