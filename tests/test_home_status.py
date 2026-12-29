"""home_status, reader gating, and freshness that follows the home."""

from __future__ import annotations

import time

from homedata_mcp import server
from homedata_mcp.spec import summarize
from tests.helpers import EXAMPLE, example, iso
from tests.test_homes import _with_home, office
from tests.test_tools import OWNER, OWNER_NPUB, STRANGER, STRANGER_NPUB, _call
from tests.test_tools import ledger as _ledger

ledger = _ledger
__all__ = ["ledger", "office"]


def _readers(content: dict, *keys) -> dict:
    return {**content, "readers": [k.public_key.hex() for k in keys]}


async def test_owner_gets_the_glance_with_attention_by_name(office, ledger):
    farm, _, _, _ = office
    now = int(time.time())
    farm.publish(_with_home("s1", "home-farm", "Farmhouse", iso(now)), created_at=now)
    out = await _call("home_status", home_id="home-farm", npub=OWNER_NPUB)
    assert out["role"] == "owner" and out["home"] == "Farmhouse" and out["home_id"] == "home-farm"
    assert out["key"] == "home-farm" and out["publishing"] == "live"
    assert out["last_snapshot_at"] == iso(now)
    [agent] = out["agents"]
    assert agent["agent_npub"] == farm.npub and agent["platform"] == "macCatalyst"
    summary = out["summary"]
    assert summary["devices"] == 2 and summary["reachable"] == 1 and summary["unreachable"] == 1
    assert summary["battery_low"] == 1
    assert summary["ranges"]["temperature"] == {"min": 18.4, "max": 18.4, "unit": "°C", "sensors": 1}
    assert summary["ranges"]["humidity"]["max"] == 41
    assert summary["states"]["contact"] == {"active": 1, "sensors": 1}
    assert summary["attention"] == [{"accessory": "Barn Door", "room": "Barn",
                                     "flags": ["unreachable", "battery_low", "contact"]}]
    assert ledger["debits"] == [server.HOME_STATUS_UUID] and ledger["refunds"] == []


async def test_a_listed_reader_sees_the_status_without_device_names(office, ledger):
    farm, _, _, _ = office
    farm.publish(_readers(_with_home("s1", "home-farm", "Farmhouse"), STRANGER))
    out = await _call("home_status", home_id="home-farm", npub=STRANGER_NPUB)
    assert out["role"] == "reader" and out["summary"]["devices"] == 2
    assert "attention" not in out["summary"]
    assert "Barn Door" not in repr(out) and "Mudroom" not in repr(out)
    listed = await _call("my_homes", npub=STRANGER_NPUB)
    [home] = listed["homes"]
    assert home["role"] == "reader" and home["owned"] is False and home["home"] == "Farmhouse"
    # Device-level tools stay owner-only, and refund the reader.
    refused = await _call("latest_snapshot", home_id="home-farm", npub=STRANGER_NPUB)
    assert refused["success"] is False and "owner" in refused["error"]
    assert server.LATEST_SNAPSHOT_UUID in ledger["refunds"]


async def test_removing_a_reader_in_the_app_stops_their_status(office, ledger):
    farm, _, _, _ = office
    now = int(time.time())
    farm.publish(_readers(_with_home("old", "home-farm", "Farmhouse", iso(now - 600)), STRANGER),
                 created_at=now - 600)
    farm.publish(_with_home("new", "home-farm", "Farmhouse", iso(now)), created_at=now)
    out = await _call("home_status", home_id="home-farm", npub=STRANGER_NPUB)
    assert out["success"] is False and "owner or a reader" in out["error"]
    assert ledger["refunds"] == [server.HOME_STATUS_UUID]
    assert (await _call("my_homes", npub=STRANGER_NPUB))["total"] == 0


async def test_freshness_follows_the_home_when_the_publisher_moves(office, ledger):
    ipad, mac, _, _ = office
    mac.owners = [OWNER.public_key.hex()]
    now = int(time.time())
    # The iPad published every 5 minutes, then stopped two hours ago.
    for i in range(4):
        at = now - 7200 - 300 * i
        ipad.publish({**_with_home(f"ipad{i}", "home-farm", "Farmhouse", iso(at)),
                      "agent": {"version": "1.0", "platform": "iPadOS"}}, created_at=at)
    # The Mac took over, also every 5 minutes.
    for i in range(3):
        at = now - 300 * i
        mac.publish(_with_home(f"mac{i}", "home-farm", "Farmhouse", iso(at)), created_at=at)
    out = await _call("home_status", home_id="home-farm", npub=OWNER_NPUB)
    assert out["publishing"] == "live" and out["last_snapshot_at"] == iso(now)
    assert [a["agent_npub"] for a in out["agents"]] == [mac.npub, ipad.npub]
    assert [a["publishing"] for a in out["agents"]] == ["live", "silent"]
    # Each agent keeps its own interval: two publishers do not halve it.
    assert out["typical_gap_seconds"] == 300 and out["agents"][1]["typical_gap_seconds"] == 300
    [home] = (await _call("my_homes", npub=OWNER_NPUB))["homes"]
    assert home["agent_npub"] == mac.npub and home["publishing"] == "live"
    # Asking by the old agent finds the same home through its home.id.
    by_agent = await _call("home_status", agent_npub=ipad.npub, npub=OWNER_NPUB)
    assert by_agent["home_id"] == "home-farm" and by_agent["agents"][0]["agent_npub"] == mac.npub


async def test_a_home_without_an_id_is_found_by_its_agent(office, ledger):
    farm, _, _, _ = office
    farm.publish(example("plain"))
    out = await _call("home_status", agent_npub=farm.npub, npub=OWNER_NPUB)
    assert out["home_id"] == "" and out["key"] == farm.npub and out["home"] == "Farmhouse"


async def test_a_stranger_or_an_empty_home_costs_nothing(office, ledger):
    farm, _, _, _ = office
    empty = await _call("home_status", home_id="home-none", npub=OWNER_NPUB)
    assert empty["success"] is False
    farm.publish(_with_home("s1", "home-farm", "Farmhouse"))
    stranger = await _call("home_status", home_id="home-farm", npub=STRANGER_NPUB)
    assert stranger["success"] is False
    assert ledger["refunds"] == [server.HOME_STATUS_UUID] * 2


def test_summary_reads_hap_short_and_full_types_and_skips_text():
    devices = [{"accessory": "Hall", "room": "Hall", "reachable": True, "battery": None, "readings": [
        {"characteristic_type": "11", "value": 20.5, "unit": "°C"},
        {"characteristic_type": "00000011-0000-1000-8000-0026bb765291", "value": 17, "unit": "°C"},
        {"characteristic_type": "22", "value": True},
        {"characteristic_type": "70", "value": 0},
        {"characteristic_type": "23", "value": "Hall"},
    ]}]
    out = summarize(devices, names=False)
    assert out["ranges"]["temperature"]["min"] == 17 and out["ranges"]["temperature"]["max"] == 20.5
    assert out["states"] == {"motion": {"active": 1, "sensors": 1}, "leak": {"active": 0, "sensors": 1}}
    assert "attention" not in out
    assert summarize(EXAMPLE["devices"], names=True)["attention"][0]["accessory"] == "Barn Door"
