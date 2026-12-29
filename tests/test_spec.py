"""Snapshot rumors as SPEC.md shapes them: parts, versions, and junk."""

from __future__ import annotations

import json

from homedata_mcp.spec import SNAPSHOT_KIND, assemble, device_summary, in_room
from tests.helpers import EXAMPLE, example


def _rumor(content, part=("1", "1"), version="1", wakes=(), kind=SNAPSHOT_KIND):
    tags = [["v", version], ["part", *part], *(["wake", w] for w in wakes)]
    return {"kind": kind, "tags": tags,
            "content": content if isinstance(content, str) else json.dumps(content)}


def test_the_spec_example_is_one_complete_snapshot():
    [snap] = assemble([_rumor(EXAMPLE)])
    out = snap.as_dict()
    assert out["home"] == "Farmhouse" and out["complete"] and out["parts_missing"] == []
    assert [d["accessory"] for d in out["devices"]] == ["Mudroom Sensor", "Barn Door"]
    assert out["devices"][1]["readings"][0]["value"] == 1


def test_parts_join_in_part_order_and_a_missing_part_is_named():
    mudroom, barn = (example() | {"devices": [d]} for d in EXAMPLE["devices"])
    [joined] = assemble([_rumor(barn, ("2", "2")), _rumor(mudroom, ("1", "2"))])
    assert [d["room"] for d in joined.devices] == ["Mudroom", "Barn"]
    [partial] = assemble([_rumor(barn, ("2", "3"))])
    assert partial.as_dict()["complete"] is False
    assert partial.parts_missing == [1, 3]


def test_newest_first_and_wake_ids_are_kept():
    older = _rumor(example("a", "2026-12-28T23:00:00Z"))
    newer = _rumor(example("b", "2026-12-28T23:05:00Z"), wakes=("w1", "w2"))
    snaps = assemble([older, newer])
    assert [s.snapshot_id for s in snaps] == ["b", "a"]
    assert snaps[0].wakes == {"w1", "w2"}


def test_what_is_not_a_v1_snapshot_is_skipped():
    junk = [
        _rumor(EXAMPLE, version="2"),
        _rumor(example() | {"v": 2}),
        _rumor(EXAMPLE, kind=4361),
        _rumor("not json"),
        _rumor(["a", "list"]),
        _rumor(example() | {"taken_at": "yesterday"}),
        _rumor(EXAMPLE, part=("3", "2")),
        _rumor(EXAMPLE, part=("x", "1")),
        {"kind": SNAPSHOT_KIND, "tags": "nope", "content": json.dumps(EXAMPLE)},
    ]
    assert assemble(junk) == []


def test_owners_come_from_the_content_in_lower_case():
    [snap] = assemble([_rumor(example() | {"owners": ["AB" * 32, 7, "cd" * 32]})])
    assert snap.owners == {"ab" * 32, "cd" * 32}
    [none] = assemble([_rumor(example() | {"owners": "ab" * 32})])
    assert none.owners == frozenset()
    [absent] = assemble([_rumor(EXAMPLE)])
    assert absent.owners == frozenset()


def test_room_filter_is_any_case_and_blank_means_all():
    devices = EXAMPLE["devices"]
    assert [d["accessory"] for d in in_room(devices, "  barn ")] == ["Barn Door"]
    assert in_room(devices, "") == devices
    assert in_room(devices, "Attic") == []


def test_a_device_summary_drops_readings():
    summary = device_summary(EXAMPLE["devices"][1])
    assert "readings" not in summary
    assert summary["battery"] == {"level": 9, "low": True, "charging": None}
    assert summary["reachable"] is False
