"""Discovery, bookmarks, and the home-list tools."""

from __future__ import annotations

import time

import pytest
from pynostr.key import PrivateKey

from homedata_mcp import server
from homedata_mcp.homes import MemoryHomes, forget_scan_cache, publishing
from homedata_mcp.reader import HomeReader
from tests.helpers import AGENT_RELAYS, FakeAgent, FakeRelays, example, iso
from tests.test_tools import OWNER, OWNER_NPUB, STRANGER, STRANGER_NPUB, _call
from tests.test_tools import ledger as _ledger

# Re-export the Tollbooth ledger stand-in so metered unify tests can charge.
ledger = _ledger


@pytest.fixture
def office(monkeypatch):
    """Two homes on one reader: Farmhouse owned by OWNER, Barn owned by STRANGER."""
    forget_scan_cache()
    operator = PrivateKey()
    relays = FakeRelays()
    farm = FakeAgent(relays, readers=[operator.public_key.hex()], owners=[OWNER.public_key.hex()])
    barn = FakeAgent(relays, readers=[operator.public_key.hex()], owners=[STRANGER.public_key.hex()])
    farm.publish_profile("farm@example.com")
    store = MemoryHomes()

    async def bootstrap() -> list[str]:
        # Discovery has to see the wraps: in production those land on the
        # DPYC / app-default relays; here they land on AGENT_RELAYS.
        from tests.helpers import BOOTSTRAP
        return [*BOOTSTRAP, *AGENT_RELAYS]

    relays.bootstrap = bootstrap  # type: ignore[method-assign]

    async def no_sleep(_: float) -> None:
        return None

    agents = {farm.npub: farm, barn.npub: barn}

    def reader(agent_npub: str) -> HomeReader:
        agent = agents[agent_npub]
        return HomeReader(agent_hex=agent.hex, reader_private_hex=operator.hex(), io=relays, sleep=no_sleep)

    def reader_hex(agent_hex: str) -> HomeReader:
        agent = next(a for a in agents.values() if a.hex == agent_hex)
        return HomeReader(agent_hex=agent.hex, reader_private_hex=operator.hex(), io=relays, sleep=no_sleep)

    async def proven(_npub: str):
        return None

    monkeypatch.setattr(server, "reader", reader)
    monkeypatch.setattr(server, "reader_hex", reader_hex)
    monkeypatch.setattr(server, "relay_io", lambda: relays)
    monkeypatch.setattr(server, "operator_nsec", lambda: operator.hex())
    monkeypatch.setattr(server, "homes_store", lambda: store)
    monkeypatch.setattr(server.runtime, "operator_npub", lambda: operator.public_key.bech32())
    monkeypatch.setattr(server.runtime, "require_caller_proof", proven)
    return farm, barn, store, relays


async def test_my_homes_lists_only_homes_whose_snapshots_name_the_caller(office):
    farm, barn, _, _ = office
    farm.publish(example("farm"))
    barn.publish({**example("barn"), "home": "Barn"})
    out = await _call("my_homes", npub=OWNER_NPUB)
    assert out["total"] == 1
    [home] = out["homes"]
    assert home["agent_npub"] == farm.npub
    assert home["home"] == "Farmhouse" and home["owned"] is True
    assert home["device_count"] == 2
    assert home["nip05"] == "farm@example.com"
    assert home["publishing"] in ("live", "late", "silent")
    assert barn.npub not in {h["agent_npub"] for h in out["homes"]}


async def test_a_stranger_does_not_see_another_owners_home(office):
    farm, _, _, _ = office
    farm.publish(example("farm"))
    out = await _call("my_homes", npub=STRANGER_NPUB)
    assert out["total"] == 0 and out["homes"] == []


async def test_my_homes_pages(office):
    farm, barn, store, _ = office
    farm.publish(example("farm"))
    barn.owners = [OWNER.public_key.hex()]
    barn.publish({**example("barn"), "home": "Barn"})
    first = await _call("my_homes", npub=OWNER_NPUB, limit=1, offset=0)
    second = await _call("my_homes", npub=OWNER_NPUB, limit=1, offset=1)
    assert first["total"] == 2 and len(first["homes"]) == 1
    assert second["homes"][0]["agent_npub"] != first["homes"][0]["agent_npub"]
    assert store.rows == {}


async def test_my_homes_shows_an_owner_where_the_agent_runs(office):
    farm, _, _, _ = office
    farm.publish(example("farm"))
    [home] = (await _call("my_homes", npub=OWNER_NPUB))["homes"]
    assert home["agent_location"] == {"lat": 44.3, "lon": -72.6, "precision": "city",
                                      "place": "Montpelier, VT", "at": "2026-12-28T22:21:07Z"}


async def test_my_homes_says_no_location_when_the_owner_shares_none(office):
    farm, _, _, _ = office
    content = example("farm")
    del content["agent_location"]
    farm.publish(content)
    [home] = (await _call("my_homes", npub=OWNER_NPUB))["homes"]
    assert home["agent_location"] is None


async def test_add_home_saves_a_bookmark_without_granting_a_read(office, monkeypatch):
    farm, barn, _, _ = office
    farm.publish(example("farm"))
    barn.publish({**example("barn"), "home": "Secret barn"})
    added = await _call("add_home", agent_npub=barn.npub, label="The barn", npub=OWNER_NPUB)
    assert added["registered"] is True and added["label"] == "The barn"
    listed = await _call("my_homes", npub=OWNER_NPUB)
    by_npub = {h["agent_npub"]: h for h in listed["homes"]}
    assert farm.npub in by_npub and barn.npub in by_npub
    hidden = by_npub[barn.npub]
    assert hidden["owned"] is False and hidden["home"] == "" and hidden["device_count"] is None
    assert hidden["label"] == "The barn"
    assert hidden["agent_location"] is None
    assert "Secret barn" not in str(listed) and "Montpelier" not in str(hidden)

    monkeypatch.setattr(server.runtime, "debit_or_deny", _charge)
    monkeypatch.setattr(server.runtime, "rollback_debit", _refund)
    monkeypatch.setattr(server.runtime, "inject_low_balance_warning", _passthrough)
    monkeypatch.setattr(server.runtime, "fire_and_forget_demand_increment", lambda *_: None)
    monkeypatch.setattr(server.runtime, "fire_and_forget_supply_increment", lambda *_: None)
    refused = await _call("latest_snapshot", agent_npub=barn.npub, npub=OWNER_NPUB)
    assert refused["success"] is False and "not an owner" in refused["error"]


async def _charge(tool_id, npub, tool_kwargs=None):
    return 1


async def _refund(tool_id, npub, tool_kwargs=None, charged=None):
    return None


async def _passthrough(result, npub):
    return result


async def test_rename_and_remove_a_saved_home(office):
    farm, _, store, _ = office
    farm.publish(example("farm"))
    await _call("add_home", agent_npub=farm.npub, label="Town", npub=OWNER_NPUB)
    renamed = await _call("rename_home", agent_npub=farm.npub, label="Farm", npub=OWNER_NPUB)
    assert renamed["label"] == "Farm"
    listed = await _call("my_homes", npub=OWNER_NPUB)
    assert listed["homes"][0]["label"] == "Farm"
    dropped = await _call("remove_home", agent_npub=farm.npub, npub=OWNER_NPUB)
    assert dropped["registered"] is False and dropped["removed"] is True
    # Removed from this patron's list, bookmark included, though still owned.
    again = await _call("my_homes", npub=OWNER_NPUB)
    assert again["total"] == 0 and again["homes"] == []
    assert store.rows.get(OWNER_NPUB, []) == []


async def test_rename_saves_a_discovered_home(office):
    farm, _, store, _ = office
    farm.publish(example("farm"))
    await _call("rename_home", agent_npub=farm.npub, label="Home farm", npub=OWNER_NPUB)
    listed = await _call("my_homes", npub=OWNER_NPUB)
    assert listed["homes"][0]["label"] == "Home farm" and listed["homes"][0]["registered"] is True
    assert store.rows[OWNER_NPUB][0]["label"] == "Home farm"


async def test_my_homes_needs_proof(office, monkeypatch):
    async def denied(_npub: str):
        return {"success": False, "error": "proof is required"}

    monkeypatch.setattr(server.runtime, "require_caller_proof", denied)
    out = await _call("my_homes", npub=OWNER_NPUB)
    assert out["success"] is False and "proof" in out["error"]


async def test_discovery_honors_the_wrap_limit(office):
    farm, _, _, relays = office
    now = int(time.time())
    for i in range(5):
        farm.publish(example(f"s{i}", iso(now - i)), created_at=now - i)
    from homedata_mcp.homes import scan_snapshots

    forget_scan_cache()
    found = await scan_snapshots(relays, server.operator_nsec(), wrap_limit=2)
    assert farm.hex in found
    queried = [q for _, q in relays.queries if q.get("kinds") == [1059]]
    assert queried and all(q.get("limit") == 2 for q in queried)


async def test_a_home_whose_wraps_never_reach_discovery_relays_is_not_listed_until_saved(office):
    farm, _, _, relays = office
    farm.publish(example("farm"))
    wraps = []
    for url in AGENT_RELAYS:
        wraps.extend(relays.held.pop(url, []))
    relays.held["wss://private.example"] = wraps
    forget_scan_cache()
    empty = await _call("my_homes", npub=OWNER_NPUB)
    assert empty["total"] == 0
    await _call("add_home", agent_npub=farm.npub, label="Farm", npub=OWNER_NPUB)
    # add_home looks the agent up on its NIP-65 relays, which no longer hold
    # the wraps, so the bookmark is listed without ownership or a home name.
    listed = await _call("my_homes", npub=OWNER_NPUB)
    assert listed["total"] == 1
    assert listed["homes"][0]["registered"] is True
    assert listed["homes"][0]["owned"] is False
    assert listed["homes"][0]["home"] == ""


def _with_home(snapshot_id: str, home_id: str, name: str, taken_at: str | None = None) -> dict:
    content = example(snapshot_id, taken_at)
    content["home"] = {"id": home_id, "name": name}
    return content


async def test_two_agents_with_the_same_home_id_unify(office, ledger):
    farm, barn, _, _ = office
    barn.owners = [OWNER.public_key.hex()]
    now = int(time.time())
    farm.publish(_with_home("mac", "home-farm", "Farmhouse", iso(now - 60)), created_at=now - 60)
    barn.publish(_with_home("ipad", "home-farm", "Farmhouse", iso(now)), created_at=now)
    listed = await _call("my_homes", npub=OWNER_NPUB)
    assert listed["total"] == 1
    [home] = listed["homes"]
    assert home["home_id"] == "home-farm" and home["home"] == "Farmhouse"
    assert set(home["agent_npubs"]) == {farm.npub, barn.npub}
    latest = await _call("latest_snapshot", home_id="home-farm", npub=OWNER_NPUB)
    assert latest["taken_at"] == iso(now)
    history = await _call("snapshot_history", home_id="home-farm", npub=OWNER_NPUB)
    assert history["snapshots"] == 2 and history["home_id"] == "home-farm"
    live = await _call("live_snapshot", home_id="home-farm", wait_seconds=2, npub=OWNER_NPUB)
    assert live.get("success") is not False and live["taken_at"] >= iso(now)


async def test_one_agent_with_two_home_ids_stays_two_homes(office, ledger):
    farm, _, _, _ = office
    farm.publish(_with_home("a", "home-a", "Farmhouse") | {"taken_at": iso(time.time())})
    farm.publish(_with_home("b", "home-b", "Barn") | {"taken_at": iso(time.time())})
    listed = await _call("my_homes", npub=OWNER_NPUB)
    assert listed["total"] == 2
    assert {h["home_id"] for h in listed["homes"]} == {"home-a", "home-b"}
    latest = await _call("latest_snapshot", home_id="home-b", npub=OWNER_NPUB)
    assert latest["home"] == "Barn"
    refused = await _call("latest_snapshot", agent_npub=farm.npub, npub=OWNER_NPUB)
    assert refused["success"] is False and "home_id" in refused["error"]


async def test_snapshots_without_a_home_id_fall_back_to_the_agent_npub(office, ledger):
    farm, barn, _, _ = office
    barn.owners = [OWNER.public_key.hex()]
    farm.publish(example("farm") | {"taken_at": iso(time.time())})
    barn.publish({**example("barn"), "home": "Barn", "taken_at": iso(time.time())})
    listed = await _call("my_homes", npub=OWNER_NPUB)
    assert listed["total"] == 2
    assert {h["key"] for h in listed["homes"]} == {farm.npub, barn.npub}
    assert all(h["home_id"] == "" for h in listed["homes"])
    latest = await _call("latest_snapshot", agent_npub=farm.npub, npub=OWNER_NPUB)
    assert latest["home_id"] == "" and latest["home"] == "Farmhouse"


def _agent_devices(device_id: str, temperature: float, extra: dict | None = None) -> list[dict]:
    mudroom = {
        "device_id": device_id,
        "accessory": "Mudroom Sensor",
        "room": "Mudroom",
        "readings": [{"service": "Temperature", "service_type": "8A", "characteristic_type": "11",
                      "name": "Current Temperature", "value": temperature, "unit": "°C",
                      "observed_at": "2026-12-28T23:00:00Z"}],
    }
    devices = [mudroom]
    if extra:
        devices.append(extra)
    return devices


async def test_latest_and_history_merge_the_same_accessory_across_agents(office, ledger):
    farm, barn, _, _ = office
    barn.owners = [OWNER.public_key.hex()]
    now = int(time.time())
    mac = _with_home("mac", "home-farm", "Farmhouse", iso(now - 60))
    mac["devices"] = _agent_devices("mac-mudroom", 18.0, {
        "device_id": "mac-barn", "accessory": "Barn Door", "room": "Barn",
        "readings": [{"service": "Barn Door", "service_type": "80", "characteristic_type": "6A",
                      "name": "Contact", "value": 0, "unit": None, "observed_at": iso(now - 60)}],
    })
    ipad = _with_home("ipad", "home-farm", "Farmhouse", iso(now))
    ipad["devices"] = _agent_devices("ipad-mudroom", 19.5)
    farm.publish(mac, created_at=now - 60)
    barn.publish(ipad, created_at=now)
    latest = await _call("latest_snapshot", home_id="home-farm", npub=OWNER_NPUB)
    assert latest["taken_at"] == iso(now) and latest["home"] == "Farmhouse"
    by_place = {(d["accessory"], d["room"]): d for d in latest["devices"]}
    assert set(by_place) == {("Mudroom Sensor", "Mudroom"), ("Barn Door", "Barn")}
    assert by_place[("Mudroom Sensor", "Mudroom")]["device_id"] == "ipad-mudroom"
    assert by_place[("Mudroom Sensor", "Mudroom")]["readings"][0]["value"] == 19.5
    history = await _call("snapshot_history", home_id="home-farm", npub=OWNER_NPUB)
    places = {(d["accessory"], d["room"]): d for d in history["devices"]}
    assert set(places) == {("Mudroom Sensor", "Mudroom"), ("Barn Door", "Barn")}
    points = places[("Mudroom Sensor", "Mudroom")]["series"][0]["points"]
    assert [value for _, value in points] == [18.0, 19.5]


def test_publishing_matches_the_status_pulse():
    now = 1_000_000
    assert publishing(now, now - 60, 300) == "live"
    assert publishing(now, now - 800, 300) == "late"
    assert publishing(now, now - 10_000, 300) == "silent"
    assert publishing(now, None, 300) == "silent"


# ---------------------------------------------------------------------------
# Removing entries, and folding legacy entries into their home
# ---------------------------------------------------------------------------


def _legacy(snapshot_id: str, taken_at: str) -> dict:
    """A snapshot from a build before ``home.id``: ``home`` is a bare name."""
    return {**example(snapshot_id, taken_at), "home": "Farmhouse"}


async def test_remove_hides_a_discovered_home_for_this_patron_only(office):
    farm, _, store, relays = office
    farm.publish(_with_home("mac", "home-farm", "Farmhouse"))
    listed = await _call("my_homes", npub=OWNER_NPUB)
    assert listed["total"] == 1 and listed["homes"][0]["registered"] is False
    wraps_before = sum(len(v) for v in relays.held.values())

    dropped = await _call("remove_home", home_id="home-farm", npub=OWNER_NPUB)
    assert dropped["removed"] is True and dropped["key"] == "home-farm"
    assert (await _call("my_homes", npub=OWNER_NPUB))["total"] == 0
    assert [h["key"] for h in store.hidden[OWNER_NPUB]] == ["home-farm"]
    # No snapshot was deleted.
    assert sum(len(v) for v in relays.held.values()) == wraps_before
    # Another patron's list is untouched.
    assert store.hidden.get(STRANGER_NPUB, []) == []


async def test_a_removed_home_comes_back_when_it_publishes_again(office):
    farm, _, _, _ = office
    now = int(time.time())
    farm.publish(_with_home("mac", "home-farm", "Farmhouse", iso(now - 600)), created_at=now - 600)
    await _call("remove_home", home_id="home-farm", npub=OWNER_NPUB)
    assert (await _call("my_homes", npub=OWNER_NPUB))["total"] == 0
    farm.publish(_with_home("mac2", "home-farm", "Farmhouse", iso(now + 5)), created_at=now + 5)
    forget_scan_cache()
    back = await _call("my_homes", npub=OWNER_NPUB)
    assert back["total"] == 1 and back["homes"][0]["home_id"] == "home-farm"


async def test_a_removed_legacy_entry_stays_gone_until_it_publishes_again(office):
    farm, _, _, _ = office
    now = int(time.time())
    farm.publish(_legacy("old", iso(now - 3600)), created_at=now - 3600)
    assert (await _call("my_homes", npub=OWNER_NPUB))["homes"][0]["key"] == farm.npub
    await _call("remove_home", agent_npub=farm.npub, npub=OWNER_NPUB)
    assert (await _call("my_homes", npub=OWNER_NPUB))["total"] == 0
    farm.publish(_legacy("old2", iso(now + 5)), created_at=now + 5)
    forget_scan_cache()
    assert (await _call("my_homes", npub=OWNER_NPUB))["total"] == 1


async def test_remove_needs_proof_and_a_known_entry(office, monkeypatch):
    farm, _, store, _ = office
    farm.publish(example("farm"))
    missing = await _call("remove_home", npub=OWNER_NPUB)
    assert missing["success"] is False
    unknown = await _call("remove_home", home_id="no-such-home", npub=OWNER_NPUB)
    assert unknown["success"] is False and store.hidden.get(OWNER_NPUB, []) == []

    async def denied(_npub: str):
        return {"success": False, "error": "proof is required"}

    monkeypatch.setattr(server.runtime, "require_caller_proof", denied)
    out = await _call("remove_home", agent_npub=farm.npub, npub=OWNER_NPUB)
    assert out["success"] is False and "proof" in out["error"]
    assert store.hidden.get(OWNER_NPUB, []) == []


async def test_adding_a_removed_home_again_brings_it_back(office):
    farm, _, _, _ = office
    farm.publish(example("farm"))
    await _call("remove_home", agent_npub=farm.npub, npub=OWNER_NPUB)
    assert (await _call("my_homes", npub=OWNER_NPUB))["total"] == 0
    await _call("add_home", agent_npub=farm.npub, npub=OWNER_NPUB)
    assert (await _call("my_homes", npub=OWNER_NPUB))["total"] == 1


async def test_legacy_snapshots_fold_into_the_same_agents_home(office):
    farm, barn, _, _ = office
    barn.owners = [OWNER.public_key.hex()]
    now = int(time.time())
    # The Mac published before the home-id build, then with it.
    farm.publish(_legacy("mac-old", iso(now - 7200)), created_at=now - 7200)
    farm.publish(_with_home("mac-new", "home-farm", "Farmhouse", iso(now - 60)), created_at=now - 60)
    # The iPad never published an id, so nothing ties it to the home.
    barn.publish(_legacy("ipad-old", iso(now - 3600)), created_at=now - 3600)
    listed = await _call("my_homes", npub=OWNER_NPUB)
    keys = {h["key"] for h in listed["homes"]}
    assert keys == {"home-farm", barn.npub}
    home = next(h for h in listed["homes"] if h["key"] == "home-farm")
    assert home["agent_npubs"] == [farm.npub]


async def test_a_removed_legacy_entry_does_not_come_back_once_folded(office):
    farm, _, _, _ = office
    now = int(time.time())
    farm.publish(_legacy("mac-old", iso(now - 7200)), created_at=now - 7200)
    await _call("remove_home", agent_npub=farm.npub, npub=OWNER_NPUB)
    assert (await _call("my_homes", npub=OWNER_NPUB))["total"] == 0
    farm.publish(_with_home("mac-new", "home-farm", "Farmhouse", iso(now + 5)), created_at=now + 5)
    forget_scan_cache()
    listed = await _call("my_homes", npub=OWNER_NPUB)
    # The legacy entry folded into the home; the home itself was not removed.
    assert [h["key"] for h in listed["homes"]] == ["home-farm"]


async def test_removing_a_home_also_hides_legacy_entries_folded_into_it(office):
    farm, _, store, _ = office
    now = int(time.time())
    farm.publish(_legacy("mac-old", iso(now - 7200)), created_at=now - 7200)
    farm.publish(_with_home("mac-new", "home-farm", "Farmhouse", iso(now - 60)), created_at=now - 60)
    await _call("remove_home", home_id="home-farm", npub=OWNER_NPUB)
    assert (await _call("my_homes", npub=OWNER_NPUB))["total"] == 0
    assert {h["key"] for h in store.hidden[OWNER_NPUB]} == {"home-farm", farm.npub}


async def test_an_agent_with_two_home_ids_keeps_its_legacy_entry(office):
    farm, _, _, _ = office
    farm.publish(_legacy("old", iso(time.time() - 7200)))
    farm.publish(_with_home("a", "home-a", "Farmhouse"))
    farm.publish(_with_home("b", "home-b", "Barn"))
    listed = await _call("my_homes", npub=OWNER_NPUB)
    assert {h["key"] for h in listed["homes"]} == {"home-a", "home-b", farm.npub}


async def test_nip05_falls_back_to_another_agent_of_the_home(office):
    farm, barn, _, relays = office
    barn.owners = [OWNER.public_key.hex()]
    barn.publish_profile("barn@example.com")
    # The newest publisher has no NIP-05 profile.
    for events in relays.held.values():
        events[:] = [e for e in events if not (e.get("kind") == 0 and e.get("pubkey") == farm.hex)]
    now = int(time.time())
    barn.publish(_with_home("ipad", "home-farm", "Farmhouse", iso(now - 60)), created_at=now - 60)
    farm.publish(_with_home("mac", "home-farm", "Farmhouse", iso(now)), created_at=now)
    [home] = (await _call("my_homes", npub=OWNER_NPUB))["homes"]
    assert home["agent_npub"] == farm.npub and home["nip05"] == "barn@example.com"


def test_the_stored_row_reads_the_old_list_and_the_new_record():
    from homedata_mcp.homes import split_record

    farm_npub = OWNER_NPUB
    assert split_record([{"agent_npub": farm_npub, "label": "Farm"}]) == (
        [{"agent_npub": farm_npub, "label": "Farm"}], [])
    saved, hidden = split_record({"saved": [{"agent_npub": farm_npub, "label": ""}],
                                  "hidden": [{"key": "home-farm", "removed_at": 5, "seen_at": 4},
                                             {"key": "", "removed_at": 5}]})
    assert saved == [{"agent_npub": farm_npub, "label": ""}]
    assert hidden == [{"key": "home-farm", "removed_at": 5.0, "seen_at": 4}]


async def test_adding_a_removed_home_by_its_agent_brings_the_home_back(office):
    farm, _, _, _ = office
    farm.publish(_with_home("mac", "home-farm", "Farmhouse"))
    await _call("remove_home", home_id="home-farm", npub=OWNER_NPUB)
    assert (await _call("my_homes", npub=OWNER_NPUB))["total"] == 0
    await _call("add_home", agent_npub=farm.npub, npub=OWNER_NPUB)
    assert (await _call("my_homes", npub=OWNER_NPUB))["total"] == 1


async def test_later_calls_fetch_only_reports_newer_than_those_held(office):
    farm, _, _, relays = office
    now = int(time.time())
    farm.publish(_with_home("a", "home-farm", "Farmhouse", iso(now - 600)), created_at=now - 600)
    from homedata_mcp.homes import scan_snapshots

    first = await scan_snapshots(relays, server.operator_nsec())
    assert len(first[farm.hex]) == 2
    relays.queries.clear()
    farm.publish(_with_home("b", "home-farm", "Farmhouse", iso(now)), created_at=now)
    second = await scan_snapshots(relays, server.operator_nsec())
    assert len(second[farm.hex]) == 4, "the new reports are merged with the held ones"
    asked = [q for _, q in relays.queries if q.get("kinds") == [1059]]
    # Wraps carry the time they were made, so the next fetch starts at the newest wrap held.
    assert asked and all(now - 2 <= q["since"] <= now + 2 for q in asked)


async def test_refresh_merges_the_reports_that_answer_with_those_held(office, ledger):
    farm, _, _, _ = office
    now = int(time.time())
    earlier = _with_home("a", "home-farm", "Farmhouse", iso(now - 60))
    earlier["devices"] = earlier["devices"] + [{
        "device_id": "attic", "accessory": "Attic Sensor", "room": "Attic", "readings": []}]
    farm.publish(earlier, created_at=now - 60)
    live = await _call("live_snapshot", home_id="home-farm", wait_seconds=2, npub=OWNER_NPUB)
    assert live.get("success") is not False
    # The wake answer carries the mudroom and the barn; the attic keeps its held report.
    assert {d["accessory"] for d in live["devices"]} == {"Mudroom Sensor", "Barn Door", "Attic Sensor"}
