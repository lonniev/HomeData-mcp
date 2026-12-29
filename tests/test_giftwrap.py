"""NIP-59 round trips through the wheel's NIP-44, and every way a wrap is refused."""

from __future__ import annotations

import json

import pytest
from pynostr.event import Event
from pynostr.key import PrivateKey
from tollbooth import nip44

from homedata_mcp import giftwrap
from homedata_mcp.spec import SNAPSHOT_KIND
from tests.helpers import EXAMPLE

AUTHOR, READER = PrivateKey(), PrivateKey()


def _wrapped(author: PrivateKey = AUTHOR, to: PrivateKey = READER) -> tuple[dict, dict]:
    inner = giftwrap.rumor(SNAPSHOT_KIND, json.dumps(EXAMPLE), [["v", "1"], ["part", "1", "1"]],
                           author.public_key.hex())
    return inner, giftwrap.wrap(inner, author.hex(), to.public_key.hex(), expires_at=inner["created_at"] + 60)


def test_a_wrap_opens_to_the_same_rumor():
    inner, event = _wrapped()
    assert giftwrap.unwrap(event, READER.hex(), author_hex=AUTHOR.public_key.hex()) == inner
    assert giftwrap.unwrap_any(event, READER.hex()) == (AUTHOR.public_key.hex(), inner)


def test_relays_see_only_a_one_time_key_and_the_recipient():
    inner, event = _wrapped()
    assert event["kind"] == giftwrap.WRAP_KIND
    assert event["pubkey"] not in (AUTHOR.public_key.hex(), READER.public_key.hex())
    assert event["tags"] == [["p", READER.public_key.hex()], ["expiration", str(inner["created_at"] + 60)]]
    assert "Farmhouse" not in json.dumps(event)
    assert giftwrap.signed(event)


def test_another_key_cannot_open_it():
    _, event = _wrapped()
    with pytest.raises(giftwrap.Unreadable):
        giftwrap.unwrap(event, PrivateKey().hex(), author_hex=AUTHOR.public_key.hex())


def test_a_wrap_sealed_by_anyone_but_the_agent_is_refused():
    impostor = PrivateKey()
    _, event = _wrapped(author=impostor)
    with pytest.raises(giftwrap.Unreadable, match="someone else"):
        giftwrap.unwrap(event, READER.hex(), author_hex=AUTHOR.public_key.hex())


def _rewrapped(seal: dict) -> dict:
    """A wrap around a hand-built seal, so the seal's faults are the only ones."""
    one_time = PrivateKey()
    outer = Event(kind=giftwrap.WRAP_KIND, tags=[["p", READER.public_key.hex()]],
                  content=nip44.encrypt(json.dumps(seal), one_time.hex(), READER.public_key.hex()))
    outer.sign(one_time.hex())
    return outer.to_dict()


def _seal(inner: dict, author: PrivateKey = AUTHOR) -> dict:
    seal = Event(kind=giftwrap.SEAL_KIND, tags=[],
                 content=nip44.encrypt(json.dumps(inner), author.hex(), READER.public_key.hex()))
    seal.sign(author.hex())
    return seal.to_dict()


def test_a_seal_whose_signature_fails_is_refused():
    inner, _ = _wrapped()
    seal = _seal(inner)
    seal["sig"] = "00" * 64
    with pytest.raises(giftwrap.Unreadable, match="signed seal"):
        giftwrap.unwrap(_rewrapped(seal), READER.hex(), author_hex=AUTHOR.public_key.hex())


def test_a_rumor_naming_another_author_than_its_seal_is_refused():
    inner = giftwrap.rumor(SNAPSHOT_KIND, "{}", [], PrivateKey().public_key.hex())
    with pytest.raises(giftwrap.Unreadable, match="does not match"):
        giftwrap.unwrap(_rewrapped(_seal(inner)), READER.hex(), author_hex=AUTHOR.public_key.hex())


def test_a_rumor_whose_id_does_not_match_its_content_is_refused():
    inner, _ = _wrapped()
    inner = {**inner, "content": "{}"}
    with pytest.raises(giftwrap.Unreadable, match="does not match"):
        giftwrap.unwrap(_rewrapped(_seal(inner)), READER.hex(), author_hex=AUTHOR.public_key.hex())


def test_garbage_is_unreadable_not_an_error():
    with pytest.raises(giftwrap.Unreadable):
        giftwrap.unwrap({"kind": 1059, "content": "not nip44", "pubkey": "ab" * 32}, READER.hex(),
                        author_hex=AUTHOR.public_key.hex())
