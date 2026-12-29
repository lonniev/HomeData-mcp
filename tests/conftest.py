"""A reader key, and an agent that allowlists it."""

from __future__ import annotations

import pytest
from pynostr.key import PrivateKey

from homedata_mcp.reader import HomeReader
from tests.helpers import FakeAgent, FakeRelays


async def _no_sleep(_: float) -> None:
    return None


@pytest.fixture
def reader_key() -> PrivateKey:
    return PrivateKey()


@pytest.fixture
def relays() -> FakeRelays:
    return FakeRelays()


@pytest.fixture
def agent(relays, reader_key) -> FakeAgent:
    return FakeAgent(relays, readers=[reader_key.public_key.hex()])


@pytest.fixture
def reader(agent, relays, reader_key) -> HomeReader:
    return HomeReader(agent_hex=agent.hex, reader_private_hex=reader_key.hex(), io=relays, sleep=_no_sleep)
