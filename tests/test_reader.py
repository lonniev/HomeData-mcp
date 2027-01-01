"""A reader against an in-process agent: relays from NIP-65, wraps, wakes."""

from __future__ import annotations

import time

import pytest
from pynostr.key import PrivateKey

from homedata_mcp import giftwrap
from homedata_mcp.reader import HomeReader, NoRelays
from homedata_mcp.spec import WAKE_KIND
from tests.helpers import AGENT_RELAYS, BOOTSTRAP, FakeAgent, example, iso


async def test_relays_come_from_the_agents_newest_signed_list(reader, agent, relays):
    assert await reader.relays() == AGENT_RELAYS
    forged = {"kind": 10002, "pubkey": agent.hex, "created_at": int(time.time()) + 10,
              "tags": [["r", "wss://evil.example"]], "content": "", "id": "00" * 32, "sig": "00" * 64}
    relays.put(BOOTSTRAP, forged)
    assert await reader.relays() == AGENT_RELAYS


async def test_no_relay_list_says_so(relays, reader_key):
    silent = HomeReader(agent_hex=PrivateKey().public_key.hex(), reader_private_hex=reader_key.hex(), io=relays)
    with pytest.raises(NoRelays):
        await silent.relays()


async def test_latest_is_the_newest_snapshot_addressed_here(reader, agent, relays):
    now = int(time.time())
    agent.publish(example("old", iso(now - 600)), created_at=now - 600)
    agent.publish(example("new", iso(now - 60)), created_at=now - 60)
    snaps = await reader.recent(3600)
    snap = snaps[0]
    assert snap.taken_at == iso(now - 60) and {s.taken_at for s in snaps} == {iso(now - 60), iso(now - 600)}
    urls, query = relays.queries[-1]
    assert urls == AGENT_RELAYS
    assert query["#p"] == [reader.reader_hex] and query["kinds"] == [1059]
    # Wraps carry their real time, so the relays are asked for exactly the window.
    assert now - 3600 - 2 <= query["since"] <= now - 3600 + 2


async def test_the_window_is_real_time_with_no_lookback(reader, agent, relays):
    now = int(time.time())
    agent.publish(example("outside", iso(now - 3700)), created_at=now - 3700)
    agent.publish(example("inside", iso(now - 3500)), created_at=now - 3500)
    assert {s.taken_at for s in await reader.recent(3600)} == {iso(now - 3500)}
    assert {s.taken_at for s in await reader.recent(3800)} == {iso(now - 3500), iso(now - 3700)}


async def test_a_limit_goes_to_the_relays(reader, agent, relays):
    agent.publish(example("s1"))
    await reader.recent(3600, limit=10)
    assert relays.queries[-1][1]["limit"] == 10


async def test_a_snapshot_sealed_by_another_key_is_ignored(reader, agent, relays):
    impostor = FakeAgent(relays, readers=[reader.reader_hex])
    impostor.publish(example("forged"))
    assert await reader.recent(3600) == []
    agent.publish(example("real"))
    assert len(await reader.recent(3600)) == 2, "one report per device"


async def test_a_wake_is_answered_by_the_snapshot_that_names_it(reader, agent, relays):
    agent.publish(example("periodic"))
    answered = await reader.wake(timeout=5)
    assert answered and all(s.wakes for s in answered)
    assert len(answered) == 2, "one event per device answers the wake"
    snap = answered[0]
    [sent] = [e for e in relays.held[AGENT_RELAYS[0]] if ["p", agent.hex] in e["tags"]]
    wake = giftwrap.unwrap(sent, agent.key.hex(), author_hex=reader.reader_hex)
    assert wake["kind"] == WAKE_KIND and wake["content"] == "" and wake["tags"] == [["v", "1"]]
    assert wake["id"] in snap.wakes
    expiry = int(next(t[1] for t in sent["tags"] if t[0] == "expiration"))
    assert expiry == wake["created_at"] + 60


async def test_an_agent_that_does_not_answer_gives_nothing(reader, agent):
    agent.answers_wakes = False
    agent.publish(example("periodic"))
    assert await reader.wake(timeout=0) == []


async def test_a_wake_no_relay_accepts_is_an_error(reader, relays):
    relays.accept = False
    with pytest.raises(ValueError, match="no relay"):
        await reader.wake(timeout=5)


async def test_presence_says_which_relays_hold_each_snapshot(reader, agent, relays):
    now = int(time.time())
    agent.publish(example("old", iso(now - 600)), created_at=now - 600)
    agent.publish(example("new", iso(now - 60)), created_at=now - 60)
    relays.held[AGENT_RELAYS[1]] = [e for e in relays.held[AGENT_RELAYS[1]]][:-2]  # one relay lost the newest snapshot
    found = await reader.presence(3600)
    assert found.relays == AGENT_RELAYS
    assert list(dict.fromkeys(s.taken_at for s in found.snapshots)) == [iso(now - 60), iso(now - 600)]
    by_time = {}
    for s in found.snapshots:
        by_time.setdefault(s.taken_at, set()).update(found.held_by[s.report_id])
    assert by_time == {iso(now - 60): {AGENT_RELAYS[0]}, iso(now - 600): set(AGENT_RELAYS)}
    assert {a.state for a in found.answers.values()} == {"answered"}
    # Each relay's answer is kept apart, for exactly the window.
    asked = [(urls, q) for urls, q in relays.queries if q.get("kinds") == [1059]]
    assert sorted(urls[0] for urls, _ in asked) == sorted(AGENT_RELAYS)
    assert all(len(urls) == 1 and now - 3600 - 2 <= q["since"] <= now - 3600 + 2 for urls, q in asked)


async def test_a_relay_missing_only_the_last_device_still_holds_the_newest_publish(reader, agent, relays):
    # The app times each device's report on its own, so one publish spans seconds.
    now = int(time.time())
    agent.publish(example("old", iso(now - 300)), created_at=now - 300)
    for ago in (4, 2, 0):
        agent.publish(example(f"d{ago}", iso(now - ago)), created_at=now - ago)
    relays.held[AGENT_RELAYS[1]] = relays.held[AGENT_RELAYS[1]][:-2]  # the last reports never arrived
    assert (await reader.presence(3600)).newest_on() == AGENT_RELAYS
    relays.held[AGENT_RELAYS[1]] = relays.held[AGENT_RELAYS[1]][:2]  # only the previous publish is left
    assert (await reader.presence(3600)).newest_on() == [AGENT_RELAYS[0]]
