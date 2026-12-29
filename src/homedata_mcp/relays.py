"""Asking Nostr relays, once per tool call.

HomeData-mcp holds no subscription: a tool call asks the relays what they
have, gets everything up to EOSE, and closes. Each relay is asked at once
through ``tollbooth.relay_fanout``; publishing is ``tollbooth.nostr_publish``.
"""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from typing import Any

import websocket  # type: ignore[import-untyped]
from tollbooth.nostr_publish import publish_event
from tollbooth.relay_fanout import fan_out

logger = logging.getLogger(__name__)

QUERY_TIMEOUT_SECONDS = 8.0


def _ask(relay_url: str, query: dict[str, Any], timeout: float) -> list[dict[str, Any]]:
    """Every event one relay returns for ``query``, up to its EOSE."""
    sub_id = f"homedata-{uuid.uuid4().hex[:12]}"
    ws = websocket.create_connection(relay_url, timeout=timeout)
    found: list[dict[str, Any]] = []
    try:
        ws.send(json.dumps(["REQ", sub_id, query]))
        while True:
            try:
                frame = json.loads(ws.recv())
            except websocket.WebSocketTimeoutException:
                break  # a relay that never sends EOSE still gave what it had
            if not isinstance(frame, list) or len(frame) < 2 or frame[1] != sub_id:
                continue
            if frame[0] in ("EOSE", "CLOSED"):
                break
            if frame[0] == "EVENT" and len(frame) >= 3 and isinstance(frame[2], dict):
                found.append(frame[2])
    finally:
        ws.close()
    return found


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

    async def query(self, relays: list[str], query: dict[str, Any]) -> list[dict[str, Any]]:
        """Events from every relay that answers, once each."""
        outcomes = await asyncio.to_thread(
            fan_out, relays, lambda url: _ask(url, query, QUERY_TIMEOUT_SECONDS),
            deadline=QUERY_TIMEOUT_SECONDS,
        )
        events: dict[str, dict[str, Any]] = {}
        for outcome in outcomes:
            if not outcome.ok:
                logger.info("relay %s: %s", outcome.relay, outcome.error or outcome.state)
                continue
            for event in outcome.value:
                events.setdefault(str(event.get("id")), event)
        return list(events.values())

    async def publish(self, relays: list[str], event: dict[str, Any]) -> bool:
        """Whether any relay accepted ``event``."""
        return (await publish_event(event, relays)).any_ok
