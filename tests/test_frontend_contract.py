"""The site's calls against the tools' real signatures.

The shared client adds the signed-in npub to every call except the tools the
site lists in ``extraBootstrapTools``. A tool whose signature has no ``npub``
rejects that argument, so a free tool the site calls must be listed there, and
nothing listed there may take an npub.
"""

from __future__ import annotations

import re
from pathlib import Path

from fastmcp import Client

from homedata_mcp import server

FRONTEND = Path(__file__).resolve().parent.parent / "frontend" / "src"


def _bootstrap_tools() -> set[str]:
    main = (FRONTEND / "main.tsx").read_text()
    listed = re.search(r"extraBootstrapTools:\s*\[([^\]]*)\]", main)
    assert listed, "main.tsx configures extraBootstrapTools"
    return set(re.findall(r'"(\w+)"', listed.group(1)))


def _called_tools() -> set[str]:
    return set(re.findall(r'callTool(?:<[^>]*>)?\(\s*"(\w+)"', (FRONTEND / "lib" / "mcp.ts").read_text()))


async def _npub_taking() -> dict[str, bool]:
    async with Client(server.mcp) as client:
        tools = await client.list_tools()
    return {t.name.removeprefix("homedata_"): "npub" in (t.input_schema.get("properties") or {}) for t in tools}


async def test_every_free_tool_the_site_calls_without_an_npub_is_listed():
    takes_npub = await _npub_taking()
    called = _called_tools()
    assert {"reader_identity", "agent_status", "my_homes", "latest_snapshot"} <= called
    missing = {name for name in called if name in takes_npub and not takes_npub[name]} - _bootstrap_tools()
    assert not missing, f"called with the signed-in npub but take none: {sorted(missing)}"


async def test_nothing_listed_as_bootstrap_takes_an_npub():
    takes_npub = await _npub_taking()
    listed = _bootstrap_tools()
    assert listed <= takes_npub.keys(), f"not HomeData tools: {sorted(listed - takes_npub.keys())}"
    assert not [name for name in listed if takes_npub[name]]
