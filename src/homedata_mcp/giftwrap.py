"""NIP-59 gift wraps, built and opened with the wheel's NIP-44.

A HomeData event is a rumor (unsigned) inside a kind 13 seal (signed by
the author) inside a kind 1059 wrap (signed by a one-time key). Only the
seal says who wrote it, so ``unwrap`` accepts a rumor only when the
seal's signature verifies and both the seal and the rumor name the author
the caller expects.

Encryption is ``tollbooth.nip44``; signing and ids are pynostr's.
"""

from __future__ import annotations

import json
import time
from typing import Any

from pynostr.event import Event  # type: ignore[import-untyped]
from pynostr.key import PrivateKey  # type: ignore[import-untyped]
from tollbooth import nip44

SEAL_KIND = 13
WRAP_KIND = 1059


class Unreadable(ValueError):
    """A wrap that is not for this key, not well formed, or not from the author."""


def public_hex(private_hex: str) -> str:
    return PrivateKey(bytes.fromhex(private_hex)).public_key.hex()


def rumor(kind: int, content: str, tags: list[list[str]], author_hex: str,
          created_at: int | None = None) -> dict[str, Any]:
    """An unsigned event with its NIP-01 id."""
    event = Event(content=content, pubkey=author_hex, kind=kind, tags=tags,
                  created_at=int(time.time()) if created_at is None else created_at)
    return {k: v for k, v in event.to_dict().items() if k != "sig"}


def wrap(inner: dict[str, Any], author_private_hex: str, recipient_hex: str, *,
         expires_at: float) -> dict[str, Any]:
    """Seal ``inner`` as its author and gift-wrap it to one recipient.

    The wrap carries the real time rather than a backdated one, as the
    wheel's own gift wraps do: a wake lives for 60 seconds, and a relay may
    drop a wrap that looks two days old before the agent reads it.
    """
    seal = Event(kind=SEAL_KIND, tags=[], created_at=inner["created_at"],
                 content=nip44.encrypt(json.dumps(inner), author_private_hex, recipient_hex))
    seal.sign(author_private_hex)
    one_time = PrivateKey()
    outer = Event(kind=WRAP_KIND,
                  tags=[["p", recipient_hex], ["expiration", str(int(expires_at))]],
                  content=nip44.encrypt(json.dumps(seal.to_dict()), one_time.hex(), recipient_hex))
    outer.sign(one_time.hex())
    return outer.to_dict()


def signed(event: dict[str, Any]) -> bool:
    try:
        parsed = Event.from_dict(event)
        return parsed.id == event.get("id") and bool(parsed.verify())
    except Exception:  # noqa: BLE001 — a malformed event is simply not signed
        return False


def _id_matches(inner: dict[str, Any]) -> bool:
    try:
        return rumor(inner["kind"], inner["content"], inner["tags"], inner["pubkey"],
                     inner["created_at"])["id"] == inner.get("id")
    except (KeyError, TypeError):
        return False


def unwrap_any(event: dict[str, Any], recipient_private_hex: str) -> tuple[str, dict[str, Any]]:
    """``(author hex, rumor)`` inside a wrap addressed here; else Unreadable.

    The seal names the author. Discovery uses this when the agent is not
    known yet; a per-home read still checks that author against the npub
    the caller named.
    """
    try:
        seal = json.loads(nip44.decrypt(event["content"], recipient_private_hex, event["pubkey"]))
        if not isinstance(seal, dict) or seal.get("kind") != SEAL_KIND or not signed(seal):
            raise Unreadable("not a signed seal")
        author_hex = seal.get("pubkey")
        if not isinstance(author_hex, str) or not author_hex:
            raise Unreadable("not a signed seal")
        inner = json.loads(nip44.decrypt(seal["content"], recipient_private_hex, author_hex))
    except Unreadable:
        raise
    except (KeyError, TypeError, ValueError) as exc:
        raise Unreadable("cannot open this wrap") from exc
    if not isinstance(inner, dict) or inner.get("pubkey") != author_hex or not _id_matches(inner):
        raise Unreadable("rumor does not match its seal")
    return author_hex, inner


def unwrap(event: dict[str, Any], recipient_private_hex: str, *, author_hex: str) -> dict[str, Any]:
    """The rumor inside a wrap, when ``author_hex`` sealed it; else Unreadable."""
    author, inner = unwrap_any(event, recipient_private_hex)
    if author != author_hex:
        raise Unreadable("sealed by someone else")
    return inner
