# HomeData — operator

A Tollbooth DPYC™ Operator MCP for HomeData. It reads the encrypted Apple Home
snapshots that [HomeData-agent](https://github.com/lonniev/HomeData-agent)
publishes to Nostr, and serves them to patrons and to peer MCPs such as
FolioSteward, metered over Bitcoin Lightning. It never reaches into the house
and never controls a device.

The event format belongs to the publisher: see
[HomeData-agent's SPEC.md](https://github.com/lonniev/HomeData-agent/blob/main/SPEC.md).

## How it reads

Nothing runs between calls. When a tool is called, the operator:

1. finds the agent's relays from the agent's NIP-65 relay list;
2. asks those relays for the kind 1059 gift wraps addressed to its own npub;
3. opens each one and keeps it only when the seal is signed by the agent's
   npub; then
4. joins the parts into snapshots and returns the newest.

For live data it gift-wraps a kind 4361 wake to the agent and waits, up to
60 seconds, for the snapshot that names that wake.

History is whatever unexpired wraps the relays still hold: up to 5 days.
The operator keeps the usual Tollbooth ledgers in Neon and no snapshot
tables.

## Tools

| Tool | Price | What it does |
|---|---|---|
| `homedata_reader_identity` | free | The npub to allowlist in the app, the home's npub, and its relays |
| `homedata_latest_snapshot` | metered | The newest snapshot: every device with its readings |
| `homedata_list_devices` | metered | Devices without readings, optionally in one room |
| `homedata_live_snapshot` | metered | Ask the app to publish now and return that snapshot |

A call that finds nothing, or a wake the app does not answer, costs nothing.
The standard Tollbooth tools (balance, credits, npub proof and the rest) come
from `register_standard_tools`.

## Configuration

| Variable | What it is |
|---|---|
| `TOLLBOOTH_NOSTR_OPERATOR_NSEC` | The operator key every Tollbooth MCP boots with. Here it is also the reader key. |
| `HOMEDATA_AGENT_NPUB` | The npub the HomeData app shows for its install: the home to read. Public, not a secret. |
| `TOLLBOOTH_NOSTR_RELAYS` | Optional. Where to look for the agent's relay list; defaults to the DPYC relay set. |

BTCPay credentials arrive through Secure Courier, as on every operator.

## Allowlisting this reader in the app

The agent wraps each snapshot only for the npubs on its allowlist.

1. Call `homedata_reader_identity` and copy `reader_npub`.
2. In the HomeData app, add that npub to the reader allowlist.
3. Call `homedata_live_snapshot`. The answer shows the app is publishing to
   this reader.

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

`frontend/` will hold the agent status page.
