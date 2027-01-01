"""Device event rumors as SPEC.md shapes them: versions, and junk."""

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
    publish_count,
    report_times,
    series,
    typical_gap,
)
from tests.helpers import EXAMPLE, example


def _one(content, device):
    """A whole-home fixture as one device event: ``devices`` becomes ``device``."""
    one = {k: v for k, v in content.items() if k != "devices"} | {"v": 2}
    return one | ({"device": device} if device is not None else {})


def _rumor(content, version="2", wakes=(), kind=SNAPSHOT_KIND):
    """One device event rumor. A fixture with ``devices`` carries its first device."""
    if isinstance(content, dict) and "devices" in content:
        devices = content["devices"]
        content = _one(content, devices[0] if devices else None)
    tags = [["v", version], *(["wake", w] for w in wakes)]
    body = content if isinstance(content, str) else json.dumps(content)
    return {"kind": kind, "tags": tags, "content": body, "id": f"rumor-{hash((body, tuple(wakes))) & 0xffffffff:x}"}



def _rumors(content, **more):
    """One rumor per device of a fixture, as the agent publishes them."""
    devices = content.get("devices") or [None]
    return [_rumor(_one(content, d), **more) for d in devices]


def test_the_spec_example_is_one_device_event():
    [snap] = assemble([_rumor(EXAMPLE)])
    out = snap.as_dict()
    assert out["home"] == "Farmhouse" and out["home_id"] == ""
    assert "complete" not in out and "parts_missing" not in out
    assert [d["accessory"] for d in out["devices"]] == ["Mudroom Sensor"]
    assert out["devices"][0]["readings"][0]["value"] == 18.4


def test_each_device_event_stands_alone_and_the_newest_per_device_makes_the_home():
    events = _rumors(EXAMPLE)
    assert len(events) == 2
    snaps = assemble(events)
    assert [d["room"] for snap in snaps for d in snap.devices] == ["Mudroom", "Barn"]
    # Only the barn's event arrived: the mudroom is simply not in this snapshot.
    [barn] = assemble(events[1:])
    assert [d["room"] for d in barn.devices] == ["Barn"]


def test_an_event_without_a_device_is_not_a_report():
    assert assemble(_rumors(example() | {"devices": []})) == []


def test_snapshots_are_counted_once_however_many_device_events_they_have():
    snaps = assemble(_rumors(example("a", "2026-12-28T23:00:00Z")) + _rumors(example("b", "2026-12-28T23:05:00Z")))
    assert len(snaps) == 4
    assert publish_count(snaps) == 2
    assert report_times(snaps) == [epoch("2026-12-28T23:05:00Z"), epoch("2026-12-28T23:00:00Z")]


def test_reports_seconds_apart_are_one_publish():
    at = ("23:05:10", "23:05:08", "23:05:00", "23:00:02")
    snaps = assemble([r for t in at for r in _rumors(example("a", f"2026-12-28T{t}Z"))])
    assert report_times(snaps) == [epoch("2026-12-28T23:05:10Z"), epoch("2026-12-28T23:00:02Z")]
    assert publish_count(snaps) == 2


def test_newest_first_and_wake_ids_are_kept():
    older = _rumor(example("a", "2026-12-28T23:00:00Z"))
    newer = _rumor(example("b", "2026-12-28T23:05:00Z"), wakes=("w1", "w2"))
    snaps = assemble([older, newer])
    assert [s.taken_at for s in snaps] == ["2026-12-28T23:05:00Z", "2026-12-28T23:00:00Z"]
    assert snaps[0].wakes == {"w1", "w2"}


def test_what_is_not_a_v2_device_event_is_skipped():
    junk = [
        _rumor(EXAMPLE, version="1"),
        _rumor(_one(example(), EXAMPLE["devices"][0]) | {"v": 1}),
        _rumor({"kind": SNAPSHOT_KIND}),
        _rumor(EXAMPLE, kind=4361),
        _rumor("not json"),
        _rumor(["a", "list"]),
        _rumor(example() | {"taken_at": "yesterday"}),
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
    return _rumors(example(snapshot_id, at) | {"devices": devices})


def _sensor(value, observed_at, **more):
    reading = {"service": "Temperature", "service_type": "8A", "characteristic_type": "11",
               "name": "Current Temperature", "value": value, "unit": "°C", "observed_at": observed_at}
    return {"device_id": "d1", "accessory": "Mudroom Sensor", "room": "Mudroom", "readings": [reading]} | more


def test_series_are_oldest_first_named_by_the_newest_snapshot_and_numeric_only():
    snaps = assemble(
        _taken("a", "2026-12-28T23:00:00Z", [_sensor(18.0, "2026-12-28T22:59:50Z")])
        + _taken("b", "2026-12-28T23:05:00Z", [_sensor(True, "2026-12-28T23:04:50Z")])
        + _taken("c", "2026-12-28T23:10:00Z", [_sensor("warm", "2026-12-28T23:09:50Z")])
    )
    [device] = series(snaps, 10)
    assert device["room"] == "Mudroom" and device["accessory"] == "Mudroom Sensor"
    [line] = device["series"]
    assert line["unit"] == "°C" and line["name"] == "Current Temperature"
    assert line["points"] == [[epoch("2026-12-28T22:59:50Z"), 18.0], [epoch("2026-12-28T23:04:50Z"), 1]]


def test_a_reading_without_a_good_time_takes_the_snapshots():
    [snap] = assemble(_taken("a", "2026-12-28T23:00:00Z", [_sensor(18.0, "yesterday")]))
    assert series([snap], 10)[0]["series"][0]["points"] == [[epoch("2026-12-28T23:00:00Z"), 18.0]]


def test_a_device_with_nothing_to_draw_is_left_out():
    [snap] = assemble(_taken("a", "2026-12-28T23:00:00Z", [_sensor("warm", "2026-12-28T22:59:50Z")]))
    assert series([snap], 10) == []


def test_series_and_latest_match_devices_by_accessory_and_room_not_device_id():
    mac = _sensor(18.0, "2026-12-28T23:00:00Z") | {"device_id": "mac-id"}
    ipad = _sensor(19.5, "2026-12-28T23:05:00Z") | {"device_id": "ipad-id"}
    barn = {"device_id": "mac-barn", "accessory": "Barn Door", "room": "Barn",
            "readings": [{"service": "Barn Door", "service_type": "80", "characteristic_type": "6A",
                          "name": "Contact", "value": 1, "unit": None, "observed_at": "2026-12-28T23:00:00Z"}]}
    snaps = assemble(
        _taken("mac", "2026-12-28T23:00:00Z", [mac, barn])
        + _taken("ipad", "2026-12-28T23:05:00Z", [ipad])
    )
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
    snaps = assemble([r for i in range(10)
                      for r in _taken(f"s{i}", f"2026-12-28T23:{i:02d}:00Z", [_sensor(float(i), f"2026-12-28T23:{i:02d}:00Z")])])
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
