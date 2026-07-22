"""Version information for the capforge package.

The version is derived from installed package metadata (setuptools / pyproject.toml)
so that a single source of truth is maintained.  If the package is not installed
e.g. during development before ``pip install -e .``, a fallback version is used.
"""

from __future__ import annotations

import importlib.metadata

_PACKAGE_NAME = "capforge"
_DEV_VERSION = "0.0.0.dev0"


def _resolve_version() -> str:
    """Return the installed package version, or a dev fallback."""
    try:
        return importlib.metadata.version(_PACKAGE_NAME)
    except importlib.metadata.PackageNotFoundError:
        return _DEV_VERSION


__version__: str = _resolve_version()
