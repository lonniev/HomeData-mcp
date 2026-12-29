- `agent_status` (free) says whether a home's HomeData agent is publishing:
  how many snapshots the relays still hold, when each was taken, the typical
  gap between them, and which of the agent's relays returned the newest. It
  opens the snapshots only to check and time them; no reading, device, room,
  home name or owner leaves it.
- `snapshot_history` (metered, owners only, refunded when nothing is found)
  returns each device's numeric readings across the snapshots the relays still
  hold, at most 288 points a series, for charts.
- A site in `frontend/`, for homedata.tollbooth-dpyc.com: a free public Status
  page (the agent's name and checked NIP-05, a liveness pulse, its publish
  rhythm and the relays that hold its newest snapshot), Home (rooms and
  devices with their latest readings, owners only), History (a small chart
  per reading over the five days), Prices, Credits and Profile.
