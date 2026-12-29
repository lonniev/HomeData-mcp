"""HomeData's event format, as a reader sees it.

The contract is SPEC.md in lonniev/HomeData-agent; this module is the
reader's half of it. A snapshot may arrive in parts that share one
``snapshot_id``; ``assemble`` joins them. Everything here comes from the
relays and is treated as untrusted: a rumor that does not have the shape is
skipped, never raised on.

Pure logic: no I/O, no keys.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

SNAPSHOT_KIND = 4360
WAKE_KIND = 4361
SPEC_VERSION = 1

#: The agent's wraps expire five days after the snapshot.
HISTORY_SECONDS = 5 * 24 * 60 * 60
#: A wake older than this is dropped by the agent.
WAKE_TTL_SECONDS = 60


@dataclass
class Snapshot:
    """One whole-home snapshot, joined from the parts that arrived."""

    snapshot_id: str
    taken_at: str
    home: str
    agent: dict[str, Any]
    parts_of: int
    #: Hex pubkeys the agent names as the home's owners; only they are served.
    owners: frozenset[str] = frozenset()
    parts: dict[int, list[dict[str, Any]]] = field(default_factory=dict)
    wakes: set[str] = field(default_factory=set)

    @property
    def devices(self) -> list[dict[str, Any]]:
        return [d for n in sorted(self.parts) for d in self.parts[n]]

    @property
    def parts_missing(self) -> list[int]:
        return [n for n in range(1, self.parts_of + 1) if n not in self.parts]

    def as_dict(self) -> dict[str, Any]:
        return {
            "snapshot_id": self.snapshot_id,
            "taken_at": self.taken_at,
            "home": self.home,
            "agent": self.agent,
            "complete": not self.parts_missing,
            "parts_missing": self.parts_missing,
            "devices": self.devices,
        }


def _tag(tags: list[Any], name: str) -> list[Any] | None:
    return next((t for t in tags if isinstance(t, list) and t and t[0] == name), None)


def _time(value: str) -> datetime:
    return datetime.fromisoformat(value)


def _owners(content: dict[str, Any]) -> frozenset[str]:
    owners = content.get("owners")
    if not isinstance(owners, list):
        return frozenset()
    return frozenset(o.lower() for o in owners if isinstance(o, str))


def _part(rumor: dict[str, Any]) -> tuple[dict[str, Any], int, int, set[str]] | None:
    """(content, part, of, wake ids) for one snapshot rumor, or None if it is not one."""
    tags = rumor.get("tags")
    if rumor.get("kind") != SNAPSHOT_KIND or not isinstance(tags, list):
        return None
    version, part = _tag(tags, "v"), _tag(tags, "part")
    if version != ["v", str(SPEC_VERSION)] or part is None or len(part) < 3:
        return None
    try:
        n, of = int(part[1]), int(part[2])
        content = json.loads(rumor.get("content", ""))
        if not (isinstance(content, dict) and content.get("v") == SPEC_VERSION
                and isinstance(content.get("snapshot_id"), str)
                and isinstance(content.get("devices"), list) and 1 <= n <= of):
            return None
        _time(content["taken_at"])
    except (TypeError, ValueError, KeyError, AttributeError):
        return None
    wakes = {t[1] for t in tags if isinstance(t, list) and len(t) > 1 and t[0] == "wake"}
    return content, n, of, wakes


def assemble(rumors: list[dict[str, Any]]) -> list[Snapshot]:
    """Snapshot rumors joined into snapshots, newest first."""
    snapshots: dict[str, Snapshot] = {}
    for rumor in rumors:
        parsed = _part(rumor)
        if parsed is None:
            continue
        content, n, of, wakes = parsed
        snap = snapshots.setdefault(content["snapshot_id"], Snapshot(
            snapshot_id=content["snapshot_id"],
            taken_at=content["taken_at"],
            home=str(content.get("home", "")),
            agent=content.get("agent") if isinstance(content.get("agent"), dict) else {},
            parts_of=of,
            owners=_owners(content),
        ))
        snap.parts[n] = [d for d in content["devices"] if isinstance(d, dict)]
        snap.wakes |= wakes
    return sorted(snapshots.values(), key=lambda s: _time(s.taken_at), reverse=True)


def device_summary(device: dict[str, Any]) -> dict[str, Any]:
    """A device without its readings: what it is, where, and whether it answers."""
    keys = ("device_id", "accessory", "room", "manufacturer", "model", "category", "reachable", "battery")
    return {k: device.get(k) for k in keys}


def in_room(devices: list[dict[str, Any]], room: str) -> list[dict[str, Any]]:
    """Devices in ``room`` (any case); all of them when ``room`` is blank."""
    wanted = room.strip().casefold()
    if not wanted:
        return devices
    return [d for d in devices if str(d.get("room", "")).casefold() == wanted]
