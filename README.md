# HomeData — operator

![A modern house at blue hour, with smart sensors and violet Nostr-event particles rising from the roof.](frontend/public/hero.jpg)

A Tollbooth DPYC™ Operator MCP for HomeData. It reads the encrypted Apple Home
snapshots that [HomeData-agent](https://github.com/lonniev/HomeData-agent)
publishes to Nostr, and serves them to patrons and to peer MCPs such as
FolioSteward, metered over Bitcoin Lightning. It never reaches into the house
and never controls a device.

The event format belongs to the publisher: see
[HomeData-agent's SPEC.md](https://github.com/lonniev/HomeData-agent/blob/main/SPEC.md).

## How it reads

Nothing runs between calls. Each metered tool takes the caller's proven
`npub` and either the snapshot's opaque `home_id` (`home.id`) or an
`agent_npub` (the npub the app shows). Snapshots from several agents that
carry the same `home.id` are one home. Older snapshots with no `home.id`
still group by agent npub. The operator:

1. finds the agent's relays from the agent's NIP-65 relay list;
2. asks those relays for the kind 1059 gift wraps addressed to its own npub,
   only those newer than the newest wrap it already fetched (the first call
   reads the whole window; the agent's wraps carry their real time);
3. opens each one, keeps it only when the seal is signed by that agent, and
   merges it into the bounded subset of Device Reports it holds in process;
4. builds the home from the held Device Reports that carry its `home.id`,
   taking the newest report of each device, and returns at once; and
5. serves the newest only when the caller's npub is in its `owners`
   (or, for `home_status` and `my_homes`, in its `readers`).
   Anyone else is refused, and the call is refunded.

The owners and readers come from the newest snapshot, so removing one in
the app also stops that npub reading older snapshots. A snapshot names its
readers only when it carries `readers` (hex pubkeys, like `owners`).

`my_homes` finds a patron's homes by opening the wraps addressed to this
reader (the last 5 days, at most 3,000 wraps, on the bootstrap relays and
the HomeData app's default relays, then each found agent's own NIP-65
relays), grouping them by `home.id` when the snapshot carries
`home: {id, name}`, and keeping those whose newest snapshot names the
caller as an owner or a reader (`role`). `home.id` is an opaque string and is compared exactly. A bare-string
`home` is the older name-only form and has no id. When Latest or History
combine agents of one home, devices match on accessory name and room,
because `device_id` differs per agent. Saved
homes live in the wheel's property store, keyed by patron npub. A saved
home the caller does not own is listed without its name or device count.
A peer MCP such as FolioSteward can call `my_homes` for a steward npub
the same way: the answer is the homes that npub owns.

For live data it first checks that the caller owns the home, then
gift-wraps a kind 4361 wake to the agent and waits, up to 60 seconds, for
the snapshot that names that wake. A caller who is not an owner never wakes
the app.

History is whatever unexpired wraps the relays still hold: up to 5 days.
The operator keeps the usual Tollbooth ledgers in Neon and no snapshot
tables.

## Tools

| Tool | Price | What it does |
|---|---|---|
| `homedata_reader_identity` | free | The npub to allowlist in the app; given `agent_npub`, the home's relays |
| `homedata_my_homes` | free | The caller's homes: discovered when a recent snapshot names them as an owner or a reader, plus homes they saved. Paginated |
| `homedata_add_home` | free | Save a home by agent npub or NIP-05. Saving never grants a read |
| `homedata_rename_home` | free | Set the short label for one of the caller's homes |
| `homedata_remove_home` | free | Take an entry off the caller's Homes list, by `home_id` or `agent_npub`. Only that list changes; no snapshot is deleted. The entry returns if it publishes again |
| `homedata_agent_status` | free | Whether the agent is publishing: snapshot times, typical gap, the relays holding the newest, how each relay answered. No readings, devices or owners |
| `homedata_home_status` | metered | A home at a glance for owners and readers: freshness across its agents, device counts, temperature and humidity ranges, active states. Device names only for owners |
| `homedata_latest_snapshot` | metered | The newest snapshot: every device with its readings. Pass `home_id` or `agent_npub` |
| `homedata_list_devices` | metered | Devices without readings, optionally in one room |
| `homedata_live_snapshot` | metered | Ask the publishing agents now and return the newest answer |
| `homedata_snapshot_history` | metered | Each device's numeric readings across the five days the relays keep, merged across agents that share a `home.id` |

`home_status` serves the home's owners and readers; the other metered tools
serve only its owners. Freshness is the home's: each agent's pulse comes
from its own `taken_at` times and typical gap, and the home takes the best,
so a home whose publisher moves from the iPad to the Mac stays live. A call
that finds nothing, a caller the snapshot does not name, or a wake the app does not answer costs
nothing.
The standard Tollbooth tools (balance, credits, npub proof and the rest) come
from `register_standard_tools`.

## Configuration

| Variable | What it is |
|---|---|
| `TOLLBOOTH_NOSTR_OPERATOR_NSEC` | The operator key every Tollbooth MCP boots with. Here it is also the reader key. |
| `TOLLBOOTH_NOSTR_RELAYS` | Optional. Where to look for the agent's relay list; defaults to the DPYC relay set. |

BTCPay credentials arrive through Secure Courier, as on every operator.

## Allowlisting this reader in the app

The agent wraps each snapshot only for the npubs on its allowlist, and
names the home's owners inside it.

1. Call `homedata_reader_identity` and copy `reader_npub`.
2. In the HomeData app, add that npub to the reader allowlist, and your
   own npub to the owners.
3. Call `homedata_live_snapshot` with the app's npub as `agent_npub`. The
   answer shows the app is publishing to this reader.

Removing the npub stops future snapshots. Wraps already on the relays stay
readable until they expire.

## Development

```sh
uv sync --extra dev
uv run ruff check .
uv run pytest
```

The tests run an in-process agent and relays that follow SPEC.md and use the
spec's own example snapshot.

The site in `frontend/` (Vite, React and `@tollbooth-dpyc/web`) is
homedata.tollbooth-dpyc.com: a free Status page, and Home, History, Homes,
Prices, Credits and Profile for a signed-in owner. The header switches
among the homes `my_homes` returns. A signed-in owner with no homes is
shown how to install the HomeData app and which reader npub to allowlist.

```sh
cd frontend
npm ci
npm run dev     # /mcp is proxied to the live operator
npm run build   # tests, typecheck, bundle
```

A push to main that touches `frontend/` deploys it to the Cloudflare Pages
project `homedata-app` through the shared DPYC workflow.

<!-- dpyc-family -->
## Part of Tollbooth DPYC™

This service is one of the Tollbooth DPYC™ family of MCP servers.
Browse them all in the [MCP catalog](https://cafe.tollbooth-dpyc.com/collections/mcps).
The [DPYC Oracle](https://dpyc-oracle.fastmcp.app/mcp) lists the live network with its free `list_services` tool.
