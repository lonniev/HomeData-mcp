"""Snapshot rumors as SPEC.md shapes them: parts, versions, and junk."""

from __future__ import annotations

import json

from homedata_mcp.spec import (
    SNAPSHOT_KIND,
    assemble,
    device_summary,
    epoch,
    home_group_key,
    in_room,
    merge_devices,
    parse_home,
    parse_location,
    series,
    typical_gap,
)
from tests.helpers import EXAMPLE, example


def _rumor(content, part=("1", "1"), version="1", wakes=(), kind=SNAPSHOT_KIND):
    tags = [["v", version], ["part", *part], *(["wake", w] for w in wakes)]
    return {"kind": kind, "tags": tags,
            "content": content if isinstance(content, str) else json.dumps(content)}


def test_the_spec_example_is_one_complete_snapshot():
    [snap] = assemble([_rumor(EXAMPLE)])
    out = snap.as_dict()
    assert out["home"] == "Farmhouse" and out["home_id"] == "" and out["complete"] and out["parts_missing"] == []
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


def test_home_object_keeps_an_opaque_id_and_a_string_home_has_none():
    assert parse_home({"home": {"id": "4C7E2A91-6B3D-4F58-A0E2-9D1B5C8F3E60", "name": "Farmhouse"}}) == (
        "4C7E2A91-6B3D-4F58-A0E2-9D1B5C8F3E60", "Farmhouse")
    assert parse_home({"home": "Farmhouse"}) == ("", "Farmhouse")
    assert parse_home({"home": {"id": None, "name": "Farmhouse"}}) == ("", "Farmhouse")
    assert parse_home({"home": {"name": "Farmhouse"}}) == ("", "Farmhouse")
    assert parse_home({"home_id": "ignored", "home": "Farmhouse"}) == ("", "Farmhouse")
    assert home_group_key("abc", "npub1agent") == "abc"
    assert home_group_key("", "npub1agent") == "npub1agent"
    [named] = assemble([_rumor(example())])
    assert named.home_id == "" and named.home == "Farmhouse"
    [snap] = assemble([_rumor(example() | {"home": {"id": "4c7e2a91-6b3d-4f58-a0e2-9d1b5c8f3e60", "name": "Farmhouse"}})])
    assert snap.home_id == "4c7e2a91-6b3d-4f58-a0e2-9d1b5c8f3e60" and snap.home == "Farmhouse"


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


def test_the_typical_gap_is_the_median_so_a_wake_does_not_shorten_it():
    assert typical_gap([]) is None and typical_gap([100]) is None
    # Ticks every 300 s, one wake answered 20 s after the third tick.
    assert typical_gap([1200, 900, 620, 600, 300, 0]) == 300


def _taken(snapshot_id, at, devices):
    return _rumor(example(snapshot_id, at) | {"devices": devices})


def _sensor(value, observed_at, **more):
    reading = {"service": "Temperature", "service_type": "8A", "characteristic_type": "11",
               "name": "Current Temperature", "value": value, "unit": "°C", "observed_at": observed_at}
    return {"device_id": "d1", "accessory": "Mudroom Sensor", "room": "Mudroom", "readings": [reading]} | more


def test_series_are_oldest_first_named_by_the_newest_snapshot_and_numeric_only():
    snaps = assemble([
        _taken("a", "2026-12-28T23:00:00Z", [_sensor(18.0, "2026-12-28T22:59:50Z")]),
        _taken("b", "2026-12-28T23:05:00Z", [_sensor(True, "2026-12-28T23:04:50Z")]),
        _taken("c", "2026-12-28T23:10:00Z", [_sensor("warm", "2026-12-28T23:09:50Z")]),
    ])
    [device] = series(snaps, 10)
    assert device["room"] == "Mudroom" and device["accessory"] == "Mudroom Sensor"
    [line] = device["series"]
    assert line["unit"] == "°C" and line["name"] == "Current Temperature"
    assert line["points"] == [[epoch("2026-12-28T22:59:50Z"), 18.0], [epoch("2026-12-28T23:04:50Z"), 1]]


def test_a_reading_without_a_good_time_takes_the_snapshots():
    [snap] = assemble([_taken("a", "2026-12-28T23:00:00Z", [_sensor(18.0, "yesterday")])])
    assert series([snap], 10)[0]["series"][0]["points"] == [[epoch("2026-12-28T23:00:00Z"), 18.0]]


def test_a_device_with_nothing_to_draw_is_left_out():
    [snap] = assemble([_taken("a", "2026-12-28T23:00:00Z", [_sensor("warm", "2026-12-28T22:59:50Z")])])
    assert series([snap], 10) == []


def test_series_and_latest_match_devices_by_accessory_and_room_not_device_id():
    mac = _sensor(18.0, "2026-12-28T23:00:00Z") | {"device_id": "mac-id"}
    ipad = _sensor(19.5, "2026-12-28T23:05:00Z") | {"device_id": "ipad-id"}
    barn = {"device_id": "mac-barn", "accessory": "Barn Door", "room": "Barn",
            "readings": [{"service": "Barn Door", "service_type": "80", "characteristic_type": "6A",
                          "name": "Contact", "value": 1, "unit": None, "observed_at": "2026-12-28T23:00:00Z"}]}
    snaps = assemble([
        _taken("mac", "2026-12-28T23:00:00Z", [mac, barn]),
        _taken("ipad", "2026-12-28T23:05:00Z", [ipad]),
    ])
    merged = merge_devices(snaps)
    assert [(d["accessory"], d["room"], d["device_id"]) for d in merged] == [
        ("Mudroom Sensor", "Mudroom", "ipad-id"),
        ("Barn Door", "Barn", "mac-barn"),
    ]
    devices = {(d["accessory"], d["room"]): d for d in series(snaps, 10)}
    assert set(devices) == {("Mudroom Sensor", "Mudroom"), ("Barn Door", "Barn")}
    assert devices[("Mudroom Sensor", "Mudroom")]["device_id"] == "ipad-id"
    assert devices[("Mudroom Sensor", "Mudroom")]["series"][0]["points"] == [
        [epoch("2026-12-28T23:00:00Z"), 18.0],
        [epoch("2026-12-28T23:05:00Z"), 19.5],
    ]


def test_series_are_thinned_evenly_and_keep_the_newest_point():
    snaps = assemble([_taken(f"s{i}", f"2026-12-28T23:{i:02d}:00Z", [_sensor(float(i), f"2026-12-28T23:{i:02d}:00Z")])
                      for i in range(10)])
    points = series(snaps, 4)[0]["series"][0]["points"]
    assert [v for _, v in points] == [0.0, 3.0, 6.0, 9.0]
    assert len(series(snaps, 20)[0]["series"][0]["points"]) == 10


def test_agent_location_is_read_from_the_snapshot():
    [snap] = assemble([_rumor(EXAMPLE)])
    assert snap.as_dict()["agent_location"] == {"lat": 44.3, "lon": -72.6, "precision": "city",
                                                "place": "Montpelier, VT", "at": "2026-12-28T22:21:07Z"}


def test_a_city_location_is_rounded_by_the_reader_too():
    loc = parse_location({"agent_location": {"lat": 44.26012, "lon": -72.57539, "precision": "city",
                                             "place": "  Montpelier, VT  ", "at": "2026-12-28T22:21:07Z"}})
    assert loc == {"lat": 44.3, "lon": -72.6, "precision": "city", "place": "Montpelier, VT",
                   "at": "2026-12-28T22:21:07Z"}
    exact = parse_location({"agent_location": {"lat": 44.260123456, "lon": -72.575391, "precision": "exact",
                                               "place": None, "at": "2026-12-28T22:21:07Z"}})
    assert exact == {"lat": 44.26012, "lon": -72.57539, "precision": "exact", "place": None,
                     "at": "2026-12-28T22:21:07Z"}


def test_a_malformed_location_is_ignored_not_raised():
    good = {"lat": 44.3, "lon": -72.6, "precision": "city", "place": "Montpelier, VT", "at": "2026-12-28T22:21:07Z"}
    for bad in (None, "Montpelier", good | {"lat": 91}, good | {"lon": "x"}, good | {"lat": True},
                good | {"precision": "off"}, good | {"at": "yesterday"}, good | {"at": 5}):
        assert parse_location({"agent_location": bad}) is None
    assert parse_location({}) is None
    [snap] = assemble([_rumor(example() | {"agent_location": {"lat": "x"}})])
    assert snap.location is None and snap.devices


def test_home_location_is_preferred_and_agent_location_still_read():
    good = {"lat": 44.3, "lon": -72.6, "precision": "city", "place": "Montpelier, VT", "at": "2026-12-28T22:21:07Z"}
    other = good | {"lat": 40.0, "lon": -70.0, "place": "Elsewhere"}
    assert parse_location({"home_location": good}) == good
    assert parse_location({"home_location": good, "agent_location": other}) == good
    assert parse_location({"agent_location": good}) == good
