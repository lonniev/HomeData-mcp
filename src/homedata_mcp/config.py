"""Settings for the HomeData operator.

Two values boot it. The operator's Nostr key is the usual
``TOLLBOOTH_NOSTR_OPERATOR_NSEC``, and it is also the reader key: its npub
is the one the HomeData app must allowlist. ``HOMEDATA_AGENT_NPUB`` names
the home to read. It is a public key, not a secret.
"""

from __future__ import annotations

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    tollbooth_nostr_operator_nsec: str | None = None

    #: The npub the HomeData app shows for its install.
    homedata_agent_npub: str | None = None

    #: Comma-separated ``wss://`` URLs used to find the agent's NIP-65 relay
    #: list. When unset, the DPYC relay set from ``tollbooth.relay_registry``.
    tollbooth_nostr_relays: str | None = None

    model_config = {"env_prefix": "", "env_file": ".env"}


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
