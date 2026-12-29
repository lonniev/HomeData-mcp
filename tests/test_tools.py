"""The tools as a caller meets them, through the paid_tool gate."""

from __future__ import annotations

import pytest
from fastmcp import Client
from pynostr.key import PrivateKey

from homedata_mcp import config, server
from homedata_mcp.reader import HomeReader
from tests.helpers import FakeAgent, FakeRelays, example

NPUB = "npub1caller"


@pytest.fixture
def home(monkeypatch):
    """An operator key, an agent that allowlists it, and the server wired to both."""
    operator = PrivateKey()
    relays = FakeRelays()
    agent = FakeAgent(relays, readers=[operator.public_key.hex()])

    async def no_sleep(_: float) -> None:
        return None

    monkeypatch.setattr(config, "_settings", config.Settings(homedata_agent_npub=agent.npub))
    monkeypatch.setattr(server, "reader", lambda: HomeReader(
        agent_hex=agent.hex, reader_private_hex=operator.hex(), io=relays, sleep=no_sleep))
    monkeypatch.setattr(server.runtime, "operator_npub", lambda: operator.public_key.bech32())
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


def test_reads_are_metered_and_the_identity_is_free():
    categories = {ti.capability: ti.category for ti in server.TOOL_REGISTRY.values()}
    assert categories == {"reader_identity": "free", "latest_snapshot": "read",
                          "list_devices": "read", "live_snapshot": "read"}


async def test_reader_identity_names_the_npub_to_allowlist(home):
    out = await _call("reader_identity")
    assert out["reader_npub"] == server.runtime.operator_npub()
    assert out["agent_npub"] == home.npub
    assert out["agent_relays"] == ["wss://relay-a.example", "wss://relay-b.example"]


async def test_reader_identity_without_a_home_says_so(monkeypatch, home):
    monkeypatch.setattr(config, "_settings", config.Settings())
    out = await _call("reader_identity")
    assert out["agent_relays"] == [] and "HOMEDATA_AGENT_NPUB" in out["note"]


async def test_latest_snapshot_returns_the_whole_home(home, ledger):
    home.publish(example("s1"))
    out = await _call("latest_snapshot", npub=NPUB)
    assert out["snapshot_id"] == "s1" and out["complete"] is True
    assert len(out["devices"]) == 2 and out["devices"][0]["readings"]
    assert ledger["refunds"] == []


async def test_nothing_found_costs_nothing(home, ledger):
    out = await _call("latest_snapshot", npub=NPUB)
    assert out["success"] is False and "no snapshot" in out["error"]
    assert ledger["refunds"] == [server.LATEST_SNAPSHOT_UUID]


async def test_a_look_back_past_five_days_is_refused_and_refunded(home, ledger):
    out = await _call("latest_snapshot", within_hours=121, npub=NPUB)
    assert out["success"] is False and ledger["refunds"] == [server.LATEST_SNAPSHOT_UUID]


async def test_list_devices_filters_by_room_and_drops_readings(home, ledger):
    home.publish(example("s1"))
    out = await _call("list_devices", room="barn", npub=NPUB)
    assert [d["accessory"] for d in out["devices"]] == ["Barn Door"]
    assert "readings" not in out["devices"][0]


async def test_live_snapshot_wakes_the_agent(home, ledger):
    out = await _call("live_snapshot", wait_seconds=5, npub=NPUB)
    assert out["complete"] is True and ledger["refunds"] == []


async def test_an_agent_that_never_answers_costs_nothing(home, ledger):
    home.answers_wakes = False
    out = await _call("live_snapshot", wait_seconds=1, npub=NPUB)
    assert out["success"] is False and "did not answer" in out["error"]
    assert ledger["refunds"] == [server.LIVE_SNAPSHOT_UUID]
