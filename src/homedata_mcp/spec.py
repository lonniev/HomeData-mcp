"""HomeData's event format, as a reader sees it.

The contract is SPEC.md in lonniev/HomeData-agent; this module is the
reader's half of it. Each device arrives as its own Device Report, and the
report's ``home.id`` says which home it belongs to. Everything here comes from the
relays and is treated as untrusted: a rumor that does not have the shape is
skipped, never raised on.

Pure logic: no I/O, no keys.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from itertools import pairwise
from statistics import median
from typing import Any

SNAPSHOT_KIND = 4360
WAKE_KIND = 4361
SPEC_VERSION = 2
#: A wake rumor's ``v`` tag. Wakes did not change with snapshot version 2.
WAKE_VERSION = 1

#: Snapshot content field for the home. The current shape is
#: ``home: {id, name}``. ``id`` is an opaque string: readers compare it
#: exactly and never parse it. A string ``home`` is the older shape (name
#: only) and falls back to grouping by agent npub. This is the one place
#: those field names live.
HOME_FIELD = "home"
HOME_ID_KEY = "id"
HOME_NAME_KEY = "name"

#: The agent's wraps expire five days after the snapshot.
HISTORY_SECONDS = 5 * 24 * 60 * 60
#: The app reports a device when it changes, and every device at least this
#: often, so a device's newest report may be this old while the home is live.
CURRENT_SECONDS = 24 * 60 * 60
#: Reports this close together are one publish: each carries its own time.
PUBLISH_SPREAD_SECONDS = 30
#: A wake older than this is dropped by the agent.
WAKE_TTL_SECONDS = 60

#: What a snapshot lets a caller see. An owner sees everything; a reader the
#: home's status without device names.
OWNER = "owner"
READER = "reader"


@dataclass
class Snapshot:
    """One Device Report: one device with its room and readings, and its home.

    ``devices`` holds that one device, so the home view can merge reports
    the same way it merged snapshots.
    """

    #: The rumor id, which tells one report from another.
    report_id: str
    taken_at: str
    home: str
    agent: dict[str, Any]
    #: Opaque home id from ``home.id``; empty when the snapshot has none.
    home_id: str = ""
    #: Hex pubkeys the agent names as the home's owners; they are served everything.
    owners: frozenset[str] = frozenset()
    #: Hex pubkeys the agent names as the home's readers, when the snapshot
    #: carries ``readers``; they are served the home's status, not its devices.
    readers: frozenset[str] = frozenset()
    #: Where the agent runs, from ``agent_location``; None when not shared.
    location: dict[str, Any] | None = None
    devices: list[dict[str, Any]] = field(default_factory=list)
    wakes: set[str] = field(default_factory=set)

    def role_of(self, caller_hex: str) -> str:
        """``owner``, ``reader``, or empty when this snapshot does not name ``caller_hex``."""
        if caller_hex in self.owners:
            return OWNER
        return READER if caller_hex in self.readers else ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "taken_at": self.taken_at,
            "home": self.home,
            "home_id": self.home_id,
            "agent": self.agent,
            "agent_location": self.location,
            "devices": self.devices,
        }


def _tag(tags: list[Any], name: str) -> list[Any] | None:
    return next((t for t in tags if isinstance(t, list) and t and t[0] == name), None)


def _time(value: str) -> datetime:
    return datetime.fromisoformat(value)


def epoch(value: str) -> int:
    """An ISO-8601 time from a snapshot, as whole seconds since 1970."""
    return int(_time(value).timestamp())


def parse_home(content: dict[str, Any]) -> tuple[str, str]:
    """``(home_id, home_name)`` from a snapshot's content.

    ``home: {id, name}`` is the current shape. ``id`` is kept as an opaque
    string and is not parsed. A string ``home`` is the older name-only
    shape, with an empty id. Anything else is ignored.
    """
    raw = content.get(HOME_FIELD)
    if isinstance(raw, str):
        return "", raw
    if isinstance(raw, dict):
        ident, label = raw.get(HOME_ID_KEY), raw.get(HOME_NAME_KEY)
        # ``id`` is opaque: keep the string exactly, including case. ``null``
        # or a missing id means the snapshot has no home id.
        home_id = ident if isinstance(ident, str) else ""
        name = label if isinstance(label, str) else ""
        return home_id, name
    return "", ""


def home_group_key(home_id: str, agent_npub: str) -> str:
    """The key homes are grouped under: the opaque ``home.id``, else the agent npub."""
    return home_id or agent_npub


#: Snapshot content field for where the agent runs (SPEC.md, "Agent location").
HOME_LOCATION_FIELD = "home_location"
#: The same value, written for one release under the old name.
AGENT_LOCATION_FIELD = "agent_location"
#: Decimal places a precision keeps; a reader re-rounds, so ``city`` can never say more.
LOCATION_DECIMALS = {"city": 1, "exact": 5}
#: Longest place name kept.
PLACE_MAX = 120


def _coordinate(value: Any, bound: float) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float) or not -bound <= value <= bound:
        return None
    return float(value)


def parse_location(content: dict[str, Any]) -> dict[str, Any] | None:
    """``{lat, lon, precision, place, at}`` from ``agent_location``, or None.

    Untrusted: anything out of shape gives None, a ``city`` fix is rounded
    to 0.1° whatever the agent sent, and the place is trimmed.
    """
    raw = content[HOME_LOCATION_FIELD] if HOME_LOCATION_FIELD in content else content.get(AGENT_LOCATION_FIELD)
    if not isinstance(raw, dict):
        return None
    lat, lon = _coordinate(raw.get("lat"), 90), _coordinate(raw.get("lon"), 180)
    precision, at, place = raw.get("precision"), raw.get("at"), raw.get("place")
    if lat is None or lon is None or precision not in LOCATION_DECIMALS or not isinstance(at, str):
        return None
    try:
        _time(at)
    except ValueError:
        return None
    places = LOCATION_DECIMALS[precision]
    name = place.strip()[:PLACE_MAX] if isinstance(place, str) else ""
    return {"lat": round(lat, places), "lon": round(lon, places), "precision": precision,
            "place": name or None, "at": at}


def _pubkeys(content: dict[str, Any], key: str) -> frozenset[str]:
    """A list of hex pubkeys from the content (``owners``, ``readers``), lower case."""
    keys = content.get(key)
    if not isinstance(keys, list):
        return frozenset()
    return frozenset(k.lower() for k in keys if isinstance(k, str))


def _device_report(rumor: dict[str, Any]) -> tuple[dict[str, Any], set[str]] | None:
    """(content, wake ids) for one Device Report rumor, or None if it is not one."""
    tags = rumor.get("tags")
    if rumor.get("kind") != SNAPSHOT_KIND or not isinstance(tags, list):
        return None
    if _tag(tags, "v") != ["v", str(SPEC_VERSION)]:
        return None
    try:
        content = json.loads(rumor.get("content", ""))
        if not (isinstance(content, dict) and content.get("v") == SPEC_VERSION
                and isinstance(rumor.get("id"), str)
                and isinstance(content.get("device"), dict)):
            return None
        _time(content["taken_at"])
    except (TypeError, ValueError, KeyError, AttributeError):
        return None
    wakes = {t[1] for t in tags if isinstance(t, list) and len(t) > 1 and t[0] == "wake"}
    return content, wakes


def assemble(rumors: list[dict[str, Any]]) -> list[Snapshot]:
    """Device Report rumors as reports, newest first. Each stands alone."""
    snapshots = []
    for rumor in rumors:
        parsed = _device_report(rumor)
        if parsed is None:
            continue
        content, wakes = parsed
        home_id, home_name = parse_home(content)
        device = content.get("device")
        snapshots.append(Snapshot(
            report_id=rumor["id"],
            taken_at=content["taken_at"],
            home=home_name,
            home_id=home_id,
            agent=content.get("agent") if isinstance(content.get("agent"), dict) else {},
            owners=_pubkeys(content, "owners"),
            readers=_pubkeys(content, "readers"),
            location=parse_location(content),
            devices=[device],
            wakes=wakes,
        ))
    return sorted(snapshots, key=lambda s: _time(s.taken_at), reverse=True)


def report_times(reports: list[Snapshot]) -> list[int]:
    """When each publish was, newest first: the time of its newest report.

    ``reports`` are newest first. The app times each device's report as the
    device answers, so a publish's reports are seconds apart, and their
    number varies with what changed.
    """
    times: list[int] = []
    for report in reports:
        at = epoch(report.taken_at)
        if not times or times[-1] - at > PUBLISH_SPREAD_SECONDS:
            times.append(at)
    return times


def publish_count(reports: list[Snapshot]) -> int:
    """How many publishes these reports, newest first, came from."""
    return len(report_times(reports))


def device_summary(device: dict[str, Any]) -> dict[str, Any]:
    """A device without its readings: what it is, where, and whether it answers."""
    keys = ("device_id", "accessory", "room", "manufacturer", "model", "category", "reachable", "battery")
    return {k: device.get(k) for k in keys}


def device_key(device: dict[str, Any]) -> tuple[str, str]:
    """How one home's devices match across agents: accessory name and room.

    ``device_id`` is derived from a per-device HomeKit identifier, so the Mac
    and the iPad give the same accessory different ids. Names are compared
    exactly as published.
    """
    accessory, room = device.get("accessory"), device.get("room")
    return (accessory if isinstance(accessory, str) else "",
            room if isinstance(room, str) else "")


def merge_devices(snapshots: list[Snapshot]) -> list[dict[str, Any]]:
    """The newest reading of each accessory-and-room across ``snapshots``.

    ``snapshots`` are newest first. The first time a key appears is the
    newest view of that device.
    """
    seen: set[tuple[str, str]] = set()
    merged: list[dict[str, Any]] = []
    for snap in snapshots:
        for device in snap.devices:
            key = device_key(device)
            if key in seen:
                continue
            seen.add(key)
            merged.append(device)
    return merged


def in_room(devices: list[dict[str, Any]], room: str) -> list[dict[str, Any]]:
    """Devices in ``room`` (any case); all of them when ``room`` is blank."""
    wanted = room.strip().casefold()
    if not wanted:
        return devices
    return [d for d in devices if str(d.get("room", "")).casefold() == wanted]


def typical_gap(times: list[int]) -> int | None:
    """The median gap in seconds between consecutive times, or None with fewer than two.

    The median, so a wake's extra snapshot between two ticks does not shorten
    the publish interval it shows.
    """
    ordered = sorted(times)
    gaps = [b - a for a, b in pairwise(ordered)]
    return int(median(gaps)) if gaps else None


def _number(value: Any) -> float | int | None:
    """A reading's value as a number a chart can draw; True/False are 1/0."""
    if isinstance(value, bool):
        return int(value)
    return value if isinstance(value, int | float) else None


def series(snapshots: list[Snapshot], max_points: int) -> list[dict[str, Any]]:
    """Each device's numeric readings across ``snapshots`` (newest first), for charts.

    A device is named as the newest snapshot names it. Each reading becomes
    a series of ``[epoch, value]`` points, oldest first, thinned evenly to at
    most ``max_points`` with the newest point always kept. Text readings are
    left out: there is nothing to draw.
    """
    devices: dict[tuple[str, str], dict[str, Any]] = {}
    for snap in reversed(snapshots):
        for device in snap.devices:
            entry = devices.setdefault(device_key(device), {"lines": {}})
            entry.update({k: device.get(k) for k in ("device_id", "accessory", "room")})
            for reading in device.get("readings") or []:
                value = _number(reading.get("value")) if isinstance(reading, dict) else None
                if value is None:
                    continue
                key = f"{reading.get('service_type')}/{reading.get('characteristic_type')}"
                line = entry["lines"].setdefault(key, {
                    k: reading.get(k) for k in ("service", "name", "characteristic_type", "unit")} | {"points": []})
                line["points"].append([_observed(reading, snap), value])
    out = []
    for entry in devices.values():
        lines = [line | {"points": _thin(line["points"], max_points)} for line in entry.pop("lines").values()]
        if lines:
            out.append(entry | {"series": lines})
    return out


#: Short HAP characteristic ids the status summary words, as the front end's
#: ``KINDS`` does. Ranges are read as numbers; the rest are states, 1 or true
#: meaning open, detected or occupied.
SUMMARY_KINDS = {"11": "temperature", "10": "humidity", "6A": "contact", "22": "motion",
                 "71": "occupancy", "70": "leak", "76": "smoke"}
RANGE_KINDS = frozenset({"temperature", "humidity"})
#: States that put a device on an owner's attention list.
ALERT_KINDS = frozenset({"contact", "leak", "smoke"})
APPLE_BASE = "-0000-1000-8000-0026BB765291"


def short_type(uuid: Any) -> str:
    """``00000011-0000-1000-8000-0026BB765291`` -> ``11``; anything else upper-cased as it is."""
    text = str(uuid).upper()
    return (text[:8].lstrip("0") or "0") if text.endswith(APPLE_BASE) else text


def summarize(devices: list[dict[str, Any]], *, names: bool) -> dict[str, Any]:
    """A home at a glance: device counts, temperature and humidity ranges, and states.

    ``attention`` (devices unreachable, low on battery, open, leaking or
    smoky, by accessory and room) is included only when ``names``: device
    and room names are for owners.
    """
    ranges: dict[str, dict[str, Any]] = {}
    states: dict[str, dict[str, int]] = {}
    attention: list[dict[str, Any]] = []
    reachable = battery_low = 0
    for device in devices:
        flags: list[str] = []
        if device.get("reachable") is False:
            flags.append("unreachable")
        else:
            reachable += 1
        battery = device.get("battery")
        if isinstance(battery, dict) and battery.get("low") is True:
            battery_low += 1
            flags.append("battery_low")
        for reading in device.get("readings") or []:
            if not isinstance(reading, dict):
                continue
            kind = SUMMARY_KINDS.get(short_type(reading.get("characteristic_type", "")))
            value = _number(reading.get("value"))
            if kind is None or value is None:
                continue
            if kind in RANGE_KINDS:
                span = ranges.setdefault(kind, {"min": value, "max": value,
                                                "unit": reading.get("unit"), "sensors": 0})
                span["min"], span["max"] = min(span["min"], value), max(span["max"], value)
                span["sensors"] += 1
                continue
            state = states.setdefault(kind, {"active": 0, "sensors": 0})
            state["sensors"] += 1
            if value:
                state["active"] += 1
                if kind in ALERT_KINDS:
                    flags.append(kind)
        if flags:
            attention.append({"accessory": device.get("accessory"), "room": device.get("room"), "flags": flags})
    out: dict[str, Any] = {"devices": len(devices), "reachable": reachable,
                           "unreachable": len(devices) - reachable, "battery_low": battery_low,
                           "ranges": ranges, "states": states}
    if names:
        out["attention"] = attention
    return out


def _observed(reading: dict[str, Any], snap: Snapshot) -> int:
    """When a reading was read; the snapshot's time when it does not say, or says it badly."""
    try:
        return epoch(str(reading["observed_at"]))
    except (KeyError, TypeError, ValueError):
        return epoch(snap.taken_at)


def _thin(points: list[list[Any]], most: int) -> list[list[Any]]:
    """At most ``most`` points, evenly spaced, ending with the newest."""
    step = -(-len(points) // most)
    return points[::-1][::step][::-1]
