"""Asking Nostr relays, once per tool call.

HomeData-mcp holds no subscription: a tool call asks the relays what they
have, gets everything up to EOSE, and closes. Each relay is asked at once
through ``tollbooth.relay_fanout``; publishing is ``tollbooth.nostr_publish``.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

import websocket  # type: ignore[import-untyped]
from tollbooth.nostr_publish import publish_event
from tollbooth.relay_fanout import fan_out

logger = logging.getLogger(__name__)

#: How long a caller waits for the relays.
QUERY_TIMEOUT_SECONDS = 8.0
#: How long one relay is read: less than the caller waits, so a relay that is
#: still sending then hands over what it has sent instead of being dropped.
READ_SECONDS = 7.5

#: What a relay did with a question. ``partial``: still sending when time ran out.
ANSWERED, PARTIAL, REFUSED, UNREACHABLE = "answered", "partial", "refused", "unreachable"


@dataclass(frozen=True)
class RelayAnswer:
    """One relay's events, and how it answered. ``reason`` is the relay's own
    words when it refused, or what went wrong when it did not answer."""

    events: list[dict[str, Any]] = field(default_factory=list)
    state: str = ANSWERED
    reason: str = ""


def _ask(relay_url: str, query: dict[str, Any], budget: float) -> RelayAnswer:
    """What one relay returns for ``query`` up to its EOSE, or within ``budget`` seconds."""
    ends = time.monotonic() + budget
    sub_id = f"homedata-{uuid.uuid4().hex[:12]}"
    ws = websocket.create_connection(relay_url, timeout=budget)
    found: list[dict[str, Any]] = []
    try:
        ws.send(json.dumps(["REQ", sub_id, query]))
        while (left := ends - time.monotonic()) > 0:
            ws.settimeout(left)
            try:
                frame = json.loads(ws.recv())
            except websocket.WebSocketTimeoutException:
                break
            if not isinstance(frame, list) or len(frame) < 2 or frame[1] != sub_id:
                continue
            if frame[0] == "EOSE":
                return RelayAnswer(found)
            if frame[0] == "CLOSED":
                return RelayAnswer(found, REFUSED, str(frame[2]) if len(frame) > 2 else "")
            if frame[0] == "EVENT" and len(frame) >= 3 and isinstance(frame[2], dict):
                found.append(frame[2])
    finally:
        # Do not wait for the relay's closing frame: by default that is up to
        # 3 more seconds, which can outlast the caller and lose the answer.
        ws.close(timeout=0)
    if found:
        return RelayAnswer(found, PARTIAL, f"still sending after {budget:g}s")
    return RelayAnswer(found, UNREACHABLE, f"no answer within {budget:g}s")


class NostrRelays:
    """The relay I/O a reader needs: bootstrap relays, query, publish."""

    def __init__(self, override: str | None = None) -> None:
        self._override = [r.strip() for r in (override or "").split(",") if r.strip()]

    async def bootstrap(self) -> list[str]:
        """Where to look for an agent's relay list: the override, else the DPYC set."""
        if self._override:
            return list(self._override)
        from tollbooth.relay_registry import ensure_relays_seeded, get_relays

        await ensure_relays_seeded()
        return list(get_relays())

    async def ask(self, relays: list[str], query: dict[str, Any]) -> dict[str, RelayAnswer]:
        """Each relay's own answer, by URL; all are asked at once."""
        outcomes = await asyncio.to_thread(
            fan_out, relays, lambda url: _ask(url, query, READ_SECONDS),
            deadline=QUERY_TIMEOUT_SECONDS,
        )
        answers = {o.relay: o.value if o.ok else RelayAnswer(state=UNREACHABLE, reason=o.error or o.state)
                   for o in outcomes}
        for url, answer in answers.items():
            if answer.state != ANSWERED:
                logger.warning("relay %s: %s (%s), %d events", url, answer.state, answer.reason, len(answer.events))
        return answers

    async def query(self, relays: list[str], query: dict[str, Any]) -> list[dict[str, Any]]:
        """Events from every relay that answers, once each."""
        events: dict[str, dict[str, Any]] = {}
        for answer in (await self.ask(relays, query)).values():
            for event in answer.events:
                events.setdefault(str(event.get("id")), event)
        return list(events.values())

    async def publish(self, relays: list[str], event: dict[str, Any]) -> bool:
        """Whether any relay accepted ``event``."""
        return (await publish_event(event, relays)).any_ok
