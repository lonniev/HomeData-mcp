"""HomeData — Operator MCP that reads one home's Apple Home sensors.

Standard DPYC tools (check_balance, purchase_credits, Secure Courier,
Oracle, pricing, constraints) come from ``register_standard_tools`` in the
tollbooth-dpyc wheel. Only domain tools are defined here.

The HomeData app on a Mac in the house publishes gift-wrapped snapshots to
Nostr for each npub on its allowlist; this operator's npub is one of them.
Nothing runs between calls: a tool asks the relays, opens what is addressed
here, and returns. Its only tables are the wheel's ledgers.

Run locally:
    python -m homedata_mcp.server
"""

from __future__ import annotations

import asyncio
import functools
import logging
import time
from collections.abc import Callable
from typing import Any

from fastmcp import FastMCP
from mcp.types import Icon
from tollbooth.constants import ErrorCode
from tollbooth.credential_templates import CredentialTemplate, FieldSpec
from tollbooth.credential_validators import validate_btcpay_creds
from tollbooth.npub import npub_to_hex
from tollbooth.params import PatronNpub
from tollbooth.runtime import OperatorRuntime, register_standard_tools
from tollbooth.tool_identity import (
    CREATES_REMOTE,
    DELETES,
    READS,
    READS_REMOTE,
    STANDARD_IDENTITIES,
    WRITES,
    ToolIdentity,
)

from homedata_mcp import __version__
from homedata_mcp.config import get_settings
from homedata_mcp.homes import (
    PAGE_DEFAULT,
    PropertyHomes,
    forget_scan_cache,
    freshness,
    home_group_key,
    snapshots_for_home,
)
from homedata_mcp.homes import add_home as save_home
from homedata_mcp.homes import list_homes as gather_homes
from homedata_mcp.homes import remove_home as drop_home
from homedata_mcp.homes import rename_home as relabel_home
from homedata_mcp.reader import HomeReader
from homedata_mcp.relays import NostrRelays
from homedata_mcp.spec import (
    CURRENT_SECONDS,
    HISTORY_SECONDS,
    OWNER,
    READER,
    Snapshot,
    device_summary,
    epoch,
    in_room,
    merge_devices,
    publish_count,
    report_times,
    series,
    summarize,
    typical_gap,
)

logger = logging.getLogger(__name__)

REPO_URL = "https://github.com/lonniev/HomeData-mcp"
SPEC_URL = "https://github.com/lonniev/HomeData-agent/blob/main/SPEC.md"

mcp = FastMCP(
    "homedata-mcp",
    version=__version__,
    website_url=REPO_URL,
    icons=[Icon(src="https://tollbooth-dpyc.com/dpyc-logo.png", mimeType="image/png")],
    instructions=(
        "HomeData — the sensors of an Apple Home, read from encrypted Nostr "
        "snapshots. Monetized via Tollbooth DPYC Bitcoin Lightning "
        "micropayments.\n\n"
        "## What this is for\n"
        "The HomeData app on a Mac in the house publishes a snapshot of every "
        "HomeKit accessory to Nostr, gift-wrapped to each npub on its "
        "allowlist. This operator is one of those readers. It never reaches "
        "into the house and never controls a device.\n\n"
        "## Tools\n"
        "homedata_reader_identity (free) names this reader's npub, which the "
        "app must allowlist. homedata_my_homes (free) lists the homes whose "
        "snapshots name the caller as an owner or a reader, plus homes they saved. "
        "homedata_add_home, homedata_remove_home and homedata_rename_home "
        "(free) keep that saved list; saving a home never grants a read. "
        "homedata_home_status (metered) is a home at a glance for its owners "
        "and readers: freshness keyed to the home, its agents, device counts, "
        "temperature and humidity ranges and open/detected states; only owners "
        "also get device names. "
        "homedata_agent_status (free) says whether a "
        "home's agent is publishing: when, how often and on which relays, "
        "with no readings. The metered tools take the home's agent_npub: "
        "homedata_latest_snapshot returns the newest snapshot; "
        "homedata_list_devices lists devices, optionally in one room; "
        "homedata_live_snapshot asks the app to publish now and returns that "
        "snapshot; homedata_snapshot_history returns each device's numeric "
        "readings across the window, for charts. Each serves only the npubs the app lists as the home's "
        "owners. History is what the relays "
        "still hold: up to 5 days. A call that finds nothing costs nothing.\n\n"
        f"The event format: {SPEC_URL}\n\n"
        "Every tool that takes an npub needs your connection to prove it: "
        "call homedata_request_npub_proof, reply to the DM, then call "
        "homedata_receive_npub_proof(patron_npub, nonce) once. Your connection "
        "then holds the npub; pass only npub."
    ),
)

# Frozen UUIDs — minted once at tool birth and never changed.
READER_IDENTITY_UUID = "9ee0d40e-01c0-439f-8119-b3813e7f8825"
LATEST_SNAPSHOT_UUID = "9ecefc16-9bb8-419f-8685-b8007128b5e2"
LIST_DEVICES_UUID = "d5023c2e-a8ce-4e45-8409-8a5a532c5ed7"
LIVE_SNAPSHOT_UUID = "e6742270-5829-4920-be7f-388ff0e7057c"
AGENT_STATUS_UUID = "95b5de9a-abce-4704-beba-cfd888eccd8d"
SNAPSHOT_HISTORY_UUID = "270333ea-9b4a-450e-b5f2-2bf90c9bb5d0"
MY_HOMES_UUID = "bd6e49b0-62df-452f-9b1b-97c221f20a7b"
ADD_HOME_UUID = "c3738ced-51f2-41d7-95cf-66c2efff205b"
REMOVE_HOME_UUID = "40f62c87-1994-43fe-bac6-91424ba32cd4"
RENAME_HOME_UUID = "f010e8df-5545-4a15-b2c5-f17859fa24ac"
HOME_STATUS_UUID = "dcbd28b9-280d-4a2d-804e-9f1304fd0179"

_DOMAIN_TOOLS = [
    ToolIdentity(
        tool_id=READER_IDENTITY_UUID,
        capability="reader_identity",
        category="free",
        title="Reader identity",
        behavior=READS,
        intent="Name the npub the HomeData app must allowlist, and the home it reads",
    ),
    ToolIdentity(
        tool_id=LATEST_SNAPSHOT_UUID,
        capability="latest_snapshot",
        category="read",
        title="Latest snapshot",
        behavior=READS_REMOTE,
        intent="Return the newest whole-home snapshot",
    ),
    ToolIdentity(
        tool_id=LIST_DEVICES_UUID,
        capability="list_devices",
        category="read",
        title="List devices",
        behavior=READS_REMOTE,
        intent="List the home's devices, optionally in one room",
    ),
    ToolIdentity(
        tool_id=LIVE_SNAPSHOT_UUID,
        capability="live_snapshot",
        category="read",
        title="Live snapshot",
        behavior=CREATES_REMOTE,
        intent="Ask the HomeData app to publish now and return that snapshot",
    ),
    ToolIdentity(
        tool_id=AGENT_STATUS_UUID,
        capability="agent_status",
        category="free",
        title="Agent status",
        behavior=READS_REMOTE,
        intent="Say whether a home's HomeData agent is publishing: when, how often and where, with no readings",
    ),
    ToolIdentity(
        tool_id=SNAPSHOT_HISTORY_UUID,
        capability="snapshot_history",
        category="read",
        title="Snapshot history",
        behavior=READS_REMOTE,
        intent="Return each device's numeric readings across the snapshots the relays still hold",
    ),
    ToolIdentity(
        tool_id=HOME_STATUS_UUID,
        capability="home_status",
        category="read",
        title="Home status",
        behavior=READS_REMOTE,
        intent="A home at a glance for its owners and readers: freshness, agents, counts, ranges and states",
    ),
    ToolIdentity(
        tool_id=MY_HOMES_UUID,
        capability="my_homes",
        category="free",
        title="My homes",
        behavior=READS_REMOTE,
        intent="List the homes whose snapshots name the caller as an owner or a reader, plus homes they saved",
    ),
    ToolIdentity(
        tool_id=ADD_HOME_UUID,
        capability="add_home",
        category="free",
        title="Add home",
        behavior=WRITES,
        intent="Save a home's agent npub on this patron's list; saving never grants a read",
    ),
    ToolIdentity(
        tool_id=REMOVE_HOME_UUID,
        capability="remove_home",
        category="free",
        title="Remove home",
        behavior=DELETES,
        intent="Take a home off this patron's Homes list without deleting snapshots; it returns if it publishes again",
    ),
    ToolIdentity(
        tool_id=RENAME_HOME_UUID,
        capability="rename_home",
        category="free",
        title="Rename home",
        behavior=WRITES,
        intent="Set the short label for one of this patron's homes",
    ),
]

TOOL_REGISTRY: dict[str, ToolIdentity] = {ti.tool_id: ti for ti in _DOMAIN_TOOLS}

runtime = OperatorRuntime(
    tool_registry={**STANDARD_IDENTITIES, **TOOL_REGISTRY},
    operator_credential_template=CredentialTemplate(
        service="homedata-operator",
        version=1,
        description="Operator credentials for BTCPay Lightning payments",
        fields={
            "btcpay_host": FieldSpec(
                required=True, sensitive=True,
                description="The URL of your BTCPay Server instance (e.g. https://btcpay.example.com).",
            ),
            "btcpay_api_key": FieldSpec(
                required=True, sensitive=True,
                description="Your BTCPay Server API key. Generate one under Account > Manage Account > API Keys.",
            ),
            "btcpay_store_id": FieldSpec(
                required=True, sensitive=True,
                description="Your BTCPay Store ID. Find it under Stores > Settings > General.",
            ),
        },
    ),
    operator_credential_greeting=(
        "Hi — I'm HomeData, an MCP service that reads a home's sensors from "
        "encrypted Nostr snapshots. You (or your AI agent) requested a "
        "credential channel."
    ),
    service_name="HomeData",
    credential_validator=validate_btcpay_creds,
    holder_auth_url="https://homedata-mcp.fastmcp.app",
)

tool = register_standard_tools(
    mcp,
    "homedata",
    runtime,
    service_name="homedata-mcp",
    service_version=__version__,
)

#: Longest look back a caller may ask for: the life of a wrap.
MAX_WITHIN_HOURS = HISTORY_SECONDS / 3600
#: Longest a live snapshot waits for the app to answer.
MAX_WAIT_SECONDS = 60
#: Newest wraps read to learn a home's current owners before waking it.
OWNER_CHECK_WRAPS = 10
#: Longest relay-written reason passed on.
REASON_MAX = 200
NOT_RUNNING = "is the HomeData app running and is this reader on its allowlist?"
#: Most points a history series carries: one every 25 minutes over 5 days.
HISTORY_POINTS = 288
#: The app was woken and did not publish in time. The wheel has no code for
#: that: it maps every ValueError to tool_input_invalid, which this is not.
APP_TIMEOUT = "app_timeout"


class AppTimeout(Exception):
    """The HomeData app did not answer a live wake before the wait ran out."""


def metered(tool_id: str) -> Callable:
    """Debit, refund on raise, and give a silent app its own error code.

    ``paid_tool`` refunds any raise, then labels a ``ValueError`` as
    ``tool_input_invalid``. A wake the app never answers is not bad input, so
    the body raises :class:`AppTimeout` and this wrapper names it
    ``app_timeout``. Input mistakes stay ``ValueError`` and keep
    ``tool_input_invalid``. ``catch_errors=False`` lets those raises reach
    here after the refund.
    """

    def decorator(fn: Callable) -> Callable:
        paid = runtime.paid_tool(tool_id, catch_errors=False)(fn)

        @functools.wraps(fn)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            try:
                return await paid(*args, **kwargs)
            except AppTimeout as exc:
                return {"success": False, "error_code": APP_TIMEOUT, "error": str(exc)}
            except ValueError as exc:
                return {"success": False, "error_code": ErrorCode.TOOL_INPUT_INVALID, "error": str(exc)}
            except Exception:
                logger.exception("Tool %s failed", tool_id)
                return {
                    "success": False,
                    "error_code": ErrorCode.TOOL_EXECUTION_FAILED,
                    "error": "Tool execution failed. Check operator logs.",
                }

        wrapper._tool_id = tool_id  # type: ignore[attr-defined]
        return wrapper

    return decorator


def operator_nsec() -> str:
    """This operator's nsec hex: the reader key."""
    nsec_hex = runtime._get_nsec_hex()
    if not nsec_hex:
        raise ValueError("operator nsec is not available; cannot open snapshots")
    return nsec_hex


def relay_io() -> NostrRelays:
    return NostrRelays(get_settings().tollbooth_nostr_relays)


def homes_store() -> PropertyHomes:
    return PropertyHomes(runtime)


def reader(agent_npub: str) -> HomeReader:
    """A reader for one agent, keyed by this operator's nsec."""
    return reader_hex(npub_to_hex(agent_npub.strip()))


def reader_hex(agent_hex: str) -> HomeReader:
    """A reader for one agent hex, keyed by this operator's nsec."""
    return HomeReader(agent_hex=agent_hex, reader_private_hex=operator_nsec(), io=relay_io())


async def _proven(npub: str) -> dict[str, Any] | None:
    """Proof gate for the free home-list tools. Tests mock ``require_caller_proof``."""
    if not npub:
        return {"success": False, "error": "npub is required. Pass your Nostr public key (npub1...)."}
    return await runtime.require_caller_proof(npub)


def _newest_for(snaps: list[Snapshot], npub: str, roles: frozenset[str]) -> tuple[Snapshot, str]:
    """The newest snapshot and the caller's role in it, when that role is in
    ``roles``; else ValueError, which refunds.

    Owners and readers come from the newest snapshot, so removing one in the
    app also stops that npub reading the older ones.
    """
    if not snaps:
        raise ValueError(f"no snapshot from this home in that time; {NOT_RUNNING}")
    role = snaps[0].role_of(npub_to_hex(npub))
    if role not in roles:
        who = "an owner" if roles == {OWNER} else "an owner or a reader"
        raise ValueError(f"this npub is not {who} of that home; add it in the HomeData app")
    return snaps[0], role


def _for_owner(snaps: list[Snapshot], npub: str) -> Snapshot:
    """The newest snapshot, when the caller is one of its owners; else ValueError, which refunds."""
    return _newest_for(snaps, npub, frozenset({OWNER}))[0]


async def _owned(within_hours: float, npub: str, *, agent_npub: str = "", home_id: str = "") -> list[Snapshot]:
    """The home's snapshots in the window, newest first, for one of its owners.

    Snapshots that share a ``home.id`` are unified across agents. Older
    snapshots with no home id stay grouped by agent npub.
    """
    if not 0 < within_hours <= MAX_WITHIN_HOURS:
        raise ValueError(f"within_hours must be more than 0 and at most {MAX_WITHIN_HOURS:g}")
    snaps, _agents = await snapshots_for_home(
        io=relay_io(), reader_private_hex=operator_nsec(),
        home_id=home_id, agent_npub=agent_npub, within_seconds=within_hours * 3600)
    _for_owner(snaps, npub)
    return snaps


async def _current(within_hours: float, npub: str, *, agent_npub: str = "", home_id: str = "") -> list[Snapshot]:
    """The reports that make up the home as it is now, for one of its owners.

    The home must have reported within ``within_hours``. A device that has
    not changed since has an older report, so the day before is read too.
    """
    snaps = await _owned(max(within_hours, CURRENT_SECONDS / 3600), npub, agent_npub=agent_npub, home_id=home_id)
    if epoch(snaps[0].taken_at) < time.time() - within_hours * 3600:
        raise ValueError(f"no snapshot from this home in that time; {NOT_RUNNING}")
    return snaps


# ---------------------------------------------------------------------------
# Free tools
# ---------------------------------------------------------------------------


@tool
async def reader_identity(agent_npub: str = "") -> dict[str, Any]:
    """Name this reader's npub, which the HomeData app must allowlist.

    Free. Given a home's ``agent_npub``, also lists the relays its NIP-65
    list names; ``agent_relays`` is empty, with a reason, when that list
    cannot be found.

    Args:
        agent_npub: The npub the HomeData app shows for its install.
    """
    out: dict[str, Any] = {"reader_npub": runtime.operator_npub(), "spec": SPEC_URL}
    if agent_npub.strip():
        try:
            out["agent_relays"] = await reader(agent_npub).relays()
        except ValueError as exc:  # NoRelays, or an npub that does not decode
            out["agent_relays"] = []
            out["note"] = str(exc)
    return out


@tool
async def agent_status(agent_npub: str) -> dict[str, Any]:
    """Whether a home's HomeData agent is publishing: when, how often, and where.

    Free, and safe to show anyone. The snapshots addressed to this reader
    are opened only to check they are the agent's and to time them; no
    reading, device, room, home name or owner leaves this tool.

    Returns the agent's relays (its NIP-65 list), how many snapshots the
    relays still hold (up to 5 days, as many as each relay returns), the
    time of each as epoch seconds newest first, the newest and oldest as
    ISO-8601, the typical gap between them in seconds, and which relays
    returned the newest publish. ``relay_answers`` says how each relay
    answered: ``answered``, ``partial`` (still sending when time ran out),
    ``refused`` or ``unreachable``, with the reason. ``relays`` is empty,
    with a ``note``, when the agent has published no relay list.

    Args:
        agent_npub: The npub the HomeData app shows for its install.
    """
    try:
        found = await reader(agent_npub).presence(HISTORY_SECONDS)
    except ValueError as exc:  # NoRelays, or an npub that does not decode
        return {"relays": [], "snapshots": 0, "times": [], "note": str(exc)}
    snaps = found.snapshots
    times = report_times(snaps)
    out: dict[str, Any] = {"relays": found.relays, "snapshots": publish_count(snaps), "times": times,
                           "typical_gap_seconds": typical_gap(times),
                           "relay_answers": {url: {"state": a.state, "reason": a.reason[:REASON_MAX]}
                                             for url, a in found.answers.items()}}
    if snaps:
        out |= {"newest_at": snaps[0].taken_at, "oldest_at": snaps[-1].taken_at,
                "newest_on": found.newest_on()}
    return out


@tool
async def my_homes(limit: int = PAGE_DEFAULT, offset: int = 0, npub: PatronNpub = "") -> dict[str, Any]:
    """The homes this patron owns, plus homes they saved.

    Free. Discovery opens the wraps addressed to this reader, groups them by
    the opaque ``home.id`` in each snapshot (or by the agent npub when that
    id is absent), and keeps a home only when its newest snapshot names the
    caller as an owner or a reader (``role``; ``owned`` is role == owner).
    ``agent_npub`` is the home's newest publisher and ``publishing`` the
    home's pulse across its agents. ``agent_location`` is where that publisher
    runs, as its sealed snapshot says (None when the owner does not share it,
    and for a saved home the snapshot does not name the caller); it never
    leaves through the free ``agent_status``. Snapshots from several agents that carry the same
    ``home.id`` are one home. A saved home the caller does not own is listed
    without its name or device count. Saving never grants a read: every
    metered tool still checks the snapshot's owners.

    Scan bound: wraps from the last 5 days on the bootstrap relays and the
    HomeData app's default relays, at most 3000 wraps, then each found
    agent's own NIP-65 relays. A home whose wraps never reach those relays
    appears after ``add_home``. Results are cached for 60 seconds.

    Args:
        limit: Page size, 1 to 50.
        offset: Homes to skip.
    """
    if err := await _proven(npub):
        return err
    try:
        return await gather_homes(
            io=relay_io(), reader_private_hex=operator_nsec(), store=homes_store(),
            npub=npub, caller_hex=npub_to_hex(npub), limit=limit, offset=offset)
    except ValueError as exc:
        return {"success": False, "error": str(exc)}


@tool
async def add_home(agent_npub: str, label: str = "", npub: PatronNpub = "") -> dict[str, Any]:
    """Save a home on this patron's list, by the agent's npub or NIP-05.

    Free. Saving never grants a read. The home's snapshots must still name
    the caller as an owner before Home or History will serve it.

    Args:
        agent_npub: The npub the HomeData app shows, or the agent's NIP-05.
        label: A short name for the switcher; empty keeps the home's own name.
    """
    if err := await _proven(npub):
        return err
    try:
        saved = await save_home(homes_store(), npub, agent_npub, label, io=relay_io(),
                                reader_private_hex=operator_nsec(), caller_hex=npub_to_hex(npub))
    except ValueError as exc:
        return {"success": False, "error": str(exc)}
    forget_scan_cache()
    return saved


@tool
async def remove_home(agent_npub: str = "", home_id: str = "", npub: PatronNpub = "") -> dict[str, Any]:
    """Take a home off this patron's Homes list, and drop its bookmark.

    Free. Name the entry by its ``home_id``, or by ``agent_npub`` (the
    agent's npub or NIP-05) for an entry without one or a saved home. Only
    this patron's list changes: no snapshot is deleted, and snapshots still
    expire on their own after 5 days. The entry comes back if it publishes
    again after the removal, unless it has folded into another home.

    Args:
        agent_npub: The npub the HomeData app shows, or the agent's NIP-05.
        home_id: The opaque ``home.id`` from my_homes, when the home has one.
    """
    if err := await _proven(npub):
        return err
    try:
        dropped = await drop_home(homes_store(), npub, agent_npub, io=relay_io(),
                                  reader_private_hex=operator_nsec(), caller_hex=npub_to_hex(npub),
                                  home_id=home_id)
    except ValueError as exc:
        return {"success": False, "error": str(exc)}
    forget_scan_cache()
    return dropped


@tool
async def rename_home(agent_npub: str, label: str, npub: PatronNpub = "") -> dict[str, Any]:
    """Set the short label for one of this patron's homes.

    Free. A discovered home that was not saved is saved by renaming it.

    Args:
        agent_npub: The npub the HomeData app shows, or the agent's NIP-05.
        label: The short name to show.
    """
    if err := await _proven(npub):
        return err
    try:
        renamed = await relabel_home(homes_store(), npub, agent_npub, label)
    except ValueError as exc:
        return {"success": False, "error": str(exc)}
    return renamed


# ---------------------------------------------------------------------------
# Metered tools — home_status serves the home's owners and readers; the rest
# serve only its owners, as its snapshots name them
# ---------------------------------------------------------------------------


@tool
@runtime.paid_tool(HOME_STATUS_UUID)
async def home_status(home_id: str = "", agent_npub: str = "", npub: PatronNpub = "") -> dict[str, Any]:
    """A home at a glance, for a status badge: is it publishing, and is anything wrong.

    Served to the npubs the home's newest snapshot names as owners or
    readers; nothing found, or anyone else, costs nothing. Freshness is the
    home's, across every agent publishing its ``home.id``, timed by each
    snapshot's own ``taken_at``: ``publishing`` is live, late or silent
    for the best agent, and ``agents`` lists each one newest first. The
    summary merges the newest snapshot of each agent (devices matched by
    accessory and room): device counts, temperature and humidity ranges, and
    how many contact, motion, occupancy, leak and smoke sensors are active.
    Only owners get ``summary.attention``, the devices that need a look
    by name and room. Looks back 5 days. A caller should cache the answer
    for a few minutes rather than poll.

    Args:
        home_id: The opaque ``home.id`` from my_homes, when the home has one.
        agent_npub: The agent's npub or NIP-05, for a home without an id.
    """
    snaps, agents = await snapshots_for_home(
        io=relay_io(), reader_private_hex=operator_nsec(),
        home_id=home_id, agent_npub=agent_npub, within_seconds=HISTORY_SECONDS)
    newest, role = _newest_for(snaps, npub, frozenset({OWNER, READER}))
    current = sorted((s for own in agents.values() for s in own), key=lambda s: epoch(s.taken_at), reverse=True)
    pulse = freshness(agents, time.time())
    return {"key": home_group_key(newest.home_id, pulse["agents"][0]["agent_npub"]),
            "home_id": newest.home_id, "home": newest.home, "role": role,
            **pulse, "summary": summarize(merge_devices(current), names=role == OWNER)}


@tool
@runtime.paid_tool(LATEST_SNAPSHOT_UUID)
async def latest_snapshot(agent_npub: str = "", home_id: str = "", within_hours: float = 1,
                          npub: PatronNpub = "") -> dict[str, Any]:
    """The newest whole-home snapshot: every device with its readings.

    Readings are HomeKit characteristics as the app saw them; each has a
    HAP ``characteristic_type``, a value, a unit and an ``observed_at``; one
    that changed in its device's newest report also has ``previous``.
    Only the home's owners are served. Nothing found, or a caller who is not
    an owner, costs nothing. Snapshots from several agents that carry the
    same ``home.id`` are one home. Devices are matched across agents by
    accessory name and room, not ``device_id``, and the newest reading of
    each is served.

    Args:
        agent_npub: The npub the HomeData app shows for its install.
        home_id: The opaque ``home.id`` from the snapshot, when it has one.
        within_hours: How recently the home must have reported, up to 120
            (5 days). Devices that have not changed since are included.
    """
    snaps = await _current(within_hours, npub, agent_npub=agent_npub, home_id=home_id)
    return snaps[0].as_dict() | {"devices": merge_devices(snaps)}


@tool
@runtime.paid_tool(LIST_DEVICES_UUID)
async def list_devices(agent_npub: str = "", home_id: str = "", room: str = "", within_hours: float = 1,
                       npub: PatronNpub = "") -> dict[str, Any]:
    """The home's devices from the newest snapshot, without their readings:
    room, model, whether each is reachable, and its battery. Owners only.

    Args:
        agent_npub: The npub the HomeData app shows for its install.
        home_id: The opaque ``home.id`` from the snapshot, when it has one.
        room: Only devices in this room (any case). Omit for all.
        within_hours: How recently the home must have reported, up to 120.
    """
    snaps = await _current(within_hours, npub, agent_npub=agent_npub, home_id=home_id)
    snap = snaps[0]
    return {"taken_at": snap.taken_at, "home": snap.home,
            "home_id": snap.home_id,
            "devices": [device_summary(d) for d in in_room(merge_devices(snaps), room)]}


@tool
@runtime.paid_tool(SNAPSHOT_HISTORY_UUID)
async def snapshot_history(agent_npub: str = "", home_id: str = "", within_hours: float = MAX_WITHIN_HOURS,
                           npub: PatronNpub = "") -> dict[str, Any]:
    """Each device's numeric readings across the snapshots the relays still
    hold, for charting. Owners only; nothing found costs nothing.

    A series is one reading of one device, its points ``[epoch, value]``
    oldest first, at most 288 of them spread evenly. True/false readings
    are 1/0; text readings are left out. Snapshots from several agents that
    carry the same ``home.id`` are merged, matching devices by accessory
    name and room rather than ``device_id``.

    Args:
        agent_npub: The npub the HomeData app shows for its install.
        home_id: The opaque ``home.id`` from the snapshot, when it has one.
        within_hours: How far back to look, up to 120 (5 days).
    """
    snaps = await _owned(within_hours, npub, agent_npub=agent_npub, home_id=home_id)
    return {"home": snaps[0].home, "home_id": snaps[0].home_id, "snapshots": publish_count(snaps),
            "oldest_at": snaps[-1].taken_at,
            "newest_at": snaps[0].taken_at, "devices": series(snaps, HISTORY_POINTS)}


@tool
@metered(LIVE_SNAPSHOT_UUID)
async def live_snapshot(agent_npub: str = "", home_id: str = "", wait_seconds: int = 30,
                        npub: PatronNpub = "") -> dict[str, Any]:
    """Ask the HomeData app to read every accessory now, and return the home
    from the Device Reports that answer within the wait, merged with the
    reports already held. It never waits for every device. Owners only: the
    newest report must name the caller before the app is woken. An app that
    does not answer in time costs nothing.

    When several agents publish the same ``home.id``, each is asked and the
    newest answer is served.

    Args:
        agent_npub: The npub the HomeData app shows for its install.
        home_id: The opaque ``home.id`` from the snapshot, when it has one.
        wait_seconds: How long to wait for the answer, up to 60.
    """
    if not 0 < wait_seconds <= MAX_WAIT_SECONDS:
        raise ValueError(f"wait_seconds must be more than 0 and at most {MAX_WAIT_SECONDS}")
    snaps, agents = await snapshots_for_home(
        io=relay_io(), reader_private_hex=operator_nsec(),
        home_id=home_id, agent_npub=agent_npub, within_seconds=HISTORY_SECONDS)
    _for_owner(snaps, npub)
    answers = [snap for answered in await asyncio.gather(*(reader_hex(agent).wake(wait_seconds) for agent in agents))
               for snap in answered]
    if not answers:
        raise AppTimeout(f"the HomeData app did not answer; {NOT_RUNNING}")
    answers.sort(key=lambda s: s.taken_at, reverse=True)
    newest = _for_owner(answers, npub)
    # Whatever answered within the wait, merged with the reports already held:
    # a device that has not answered yet shows its newest held report.
    merged = sorted(answers + snaps, key=lambda s: s.taken_at, reverse=True)
    return newest.as_dict() | {"devices": merge_devices(merged)}


def main() -> None:
    """Main entry point for the server."""
    from tollbooth import validate_operator_tools

    missing = validate_operator_tools(mcp, "homedata")
    if missing:
        import sys

        print(f"\u26a0 Missing base-catalog tools: {', '.join(missing)}", file=sys.stderr)
    mcp.run()


if __name__ == "__main__":
    main()
