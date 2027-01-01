"""Asking real websocket relays: what each one did with the question."""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Callable, Iterator

import pytest
from websockets.sync.server import ServerConnection, serve

from homedata_mcp import relays
from homedata_mcp.relays import ANSWERED, PARTIAL, REFUSED, UNREACHABLE, NostrRelays

QUERY = {"kinds": [1059]}


@pytest.fixture
def relay() -> Iterator[Callable[[Callable[[ServerConnection, str], None]], str]]:
    """Start a loopback relay that answers each REQ with ``behave(ws, sub_id)``."""
    servers = []

    def start(behave: Callable[[ServerConnection, str], None]) -> str:
        def handler(ws: ServerConnection) -> None:
            try:
                behave(ws, json.loads(ws.recv())[1])
            except Exception:  # noqa: BLE001 — the reader hung up
                return

        server = serve(handler, "127.0.0.1", 0)
        servers.append(server)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        return f"ws://127.0.0.1:{server.socket.getsockname()[1]}"

    yield start
    for server in servers:
        server.shutdown()


def _event(ws: ServerConnection, sub: str, ident: str) -> None:
    ws.send(json.dumps(["EVENT", sub, {"id": ident}]))


@pytest.fixture(autouse=True)
def _short_budget(monkeypatch):
    monkeypatch.setattr(relays, "QUERY_TIMEOUT_SECONDS", 1.0)
    monkeypatch.setattr(relays, "READ_SECONDS", 0.6)


async def test_a_relay_still_sending_keeps_what_it_sent(relay):
    def stream(ws, sub):
        for n in range(1000):
            _event(ws, sub, str(n))
            time.sleep(0.02)

    slow = relay(stream)
    answer = (await NostrRelays().ask([slow], QUERY))[slow]
    assert answer.state == PARTIAL and answer.events[0] == {"id": "0"}
    assert await NostrRelays().query([slow], QUERY), "a slow relay's events are not thrown away"


async def test_a_refusal_keeps_the_relays_reason(relay):
    url = relay(lambda ws, sub: ws.send(json.dumps(["CLOSED", sub, "rate-limited: slow down"])))
    answer = (await NostrRelays().ask([url], QUERY))[url]
    assert (answer.state, answer.reason) == (REFUSED, "rate-limited: slow down")


async def test_one_silent_or_dead_relay_does_not_hide_the_others(relay):
    def good(ws, sub):
        _event(ws, sub, "a")
        ws.send(json.dumps(["EOSE", sub]))

    fine, silent, dead = relay(good), relay(lambda ws, sub: time.sleep(2)), "ws://127.0.0.1:1"
    answers = await NostrRelays().ask([silent, fine, dead], QUERY)
    assert {url: a.state for url, a in answers.items()} == {
        silent: UNREACHABLE, fine: ANSWERED, dead: UNREACHABLE}
    assert answers[fine].events == [{"id": "a"}] and answers[dead].reason


async def test_an_answer_does_not_wait_for_the_relays_closing_frame(relay):
    def never_closes(ws, sub):
        _event(ws, sub, "a")
        ws.send(json.dumps(["EOSE", sub]))
        ws.recv_bufsize = 0
        time.sleep(2)

    url = relay(never_closes)
    answer = (await NostrRelays().ask([url], QUERY))[url]
    assert answer.state == ANSWERED and answer.events == [{"id": "a"}]
