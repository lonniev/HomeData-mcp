"""The tools as a caller meets them, through the paid_tool gate."""

from __future__ import annotations

import json
import time

import pytest
from fastmcp import Client
from pynostr.key import PrivateKey

from homedata_mcp import server
from homedata_mcp.reader import HomeReader
from homedata_mcp.relays import RelayAnswer
from tests.helpers import AGENT_RELAYS, BOOTSTRAP, FakeAgent, FakeRelays, example, iso

OWNER, STRANGER = PrivateKey(), PrivateKey()
OWNER_NPUB, STRANGER_NPUB = OWNER.public_key.bech32(), STRANGER.public_key.bech32()


@pytest.fixture
def home(monkeypatch):
    """An operator key, an agent that allowlists it and names OWNER, and the server wired to both."""
    operator = PrivateKey()
    relays = FakeRelays()
    agent = FakeAgent(relays, readers=[operator.public_key.hex()], owners=[OWNER.public_key.hex()])

    async def no_sleep(_: float) -> None:
        return None

    def reader(agent_npub: str) -> HomeReader:
        assert agent_npub == agent.npub
        return HomeReader(agent_hex=agent.hex, reader_private_hex=operator.hex(), io=relays, sleep=no_sleep)

    def reader_hex(agent_hex: str) -> HomeReader:
        assert agent_hex == agent.hex
        return HomeReader(agent_hex=agent.hex, reader_private_hex=operator.hex(), io=relays, sleep=no_sleep)

    async def bootstrap() -> list[str]:
        from tests.helpers import AGENT_RELAYS, BOOTSTRAP
        return [*BOOTSTRAP, *AGENT_RELAYS]

    relays.bootstrap = bootstrap  # type: ignore[method-assign]
    monkeypatch.setattr(server, "reader", reader)
    monkeypatch.setattr(server, "reader_hex", reader_hex)
    monkeypatch.setattr(server, "relay_io", lambda: relays)
    monkeypatch.setattr(server, "operator_nsec", lambda: operator.hex())
    monkeypatch.setattr(server.runtime, "operator_npub", lambda: operator.public_key.bech32())
    from homedata_mcp.homes import forget_scan_cache
    forget_scan_cache()
    return agent


@pytest.fixture
def ledger(monkeypatch):
    """Stand in for the Tollbooth ledger: charge 1 sat a call, record refunds."""
    book = {"debits": [], "refunds": []}

    async def debit_or_deny(tool_id, npub, tool_kwargs=None):
        book["debits"].append(tool_id)
        return 1

    async def rollback_debit(tool_id, npub, tool_kwargs=None, charged=None):
        book["refunds"].append(tool_id)

    async def passthrough(result, npub):
        return result

    monkeypatch.setattr(server.runtime, "debit_or_deny", debit_or_deny)
    monkeypatch.setattr(server.runtime, "rollback_debit", rollback_debit)
    monkeypatch.setattr(server.runtime, "inject_low_balance_warning", passthrough)
    monkeypatch.setattr(server.runtime, "fire_and_forget_demand_increment", lambda *_: None)
    monkeypatch.setattr(server.runtime, "fire_and_forget_supply_increment", lambda *_: None)
    return book


async def _call(name: str, **args):
    async with Client(server.mcp) as client:
        return (await client.call_tool(f"homedata_{name}", args, raise_on_error=False)).structured_content


def _wakes(agent: FakeAgent) -> list[dict]:
    return [e for e in agent.relays.held.get(AGENT_RELAYS[0], []) if ["p", agent.hex] in e["tags"]]


def test_reads_are_metered_and_the_identity_is_free():
    categories = {ti.capability: ti.category for ti in server.TOOL_REGISTRY.values()}
    assert categories == {"reader_identity": "free", "agent_status": "free", "my_homes": "free",
                          "add_home": "free", "remove_home": "free", "rename_home": "free",
                          "latest_snapshot": "read", "list_devices": "read", "live_snapshot": "read",
                          "snapshot_history": "read", "home_status": "read"}


async def test_reader_identity_names_the_npub_to_allowlist(home):
    out = await _call("reader_identity", agent_npub=home.npub)
    assert out["reader_npub"] == server.runtime.operator_npub()
    assert out["agent_relays"] == AGENT_RELAYS


async def test_reader_identity_without_a_home_names_only_the_reader(home):
    out = await _call("reader_identity")
    assert set(out) == {"reader_npub", "spec"}


async def test_an_owner_gets_the_whole_home(home, ledger):
    home.publish(example("s1", iso(time.time())))
    out = await _call("latest_snapshot", agent_npub=home.npub, npub=OWNER_NPUB)
    assert "snapshot_id" not in out and "complete" not in out
    assert len(out["devices"]) == 2 and out["devices"][0]["readings"]
    assert ledger["refunds"] == []


async def test_a_device_that_has_not_changed_is_still_in_the_home(home, ledger):
    now = int(time.time())
    mudroom, barn = example()["devices"]
    barn["readings"][0]["previous"] = 0
    home.publish(example("s1", iso(now - 5 * 3600)) | {"devices": [mudroom]}, created_at=now - 5 * 3600)
    home.publish(example("s2", iso(now)) | {"devices": [barn]}, created_at=now)
    out = await _call("latest_snapshot", agent_npub=home.npub, npub=OWNER_NPUB)
    assert [d["room"] for d in out["devices"]] == ["Barn", "Mudroom"]
    assert out["devices"][0]["readings"][0]["previous"] == 0
    listed = await _call("list_devices", agent_npub=home.npub, npub=OWNER_NPUB)
    assert len(listed["devices"]) == 2


async def test_a_home_that_stopped_reporting_is_not_served_as_current(home, ledger):
    then = int(time.time()) - 2 * 3600
    home.publish(example("s1", iso(then)), created_at=then)
    out = await _call("latest_snapshot", agent_npub=home.npub, npub=OWNER_NPUB)
    assert out["success"] is False and "no snapshot" in out["error"]
    assert ledger["refunds"] == [server.LATEST_SNAPSHOT_UUID]
    assert len((await _call("latest_snapshot", agent_npub=home.npub, within_hours=3, npub=OWNER_NPUB))["devices"]) == 2


async def test_a_non_owner_is_refused_and_refunded(home, ledger):
    home.publish(example("s1"))
    out = await _call("latest_snapshot", agent_npub=home.npub, npub=STRANGER_NPUB)
    assert out["success"] is False and "not an owner" in out["error"]
    assert ledger["refunds"] == [server.LATEST_SNAPSHOT_UUID]


async def test_owners_are_the_newest_snapshots(home, ledger):
    now = int(time.time())
    home.publish(example("s1", iso(now - 60)), created_at=now - 60)
    home.owners = [STRANGER.public_key.hex()]
    home.publish(example("s2", iso(now)), created_at=now)
    out = await _call("latest_snapshot", agent_npub=home.npub, npub=OWNER_NPUB)
    assert out["success"] is False and "not an owner" in out["error"]


async def test_nothing_found_costs_nothing(home, ledger):
    out = await _call("latest_snapshot", agent_npub=home.npub, npub=OWNER_NPUB)
    assert out["success"] is False and "no snapshot" in out["error"]
    assert ledger["refunds"] == [server.LATEST_SNAPSHOT_UUID]


async def test_a_look_back_past_five_days_is_refused_and_refunded(home, ledger):
    out = await _call("latest_snapshot", agent_npub=home.npub, within_hours=121, npub=OWNER_NPUB)
    assert out["success"] is False and ledger["refunds"] == [server.LATEST_SNAPSHOT_UUID]


async def test_list_devices_filters_by_room_and_drops_readings(home, ledger):
    home.publish(example("s1", iso(time.time())))
    out = await _call("list_devices", agent_npub=home.npub, room="barn", npub=OWNER_NPUB)
    assert [d["accessory"] for d in out["devices"]] == ["Barn Door"]
    assert "readings" not in out["devices"][0]


async def test_list_devices_refuses_a_non_owner(home, ledger):
    home.publish(example("s1"))
    out = await _call("list_devices", agent_npub=home.npub, npub=STRANGER_NPUB)
    assert out["success"] is False and ledger["refunds"] == [server.LIST_DEVICES_UUID]


async def test_live_snapshot_wakes_the_agent_for_an_owner(home, ledger):
    home.publish(example("periodic"))
    out = await _call("live_snapshot", agent_npub=home.npub, wait_seconds=5, npub=OWNER_NPUB)
    assert out["taken_at"] > example()["taken_at"] and len(out["devices"]) == 2
    assert ledger["refunds"] == [] and len(_wakes(home)) == 1


async def test_a_non_owner_never_wakes_the_agent(home, ledger):
    home.publish(example("periodic"))
    out = await _call("live_snapshot", agent_npub=home.npub, wait_seconds=5, npub=STRANGER_NPUB)
    assert out["success"] is False and "not an owner" in out["error"]
    assert _wakes(home) == [] and ledger["refunds"] == [server.LIVE_SNAPSHOT_UUID]


async def test_an_agent_that_never_answers_costs_nothing(home, ledger):
    home.publish(example("periodic"))
    home.answers_wakes = False
    out = await _call("live_snapshot", agent_npub=home.npub, wait_seconds=1, npub=OWNER_NPUB)
    assert out["success"] is False
    assert out["error_code"] == server.APP_TIMEOUT
    assert out["error_code"] != "tool_input_invalid"
    assert "did not answer" in out["error"]
    assert ledger["debits"] == [server.LIVE_SNAPSHOT_UUID]
    assert ledger["refunds"] == [server.LIVE_SNAPSHOT_UUID]


async def test_a_live_wait_outside_the_allowed_range_is_invalid_input(home, ledger):
    home.publish(example("periodic"))
    out = await _call("live_snapshot", agent_npub=home.npub, wait_seconds=0, npub=OWNER_NPUB)
    assert out["success"] is False and out["error_code"] == "tool_input_invalid"
    assert "wait_seconds" in out["error"]
    assert ledger["refunds"] == [server.LIVE_SNAPSHOT_UUID]


async def test_agent_status_times_the_snapshots_and_says_where_the_newest_is(home):
    now = int(time.time())
    for ago in (900, 600, 300):
        home.publish(example(f"s{ago}", iso(now - ago)), created_at=now - ago)
    out = await _call("agent_status", agent_npub=home.npub)
    assert out["relays"] == AGENT_RELAYS and out["newest_on"] == AGENT_RELAYS
    assert out["snapshots"] == 3 and out["times"] == [now - 300, now - 600, now - 900]
    assert out["typical_gap_seconds"] == 300
    assert out["newest_at"] == iso(now - 300) and out["oldest_at"] == iso(now - 900)


async def test_agent_status_says_why_a_relay_returned_nothing(home):
    home.publish(example("s1"))
    home.relays.answers[AGENT_RELAYS[0]] = RelayAnswer(state="refused", reason="rate-limited: " + "x" * 500)
    out = await _call("agent_status", agent_npub=home.npub)
    assert out["newest_on"] == [AGENT_RELAYS[1]] and out["snapshots"] == 1
    refused = out["relay_answers"][AGENT_RELAYS[0]]
    assert refused["state"] == "refused" and refused["reason"].startswith("rate-limited: ") and len(refused["reason"]) == 200
    assert out["relay_answers"][AGENT_RELAYS[1]] == {"state": "answered", "reason": ""}


async def test_agent_status_gives_away_no_reading_device_home_or_owner(home):
    home.publish(example("s1"))
    text = json.dumps(await _call("agent_status", agent_npub=home.npub))
    for secret in ("Farmhouse", "Mudroom", "Barn", "18.4", "readings", OWNER.public_key.hex(), OWNER_NPUB,
                   "agent_location", "Montpelier", "44.3"):
        assert secret not in text


async def test_agent_status_of_a_silent_agent_says_why(home):
    home.relays.held[BOOTSTRAP[0]] = []  # no relay list anywhere
    out = await _call("agent_status", agent_npub=home.npub)
    assert out["relays"] == [] and out["snapshots"] == 0 and "relay list" in out["note"]


async def test_agent_status_with_nothing_published_yet(home):
    out = await _call("agent_status", agent_npub=home.npub)
    assert out["snapshots"] == 0 and out["typical_gap_seconds"] is None and "newest_at" not in out


async def test_an_owner_gets_each_devices_history(home, ledger):
    now = int(time.time())
    home.publish(example("s1", iso(now - 600)), created_at=now - 600)
    home.publish(example("s2", iso(now - 300)), created_at=now - 300)
    out = await _call("snapshot_history", agent_npub=home.npub, npub=OWNER_NPUB)
    assert out["snapshots"] == 2 and out["home"] == "Farmhouse"
    assert sorted(d["accessory"] for d in out["devices"]) == ["Barn Door", "Mudroom Sensor"]
    mudroom = next(d for d in out["devices"] if d["accessory"] == "Mudroom Sensor")
    assert [line["name"] for line in mudroom["series"]] == ["Current Temperature", "Current Relative Humidity"]
    assert ledger["refunds"] == []


async def test_history_refuses_a_non_owner_and_refunds(home, ledger):
    home.publish(example("s1"))
    out = await _call("snapshot_history", agent_npub=home.npub, npub=STRANGER_NPUB)
    assert out["success"] is False and "not an owner" in out["error"]
    assert ledger["refunds"] == [server.SNAPSHOT_HISTORY_UUID]


async def test_empty_history_costs_nothing(home, ledger):
    out = await _call("snapshot_history", agent_npub=home.npub, npub=OWNER_NPUB)
    assert out["success"] is False and "no snapshot" in out["error"]
    assert ledger["refunds"] == [server.SNAPSHOT_HISTORY_UUID]
