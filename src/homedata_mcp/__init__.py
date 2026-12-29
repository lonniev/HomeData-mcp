"""HomeData — Tollbooth DPYC Operator MCP."""

# Read from installed package metadata, so pyproject is the one declaration.
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _pkg_version

try:
    __version__ = _pkg_version("homedata-mcp")
except PackageNotFoundError:  # running from a source tree without an install
    __version__ = "0.0.0+unknown"
