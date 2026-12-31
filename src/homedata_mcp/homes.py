"""A patron's homes: discovered from snapshots, plus bookmarks they saved.

The reader already receives every home's gift wraps. Discovery opens those
wraps, groups them by the agent that sealed them, and keeps a home only when
its newest snapshot names the caller as an owner or a reader. A saved
bookmark never grants a read: owners and readers still come from the snapshot.

Bookmarks live in the wheel's property store (``actor_properties``), keyed
by patron npub. The declared patron properties cannot hold an npub list
(text is 200 characters; a list item is 40), so this module writes one
JSON row of its own through ``PropertyStore``.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any

from pynostr.key import PublicKey  # type: ignore[import-untyped]
from tollbooth.runtime import resolve_npub

from homedata_mcp import giftwrap
from homedata_mcp.reader import HomeReader, NoRelays, RelayIO
from homedata_mcp.spec import (
    HISTORY_SECONDS,
    OWNER,
    SNAPSHOT_KIND,
    Snapshot,
    assemble,
    device_key,
    epoch,
    home_group_key,
    merge_devices,
    report_times,
    typical_gap,
)

#: Property-store row for one patron's saved homes. Not a declared patron
#: property: ``get_my_properties`` will not list it.
HOMES_PROPERTY = "homedata_homes"

#: Relays the HomeData app publishes to until its owner changes them. Discovery
#: asks these as well as the bootstrap set, so a home on the app defaults is
#: found even when those defaults are not the operator's bootstrap relays.
APP_DEFAULT_RELAYS = (
    "wss://relay.tollbooth-dpyc.org",
    "wss://relay.primal.net",
    "wss://offchain.pub",
)

#: Newest wraps opened in one discovery scan.
WRAP_SCAN_LIMIT = 3000
#: Reports kept per device, per home: a subset of the history the relays hold.
REPORTS_PER_DEVICE = 1500
#: Saved homes one patron may keep.
MAX_SAVED = 50
#: A saved label, in characters.
MAX_LABEL = 80
PAGE_DEFAULT = 20
PAGE_MAX = 50
PROFILE_KIND = 0
DEFAULT_GAP_SECONDS = 300

_held: dict[str, HeldReports] = {}


def hex_to_npub(hex_pubkey: str) -> str:
    return PublicKey(bytes.fromhex(hex_pubkey)).bech32()


def publishing(now: float, newest: int | None, gap: int | None) -> str:
    """``live``, ``late`` or ``silent``, as the Status page's pulse."""
    if newest is None:
        return "silent"
    interval = gap if gap and gap > 0 else DEFAULT_GAP_SECONDS
    age = now - newest
    if age <= 2 * interval + 60:
        return "live"
    if age <= 6 * interval:
        return "late"
    return "silent"


#: Pulses, best first.
PULSES = ("live", "late", "silent")


def freshness(agents: dict[str, list[Snapshot]], now: float) -> dict[str, Any]:
    """How a home is publishing, keyed to the home rather than to one agent.

    ``agents`` maps each agent hex to its snapshots of this home, newest
    agent first and each list newest first. An agent's pulse comes from its
    own ``taken_at`` times (inside the sealed rumor, never a wrap's
    ``created_at``) and its own typical gap, so a Mac and an iPad publishing
    one home do not halve each other's interval. The home takes the newest
    time and the best pulse of any agent: a home whose publisher moves from
    the iPad to the Mac stays live.
    """
    rows = []
    for agent_hex, snaps in agents.items():
        times = report_times(snaps)
        gap = typical_gap(times)
        rows.append({"agent_npub": hex_to_npub(agent_hex),
                     "platform": snaps[0].agent.get("platform"), "version": snaps[0].agent.get("version"),
                     "last_snapshot_at": snaps[0].taken_at, "typical_gap_seconds": gap,
                     "publishing": publishing(now, times[0], gap)})
    best = min((PULSES.index(r["publishing"]) for r in rows), default=PULSES.index("silent"))
    return {"last_snapshot_at": rows[0]["last_snapshot_at"] if rows else None,
            "typical_gap_seconds": rows[0]["typical_gap_seconds"] if rows else None,
            "publishing": PULSES[best], "agents": rows}


def page_of(rows: list[dict[str, Any]], limit: int, offset: int) -> dict[str, Any]:
    size = max(1, min(int(limit), PAGE_MAX))
    skip = max(0, int(offset))
    return {"total": len(rows), "limit": size, "offset": skip, "homes": rows[skip:skip + size]}


def clean_label(label: str) -> str:
    text = label.strip()
    if len(text) > MAX_LABEL:
        raise ValueError(f"a label is at most {MAX_LABEL} characters")
    if any(ord(c) < 32 for c in text):
        raise ValueError("a label cannot contain control characters")
    return text


def resolve_agent(agent: str) -> str:
    """An agent npub, from an npub or a NIP-05 address."""
    return resolve_npub(agent.strip())


#: Hidden entries one patron may keep. Older ones fall off first; a hidden
#: entry whose snapshots have expired (5 days) hides nothing any more.
MAX_HIDDEN = 200


def _hidden_rows(raw: Any) -> list[dict[str, Any]]:
    if not isinstance(raw, list):
        return []
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in raw:
        if not isinstance(item, dict):
            continue
        key = item.get("key")
        removed_at = item.get("removed_at")
        if not isinstance(key, str) or not key or key in seen:
            continue
        if isinstance(removed_at, bool) or not isinstance(removed_at, int | float):
            continue
        seen.add(key)
        seen_at = item.get("seen_at")
        if isinstance(seen_at, bool) or not isinstance(seen_at, int | float):
            seen_at = None
        out.append({"key": key, "removed_at": float(removed_at), "seen_at": seen_at})
    return out[-MAX_HIDDEN:]


def split_record(raw: Any) -> tuple[list[dict[str, str]], list[dict[str, Any]]]:
    """``(saved, hidden)`` from the stored row.

    The row was a plain list of saved homes; it is now
    ``{"saved": [...], "hidden": [...]}``. Both forms read.
    """
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            return [], []
    if isinstance(raw, dict):
        return _saved_rows(raw.get("saved")), _hidden_rows(raw.get("hidden"))
    return _saved_rows(raw), []


def _saved_rows(raw: Any) -> list[dict[str, str]]:
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            return []
    if not isinstance(raw, list):
        return []
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in raw:
        if not isinstance(item, dict):
            continue
        npub = item.get("agent_npub")
        if not isinstance(npub, str):
            continue
        try:
            npub = resolve_npub(npub)
        except ValueError:
            continue
        if npub in seen:
            continue
        seen.add(npub)
        label = item.get("label")
        out.append({"agent_npub": npub, "label": label.strip() if isinstance(label, str) else ""})
    return out[:MAX_SAVED]


class MemoryHomes:
    """In-process bookmarks and hidden entries, for tests."""

    def __init__(self) -> None:
        self.rows: dict[str, list[dict[str, str]]] = {}
        self.hidden: dict[str, list[dict[str, Any]]] = {}

    async def load(self, npub: str) -> list[dict[str, str]]:
        return [dict(r) for r in self.rows.get(npub, [])]

    async def save(self, npub: str, homes: list[dict[str, str]]) -> None:
        self.rows[npub] = [dict(r) for r in homes]

    async def load_hidden(self, npub: str) -> list[dict[str, Any]]:
        return [dict(r) for r in self.hidden.get(npub, [])]

    async def save_hidden(self, npub: str, hidden: list[dict[str, Any]]) -> None:
        self.hidden[npub] = [dict(r) for r in hidden]


class PropertyHomes:
    """Bookmarks and hidden entries in the wheel's property store, one row per patron."""

    def __init__(self, runtime: Any) -> None:
        self.runtime = runtime

    async def _record(self, npub: str) -> tuple[list[dict[str, str]], list[dict[str, Any]]]:
        stored = await (await self.runtime.property_store()).values(npub)
        return split_record(stored.get(HOMES_PROPERTY, ([], ""))[0])

    async def _write(self, npub: str, saved: list[dict[str, str]], hidden: list[dict[str, Any]]) -> None:
        store = await self.runtime.property_store()
        if saved or hidden:
            await store.set(npub, HOMES_PROPERTY, {"saved": saved, "hidden": hidden})
        else:
            await store.clear(npub, HOMES_PROPERTY)

    async def load(self, npub: str) -> list[dict[str, str]]:
        return (await self._record(npub))[0]

    async def save(self, npub: str, homes: list[dict[str, str]]) -> None:
        await self._write(npub, homes, (await self._record(npub))[1])

    async def load_hidden(self, npub: str) -> list[dict[str, Any]]:
        return (await self._record(npub))[1]

    async def save_hidden(self, npub: str, hidden: list[dict[str, Any]]) -> None:
        await self._write(npub, (await self._record(npub))[0], hidden)


async def discovery_relays(io: RelayIO) -> list[str]:
    """Where to look for wraps before any agent is known."""
    found = list(await io.bootstrap())
    for url in APP_DEFAULT_RELAYS:
        if url not in found:
            found.append(url)
    return found


def _open_scan(wraps: list[dict[str, Any]], reader_private_hex: str,
               since: float) -> list[tuple[str, dict[str, Any], int]]:
    """(agent, rumor, wrap created_at) for each wrap addressed here since ``since``."""
    opened = []
    for event in wraps:
        try:
            author, rumor = giftwrap.unwrap_any(event, reader_private_hex)
        except giftwrap.Unreadable:
            continue
        created = event.get("created_at")
        if not isinstance(created, int):
            created = int(rumor.get("created_at", 0))
        if rumor.get("kind") != SNAPSHOT_KIND or created < since:
            continue
        opened.append((author, rumor, created))
    return opened


@dataclass
class HeldReports:
    """Device Reports this process has fetched for one reader, by rumor id.

    Each is kept with the agent that sealed it and its wrap's ``created_at``.
    """

    reports: dict[str, tuple[str, Snapshot, int]] = field(default_factory=dict)
    #: The newest wrap ``created_at`` fetched so far; the next fetch starts there.
    newest: int | None = None


def _merge(held: HeldReports, opened: list[tuple[str, dict[str, Any], int]]) -> None:
    by_rumor: dict[str, tuple[str, dict[str, Any], int]] = {}
    for author, rumor, created in opened:
        if isinstance(rumor.get("id"), str):
            by_rumor[rumor["id"]] = (author, rumor, created)
    for report in assemble([rumor for _, rumor, _ in by_rumor.values()]):
        author, _, created = by_rumor[report.report_id]
        held.reports[report.report_id] = (author, report, created)


def _keep_subset(held: HeldReports, window_start: float) -> None:
    """Drop reports older than the relay window, then all but the newest few per device."""
    kept: dict[str, tuple[str, Snapshot, int]] = {}
    per_device: dict[tuple[str, str, str], int] = {}
    fresh = [(rid, item) for rid, item in held.reports.items() if item[2] >= window_start]
    for rid, item in sorted(fresh, key=lambda x: epoch(x[1][1].taken_at), reverse=True):
        author, report, _ = item
        key = (report.home_id or author, *device_key(report.devices[0]))
        count = per_device.get(key, 0)
        if count < REPORTS_PER_DEVICE:
            per_device[key] = count + 1
            kept[rid] = item
    held.reports = kept


def _held_for(reader_private_hex: str) -> HeldReports:
    return _held.setdefault(giftwrap.public_hex(reader_private_hex), HeldReports())


async def scan_snapshots(io: RelayIO, reader_private_hex: str, *,
                         within_seconds: float = HISTORY_SECONDS,
                         wrap_limit: int = WRAP_SCAN_LIMIT,
                         ) -> dict[str, list[Snapshot]]:
    """Device Reports addressed here, grouped by the agent that sealed them.

    The reports already held are kept in process. Each call fetches only
    wraps newer than the newest one already fetched (the relay ``since``),
    and merges what it opens into the held reports. The first call fetches
    the whole relay window.

    First pass: wraps on the discovery relays. Second pass: each agent found
    there is asked on its own NIP-65 relays, so a home whose wraps landed
    only on those relays is filled in once one wrap was seen.
    """
    held = _held_for(reader_private_hex)
    reader_hex = giftwrap.public_hex(reader_private_hex)
    window_start = time.time() - HISTORY_SECONDS
    since = window_start if held.newest is None else max(window_start, held.newest)
    relays = await discovery_relays(io)
    query: dict[str, Any] = {"kinds": [giftwrap.WRAP_KIND], "#p": [reader_hex],
                             "since": int(since), "limit": wrap_limit}
    wraps = await io.query(relays, query)
    opened = _open_scan(wraps, reader_private_hex, window_start)

    extra: list[str] = []
    agents = {author for author, _, _ in opened} | {author for author, _, _ in held.reports.values()}
    for agent_hex in agents:
        try:
            home = HomeReader(agent_hex=agent_hex, reader_private_hex=reader_private_hex, io=io)
            for url in await home.relays():
                if url not in relays and url not in extra:
                    extra.append(url)
        except (NoRelays, ValueError):
            continue
    if extra:
        more_wraps = await io.query(extra, query)
        wraps = wraps + more_wraps
        opened += _open_scan(more_wraps, reader_private_hex, window_start)

    for wrap in wraps:
        created = wrap.get("created_at")
        if isinstance(created, int) and (held.newest is None or created > held.newest):
            held.newest = created
    _merge(held, opened)
    _keep_subset(held, window_start)

    since_asked = time.time() - within_seconds
    snaps: dict[str, list[Snapshot]] = {}
    for author, report, created in held.reports.values():
        if created >= since_asked:
            snaps.setdefault(author, []).append(report)
    return {author: _newest_first(found) for author, found in snaps.items()}


def forget_scan_cache() -> None:
    """Forget every held Device Report."""
    _held.clear()



async def agent_nip05(io: RelayIO, agent_hex: str) -> str:
    """The NIP-05 the agent's newest signed kind 0 publishes, or empty."""
    found = await io.query(await io.bootstrap(), {"kinds": [PROFILE_KIND], "authors": [agent_hex]})
    signed = [e for e in found if e.get("kind") == PROFILE_KIND
              and e.get("pubkey") == agent_hex and giftwrap.signed(e)]
    if not signed:
        return ""
    newest = max(signed, key=lambda e: e["created_at"])
    try:
        profile = json.loads(newest.get("content") or "")
    except (TypeError, ValueError):
        return ""
    nip05 = profile.get("nip05") if isinstance(profile, dict) else None
    return nip05.strip() if isinstance(nip05, str) else ""


def _readable_newest(snaps: list[Snapshot], caller_hex: str) -> Snapshot | None:
    """The newest snapshot, when it names the caller as an owner or a reader."""
    if snaps and snaps[0].role_of(caller_hex):
        return snaps[0]
    return None


def _newest_first(snaps: list[Snapshot]) -> list[Snapshot]:
    return sorted(snaps, key=lambda s: epoch(s.taken_at), reverse=True)


def group_by_home(by_agent: dict[str, list[Snapshot]]) -> dict[str, dict[str, Any]]:
    """Unify snapshots that share a ``home.id``; fall back to the agent npub.

    One agent that publishes two home ids yields two groups. Two agents that
    publish the same home id yield one group. A snapshot with no home id
    stays with its agent.
    """
    groups: dict[str, dict[str, Any]] = {}
    for agent_hex, snaps in by_agent.items():
        agent_npub = hex_to_npub(agent_hex)
        for snap in snaps:
            key = home_group_key(snap.home_id, agent_npub)
            group = groups.setdefault(key, {"key": key, "home_id": snap.home_id, "agents": {}, "snaps": []})
            if snap.home_id:
                group["home_id"] = snap.home_id
            group["agents"].setdefault(agent_hex, [])
            group["snaps"].append(snap)
    for group in groups.values():
        group["snaps"] = _newest_first(group["snaps"])
        kept_agents: dict[str, list[Snapshot]] = {}
        for agent_hex, snaps in by_agent.items():
            kept = [s for s in snaps if home_group_key(s.home_id, hex_to_npub(agent_hex)) == group["key"]]
            if kept:
                kept_agents[agent_hex] = _newest_first(kept)
        # Newest publisher first: it is the home's current agent.
        group["agents"] = dict(sorted(kept_agents.items(),
                                      key=lambda item: epoch(item[1][0].taken_at), reverse=True))
    return groups


def fold_legacy(groups: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Fold an agent's older snapshots that carry no ``home.id`` into its home.

    A legacy group is keyed by the agent npub. When that agent also
    published snapshots with a ``home.id``, and they all name one home, the
    legacy snapshots join that home and the separate entry goes away. An
    agent whose id-bearing snapshots name two homes is left alone, and so is
    an agent that never published an id: nothing says which home it is.
    """
    homes_of: dict[str, list[str]] = {}
    for key, group in groups.items():
        if group["home_id"]:
            for agent_hex in group["agents"]:
                homes_of.setdefault(agent_hex, []).append(key)
    folded = {key: group for key, group in groups.items() if group["home_id"]}
    for key, group in groups.items():
        if group["home_id"]:
            continue
        targets = {t for agent_hex in group["agents"] for t in homes_of.get(agent_hex, [])}
        if len(targets) != 1:
            folded[key] = group
            continue
        home = folded[targets.pop()]
        home["snaps"] = _newest_first([*home["snaps"], *group["snaps"]])
        agents = {a: list(v) for a, v in home["agents"].items()}
        for agent_hex, snaps in group["agents"].items():
            agents[agent_hex] = _newest_first([*agents.get(agent_hex, []), *snaps])
        home["agents"] = dict(sorted(agents.items(), key=lambda item: epoch(item[1][0].taken_at), reverse=True))
        home.setdefault("legacy_keys", []).append(key)
    return folded


def is_hidden(hidden: dict[str, Any], newest: str | None, now: float) -> bool:
    """Whether a removed entry stays off the list.

    It comes back once the entry publishes again: its newest snapshot is
    later than the newest one it had when it was removed. An entry with no
    snapshot then comes back on any snapshot taken after the removal. A
    removal older than the 5 days relays keep snapshots hides nothing.
    """
    if now - hidden["removed_at"] > HISTORY_SECONDS:
        return False
    if newest is None:
        return True
    mark = hidden["seen_at"] if hidden["seen_at"] is not None else hidden["removed_at"]
    return epoch(newest) <= mark


async def snapshots_for_home(*, io: RelayIO, reader_private_hex: str, home_id: str = "",
                             agent_npub: str = "", within_seconds: float = HISTORY_SECONDS
                             ) -> tuple[list[Snapshot], dict[str, list[Snapshot]]]:
    """Snapshots of one home, newest first, and each publishing agent's own, newest agent first."""
    agent_npub = agent_npub.strip()
    # home_id is opaque: compare it exactly, and do not rewrite it.
    if not home_id and not agent_npub:
        raise ValueError("home_id or agent_npub is required")
    by_agent = await scan_snapshots(io, reader_private_hex, within_seconds=within_seconds)
    if agent_npub and not home_id:
        agent_hex = giftwrap_hex(resolve_agent(agent_npub))
        snaps = by_agent.get(agent_hex) or []
        if not snaps:
            snaps = await HomeReader(agent_hex=agent_hex, reader_private_hex=reader_private_hex, io=io).recent(within_seconds)
            by_agent = {**by_agent, agent_hex: snaps}
        ids = {s.home_id for s in snaps if s.home_id}
        if len(ids) > 1:
            raise ValueError("this agent publishes more than one home; pass home_id")
        home_id = next(iter(ids), "")
        if not home_id:
            newest = _newest_first(snaps)
            return newest, ({agent_hex: newest} if newest else {})
    groups = group_by_home(by_agent)
    group = groups.get(home_id)
    if group is None:
        return [], {}
    return group["snaps"], group["agents"]


async def _home_from_agent(io: RelayIO, reader_private_hex: str, agent_npub: str,
                           caller_hex: str) -> tuple[list[Snapshot], Snapshot | None]:
    """Snapshots of one named agent, and the newest when it names the caller."""
    try:
        snaps = await HomeReader(agent_hex=giftwrap_hex(agent_npub),
                                 reader_private_hex=reader_private_hex, io=io).recent(HISTORY_SECONDS)
    except (NoRelays, ValueError):
        return [], None
    return snaps, _readable_newest(snaps, caller_hex)


def giftwrap_hex(agent_npub: str) -> str:
    from tollbooth.npub import npub_to_hex
    return npub_to_hex(agent_npub)


async def describe_home(*, io: RelayIO, agents: dict[str, list[Snapshot]],
                        readable: Snapshot | None, label: str, registered: bool,
                        now: float, caller_hex: str, home_id: str = "", key: str = "") -> dict[str, Any]:
    pulse = freshness(agents, now)
    agent_hex = next(iter(agents), "")
    # The newest publisher's NIP-05, or the next agent's when it has none.
    nip05 = ""
    for candidate in agents:
        nip05 = await agent_nip05(io, candidate)
        if nip05:
            break
    # A bookmark that does not name the caller: no home name and no device
    # count, and last_snapshot_at only as a publishing time (as agent_status).
    home_name = readable.home if readable else ""
    role = readable.role_of(caller_hex) if readable else ""
    primary = hex_to_npub(agent_hex) if agent_hex else ""
    short = label or home_name or (nip05.split("@")[0] if nip05 else (primary[:12] if primary else key[:12]))
    return {
        "key": key or home_group_key(home_id, primary),
        "home_id": home_id,
        "agent_npub": primary,
        "agent_npubs": [hex_to_npub(a) for a in agents],
        "label": short,
        "home": home_name,
        "nip05": nip05,
        "last_snapshot_at": pulse["last_snapshot_at"],
        "device_count": len(merge_devices([s for own in agents.values() for s in own])) if readable else None,
        "publishing": pulse["publishing"],
        "role": role,
        "owned": role == OWNER,
        # Where the home's newest publisher runs, from inside its sealed
        # snapshot: only for a caller that snapshot names.
        "agent_location": readable.location if readable else None,
        "registered": registered,
    }


async def _entries(*, io: RelayIO, reader_private_hex: str, store: Any, npub: str,
                   caller_hex: str, now: float) -> list[dict[str, Any]]:
    """Every entry ``my_homes`` would list for this patron, hidden ones included, newest first."""
    discovered = await scan_snapshots(io, reader_private_hex)
    saved = await store.load(npub)
    saved_by = {row["agent_npub"]: row for row in saved}

    groups = fold_legacy(group_by_home(discovered))
    rows: dict[str, dict[str, Any]] = {}
    for key, group in groups.items():
        readable = _readable_newest(group["snaps"], caller_hex)
        if readable is None:
            continue
        agent_npubs = [hex_to_npub(a) for a in group["agents"]]
        bookmark = next((saved_by[n] for n in agent_npubs if n in saved_by), None)
        rows[key] = await describe_home(
            io=io, agents=group["agents"], readable=readable, caller_hex=caller_hex,
            label=(bookmark or {}).get("label", ""), registered=bookmark is not None, now=now,
            home_id=group["home_id"], key=key)
        rows[key]["legacy_keys"] = list(group.get("legacy_keys", []))

    for bookmark in saved:
        agent_npub = bookmark["agent_npub"]
        if any(agent_npub in row["agent_npubs"] or row["key"] == agent_npub for row in rows.values()):
            continue
        snaps, readable = await _home_from_agent(io, reader_private_hex, agent_npub, caller_hex)
        agent_hex = giftwrap_hex(agent_npub)
        home_id = snaps[0].home_id if snaps else ""
        key = home_group_key(home_id, agent_npub)
        if key in rows:
            continue
        rows[key] = await describe_home(
            io=io, agents={agent_hex: snaps} if snaps else {}, readable=readable, caller_hex=caller_hex,
            label=bookmark.get("label", ""), registered=True, now=now,
            home_id=home_id, key=key)

    return sorted(rows.values(), key=lambda r: (r["last_snapshot_at"] or "", r["label"]), reverse=True)


def _hide_keys(row: dict[str, Any]) -> list[str]:
    """The keys a removal of this entry records: its own, and any legacy entry folded into it."""
    return [row["key"], *row.get("legacy_keys", [])]


async def list_homes(*, io: RelayIO, reader_private_hex: str, store: Any, npub: str,
                     caller_hex: str, limit: int = PAGE_DEFAULT, offset: int = 0,
                     now: float | None = None) -> dict[str, Any]:
    """Homes from discovery that name the caller as owner or reader, merged with their bookmarks.

    Entries this patron removed stay off the list until they publish again.
    """
    now = time.time() if now is None else now
    entries = await _entries(io=io, reader_private_hex=reader_private_hex, store=store, npub=npub,
                             caller_hex=caller_hex, now=now)
    hidden = {h["key"]: h for h in await store.load_hidden(npub)}
    shown = []
    for row in entries:
        # Only the entry's own key hides it: a legacy entry removed before it
        # folded into a home does not take that home off the list.
        mark = hidden.get(row["key"])
        if mark and is_hidden(mark, row["last_snapshot_at"], now):
            continue
        row.pop("legacy_keys", None)
        shown.append(row)
    return page_of(shown, limit, offset)


async def add_home(store: Any, npub: str, agent: str, label: str = "", *, io: RelayIO | None = None,
                  reader_private_hex: str = "", caller_hex: str = "") -> dict[str, Any]:
    """Save a bookmark. Adding an entry this patron removed puts it back on the list."""
    agent_npub = resolve_agent(agent)
    text = clean_label(label)
    keys = {agent_npub}
    if io is not None:
        entries = await _entries(io=io, reader_private_hex=reader_private_hex, store=store, npub=npub,
                                 caller_hex=caller_hex, now=time.time())
        for row in entries:
            if agent_npub in row["agent_npubs"] or row["key"] == agent_npub:
                keys.update(_hide_keys(row))
    await _unhide(store, npub, keys)
    saved = await store.load(npub)
    if any(row["agent_npub"] == agent_npub for row in saved):
        if text:
            for row in saved:
                if row["agent_npub"] == agent_npub:
                    row["label"] = text
            await store.save(npub, saved)
        return {"agent_npub": agent_npub, "label": text or next(
            (r["label"] for r in saved if r["agent_npub"] == agent_npub), ""), "registered": True}
    if len(saved) >= MAX_SAVED:
        raise ValueError(f"at most {MAX_SAVED} saved homes")
    saved.append({"agent_npub": agent_npub, "label": text})
    await store.save(npub, saved)
    return {"agent_npub": agent_npub, "label": text, "registered": True}


async def _unhide(store: Any, npub: str, keys: set[str]) -> None:
    hidden = await store.load_hidden(npub)
    kept = [h for h in hidden if h["key"] not in keys]
    if len(kept) != len(hidden):
        await store.save_hidden(npub, kept)


async def remove_home(store: Any, npub: str, agent: str = "", *, io: RelayIO, reader_private_hex: str,
                      caller_hex: str, home_id: str = "", now: float | None = None) -> dict[str, Any]:
    """Take one entry off this patron's Homes list, and drop its bookmark.

    The entry is named by its ``home_id`` or, for an entry without one, by
    its agent npub. Only this patron's list changes: no snapshot is deleted,
    and the entry comes back if it publishes again after the removal.
    """
    now = time.time() if now is None else now
    home_id = home_id.strip()
    agent_npub = resolve_agent(agent) if agent.strip() else ""
    if not home_id and not agent_npub:
        raise ValueError("home_id or agent_npub is required")
    entries = await _entries(io=io, reader_private_hex=reader_private_hex, store=store, npub=npub,
                             caller_hex=caller_hex, now=now)
    if home_id:
        row = next((r for r in entries if r["key"] == home_id), None)
    else:
        row = next((r for r in entries if r["key"] == agent_npub), None) or next(
            (r for r in entries if agent_npub in r["agent_npubs"]), None)
    if row is None and not home_id:
        # A bookmark whose agent published nothing this reader can see.
        saved = await store.load(npub)
        if any(b["agent_npub"] == agent_npub for b in saved):
            row = {"key": agent_npub, "agent_npubs": [agent_npub], "last_snapshot_at": None}
    if row is None:
        raise ValueError("that home is not in your list")

    saved = await store.load(npub)
    kept = [b for b in saved if b["agent_npub"] not in row["agent_npubs"] and b["agent_npub"] != row["key"]]
    if len(kept) != len(saved):
        await store.save(npub, kept)

    keys = set(_hide_keys(row))
    seen_at = epoch(row["last_snapshot_at"]) if row["last_snapshot_at"] else None
    hidden = [h for h in await store.load_hidden(npub)
              if h["key"] not in keys and now - h["removed_at"] <= HISTORY_SECONDS]
    hidden.extend({"key": k, "removed_at": now, "seen_at": seen_at} for k in sorted(keys))
    await store.save_hidden(npub, hidden[-MAX_HIDDEN:])
    return {"key": row["key"], "agent_npub": row.get("agent_npub", agent_npub), "registered": False, "removed": True}


async def rename_home(store: Any, npub: str, agent: str, label: str) -> dict[str, Any]:
    """Set a label. A discovered home that was not saved is saved by renaming it."""
    agent_npub = resolve_agent(agent)
    text = clean_label(label)
    if not text:
        raise ValueError("a label is required")
    saved = await store.load(npub)
    for row in saved:
        if row["agent_npub"] == agent_npub:
            row["label"] = text
            await store.save(npub, saved)
            return {"agent_npub": agent_npub, "label": text, "registered": True}
    return await add_home(store, npub, agent_npub, text)
