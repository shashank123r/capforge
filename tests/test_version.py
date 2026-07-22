"""Tests for the capforge package version.

Verifies that ``capforge.__version__`` matches the version registered in
the installed package metadata (setuptools / importlib.metadata).
"""

from __future__ import annotations

import importlib.metadata
import re
from pathlib import Path

import capforge


def _get_pyproject_version() -> str:
    """Parse the version from ``pyproject.toml`` for cross-check."""
    pyproject = Path(__file__).resolve().parent.parent / "pyproject.toml"
    text = pyproject.read_text(encoding="utf-8")
    m = re.search(r'^version\s*=\s*"([^"]+)"', text, re.MULTILINE)
    if m is None:
        raise AssertionError("Could not find version in pyproject.toml")
    return m.group(1)


class TestVersion:
    """Verify that ``capforge.__version__`` is correct and consistent."""

    def test_version_is_string(self) -> None:
        """__version__ must be a non-empty string."""
        assert isinstance(capforge.__version__, str)
        assert len(capforge.__version__) > 0

    def test_version_matches_importlib_metadata(self) -> None:
        """__version__ must equal importlib.metadata.version('capforge')."""
        expected = importlib.metadata.version("capforge")
        assert capforge.__version__ == expected, (
            f"capforge.__version__ ({capforge.__version__!r}) "
            f"!= importlib.metadata.version ({expected!r})"
        )

    def test_version_matches_pyproject_toml(self) -> None:
        """The version in pyproject.toml must be reachable via importlib.metadata.

        This ensures the single source of truth (pyproject.toml) is what
        ``importlib.metadata`` sees.
        """
        pyproject_version = _get_pyproject_version()
        meta_version = importlib.metadata.version("capforge")
        assert meta_version == pyproject_version, (
            f"importlib.metadata ({meta_version!r}) != "
            f"pyproject.toml ({pyproject_version!r})"
        )
