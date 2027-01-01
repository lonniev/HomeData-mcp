"""A HomeData agent and the relays it publishes to, in process.

The agent side follows SPEC.md: it publishes a NIP-65 list, names the
home's owners in each snapshot, wraps it once per allowlisted reader with
its real ``created_at``, and answers an allowlisted wake with
a fresh snapshot tagged ``wake``. Snapshot content is the spec's own
example (fixtures/snapshot.json).
"""

from __future__ import annotations

import copy
import json
import pathlib
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

from pynostr.key import PrivateKey
from tollbooth.nostr_publish import build_relay_list_event

from homedata_mcp import giftwrap
from homedata_mcp.relays import RelayAnswer
from homedata_mcp.spec import HISTORY_SECONDS, SNAPSHOT_KIND, WAKE_KIND

BOOTSTRAP = ["wss://bootstrap.example"]
AGENT_RELAYS = ["wss://relay-a.example", "wss://relay-b.example"]
EXAMPLE = json.loads((pathlib.Path(__file__).parent / "fixtures" / "snapshot.json").read_text())


def example(snapshot_id: str | None = None, taken_at: str | None = None) -> dict[str, Any]:
    content = copy.deepcopy(EXAMPLE)
    if snapshot_id:
        content["snapshot_id"] = snapshot_id
    if taken_at:
        content["taken_at"] = taken_at
    return content


def iso(epoch: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))


def _matches(event: dict[str, Any], query: dict[str, Any]) -> bool:
    tags = event.get("tags", [])
    return (event["kind"] in query.get("kinds", [event["kind"]])
            and event["pubkey"] in query.get("authors", [event["pubkey"]])
            and all(any(t[:2] == ["p", p] for t in tags) for p in query.get("#p", []))
            and event["created_at"] >= query.get("since", 0))


@dataclass
class FakeRelays:
    """Relays keyed by URL; ``on_publish`` hooks stand in for subscribers."""

    held: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    queries: list[tuple[list[str], dict[str, Any]]] = field(default_factory=list)
    on_publish: list[Any] = field(default_factory=list)
    accept: bool = True
    #: A relay's canned answer, in place of what it holds.
    answers: dict[str, RelayAnswer] = field(default_factory=dict)

    async def bootstrap(self) -> list[str]:
        return list(BOOTSTRAP)

    def put(self, relays: list[str], event: dict[str, Any]) -> None:
        for url in relays:
            self.held.setdefault(url, []).append(event)

    async def query(self, relays: list[str], query: dict[str, Any]) -> list[dict[str, Any]]:
        self.queries.append((list(relays), dict(query)))
        found = {e["id"]: e for url in relays for e in self.held.get(url, []) if _matches(e, query)}
        events = sorted(found.values(), key=lambda e: e["created_at"], reverse=True)
        limit = query.get("limit")
        return events[:limit] if isinstance(limit, int) else events

    async def ask(self, relays: list[str], query: dict[str, Any]) -> dict[str, RelayAnswer]:
        return {url: self.answers.get(url) or RelayAnswer(await self.query([url], query)) for url in relays}

    async def publish(self, relays: list[str], event: dict[str, Any]) -> bool:
        if not self.accept:
            return False
        self.put(relays, event)
        for hook in self.on_publish:
            hook(relays, event)
        return True


@dataclass
class FakeAgent:
    relays: FakeRelays
    readers: list[str]
    owners: list[str] = field(default_factory=list)
    key: PrivateKey = field(default_factory=PrivateKey)
    answers_wakes: bool = True

    def __post_init__(self) -> None:
        self.relays.put(BOOTSTRAP, build_relay_list_event(self.key.hex(), AGENT_RELAYS))
        self.relays.on_publish.append(self._hear)

    @property
    def hex(self) -> str:
        return self.key.public_key.hex()

    @property
    def npub(self) -> str:
        return self.key.public_key.bech32()

    def publish_profile(self, nip05: str = "", name: str = "HomeData agent") -> None:
        """The agent's public kind 0, as SPEC.md says it goes out at startup."""
        from pynostr.event import Event

        event = Event(kind=0, content=json.dumps({"name": name, "about": "", "nip05": nip05}),
                      pubkey=self.hex)
        event.sign(self.key.hex())
        self.relays.put(BOOTSTRAP, event.to_dict())

    def publish(self, content: dict[str, Any], *,
                wakes: tuple[str, ...] = (), created_at: int | None = None,
                version: str = "2") -> None:
        """One gift wrap per device, as SPEC.md v2 says; one with no device when there are none."""
        content = {"owners": self.owners, **content}
        devices = content.pop("devices", None)
        if devices is None and "device" not in content:
            devices = []
        for device in devices or [content.get("device")]:
            one = {**content, "v": int(version)} | ({"device": device} if device is not None else {})
            self._wrap(one, wakes, created_at, version)

    def _wrap(self, content: dict[str, Any], wakes: tuple[str, ...], created_at: int | None,
              version: str) -> None:
        tags = [["v", version], *(["wake", w] for w in wakes)]
        inner = giftwrap.rumor(SNAPSHOT_KIND, json.dumps(content), tags, self.hex, created_at)
        for reader in self.readers:
            self.relays.put(AGENT_RELAYS, giftwrap.wrap(inner, self.key.hex(), reader,
                                                        expires_at=inner["created_at"] + HISTORY_SECONDS))

    def _hear(self, relays: list[str], event: dict[str, Any]) -> None:
        """Answer a wake the way SPEC.md says: allowlisted, fresh, kind 4361."""
        if not self.answers_wakes or not any(t[:2] == ["p", self.hex] for t in event["tags"]):
            return
        for reader in self.readers:
            try:
                wake = giftwrap.unwrap(event, self.key.hex(), author_hex=reader)
            except giftwrap.Unreadable:
                continue
            if wake["kind"] == WAKE_KIND and time.time() - wake["created_at"] <= 60:
                self.publish(example(str(uuid.uuid4()), iso(time.time())), wakes=(wake["id"],))
            return
