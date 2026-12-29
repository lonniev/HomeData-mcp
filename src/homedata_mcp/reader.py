"""Reading one HomeData agent's snapshots from the relays it names.

The agent's npub is all a reader starts from: its NIP-65 list says where it
publishes, and the wraps addressed to this reader there are the history,
up to the five days they live. Nothing is stored here.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, Protocol

from homedata_mcp import giftwrap
from homedata_mcp.spec import (
    SNAPSHOT_KIND,
    SPEC_VERSION,
    WAKE_KIND,
    WAKE_TTL_SECONDS,
    Snapshot,
    assemble,
)

RELAY_LIST_KIND = 10002
#: How long a wake waits between asking the relays for its answer.
WAKE_RECHECK_SECONDS = 2.0


class RelayIO(Protocol):
    async def bootstrap(self) -> list[str]: ...
    async def query(self, relays: list[str], query: dict[str, Any]) -> list[dict[str, Any]]: ...
    async def publish(self, relays: list[str], event: dict[str, Any]) -> bool: ...


class NoRelays(ValueError):
    """The agent has published no relay list a reader can find."""


@dataclass
class HomeReader:
    agent_hex: str
    reader_private_hex: str
    io: RelayIO
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep
    reader_hex: str = field(init=False)

    def __post_init__(self) -> None:
        self.reader_hex = giftwrap.public_hex(self.reader_private_hex)

    async def relays(self) -> list[str]:
        """The agent's relays, from its newest signed NIP-65 list."""
        found = await self.io.query(await self.io.bootstrap(),
                                    {"kinds": [RELAY_LIST_KIND], "authors": [self.agent_hex]})
        lists = [e for e in found if e.get("kind") == RELAY_LIST_KIND
                 and e.get("pubkey") == self.agent_hex and giftwrap.signed(e)]
        if not lists:
            raise NoRelays("the HomeData agent has published no relay list; is it running?")
        newest = max(lists, key=lambda e: e["created_at"])
        urls = [t[1] for t in newest["tags"] if isinstance(t, list) and len(t) > 1 and t[0] == "r"]
        if not urls:
            raise NoRelays("the HomeData agent's relay list is empty")
        return list(dict.fromkeys(urls))

    async def snapshots(self, since: float, relays: list[str],
                        opened: dict[str, dict[str, Any] | None] | None = None,
                        limit: int | None = None) -> list[Snapshot]:
        """Snapshots taken since ``since``, newest first.

        The agent's wraps carry their real ``created_at``, so ``since`` and
        ``limit`` (the newest wraps only) go to the relays as they are.
        ``opened`` caches each wrap's rumor (or None) by wrap id, so asking
        again in the same call does not open a wrap twice.
        """
        opened = {} if opened is None else opened
        query: dict[str, Any] = {"kinds": [giftwrap.WRAP_KIND], "#p": [self.reader_hex], "since": int(since)}
        if limit is not None:
            query["limit"] = limit
        wraps = await self.io.query(relays, query)
        for event in wraps:
            key = str(event.get("id"))
            if key in opened:
                continue
            try:
                opened[key] = giftwrap.unwrap(event, self.reader_private_hex, author_hex=self.agent_hex)
            except giftwrap.Unreadable:
                opened[key] = None
        return assemble([r for r in opened.values()
                         if r and r["kind"] == SNAPSHOT_KIND and r["created_at"] >= since])

    async def recent(self, within_seconds: float, limit: int | None = None) -> list[Snapshot]:
        """Snapshots from the last ``within_seconds``, newest first."""
        return await self.snapshots(time.time() - within_seconds, await self.relays(), limit=limit)

    async def wake(self, timeout: float) -> Snapshot | None:
        """Ask the agent to publish now; the snapshot that answers, or None."""
        relays = await self.relays()
        asked = giftwrap.rumor(WAKE_KIND, "", [["v", str(SPEC_VERSION)]], self.reader_hex)
        sent = giftwrap.wrap(asked, self.reader_private_hex, self.agent_hex,
                             expires_at=asked["created_at"] + WAKE_TTL_SECONDS)
        if not await self.io.publish(relays, sent):
            raise ValueError("the wake reached no relay")
        deadline = time.monotonic() + timeout
        opened: dict[str, dict[str, Any] | None] = {}
        while True:
            for snap in await self.snapshots(asked["created_at"] - WAKE_TTL_SECONDS, relays, opened):
                if asked["id"] in snap.wakes:
                    return snap
            if time.monotonic() >= deadline:
                return None
            await self.sleep(WAKE_RECHECK_SECONDS)
