"""Signing and key management for the Policy Server.

Manages Ed25519 signing keys, ACM signature operations, and key rotation.
"""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from capforge._crypto import (
    generate_private_key,
    load_private_key,
    private_key_to_bytes,
    public_key_to_bytes,
    sign_dict,
)
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

logger = logging.getLogger("capforge_server.signing")


class SigningManager:
    """Manages Ed25519 signing keys and ACM signing operations.

    Parameters
    ----------
    key_path:
        Path to a PEM private key. If the file exists, it is loaded.
        If not, a new key is generated and saved.
    """

    def __init__(self, key_path: str = "") -> None:
        self._keys: dict[str, Ed25519PrivateKey] = {}
        self._active_kid: str | None = None
        self._key_metadata: dict[str, dict[str, Any]] = {}

        if key_path:
            self._load_or_generate_key(key_path)
        else:
            self._generate_key()

    def _load_or_generate_key(self, key_path: str) -> None:
        """Load an existing key or generate a new one."""
        path = Path(key_path)
        if path.exists():
            private_key = load_private_key(path)
            kid = f"key-{uuid.uuid4().hex[:8]}"
            self._keys[kid] = private_key
            self._active_kid = kid
            self._key_metadata[kid] = {
                "kid": kid,
                "active": True,
                "created_at": datetime.fromtimestamp(
                    path.stat().st_mtime, tz=UTC
                ).isoformat(),
                "rotated_at": None,
            }
            logger.info("Loaded signing key: %s from %s", kid, key_path)
        else:
            private_key = generate_private_key()
            kid = f"key-{uuid.uuid4().hex[:8]}"
            self._keys[kid] = private_key
            self._active_kid = kid
            self._key_metadata[kid] = {
                "kid": kid,
                "active": True,
                "created_at": datetime.now(UTC).isoformat(),
                "rotated_at": None,
            }
            # Save the key
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(private_key_to_bytes(private_key))
            # Save the public key
            pub_path = path.with_suffix(".pub")
            pub_path.write_bytes(public_key_to_bytes(private_key))
            logger.info("Generated signing key: %s at %s", kid, key_path)

    def _generate_key(self) -> None:
        """Generate an in-memory key (not persisted)."""
        private_key = generate_private_key()
        kid = f"key-{uuid.uuid4().hex[:8]}"
        self._keys[kid] = private_key
        self._active_kid = kid
        self._key_metadata[kid] = {
            "kid": kid,
            "active": True,
            "created_at": datetime.now(UTC).isoformat(),
            "rotated_at": None,
        }

    def sign_manifest(self, manifest_dict: dict[str, Any]) -> tuple[str, str]:
        """Sign an ACM manifest dictionary.

        Parameters
        ----------
        manifest_dict:
            The ACM manifest as a dictionary (without signature).

        Returns
        -------
        tuple[str, str]
            (kid, base64_signature)
        """
        if self._active_kid is None:
            msg = "No active signing key available"
            raise RuntimeError(msg)

        private_key = self._keys[self._active_kid]
        signature = sign_dict(manifest_dict, private_key)
        return self._active_kid, signature

    def get_public_key_pem(self, kid: str | None = None) -> str | None:
        """Get the PEM-encoded public key for a given key ID."""
        target_kid = kid or self._active_kid
        if target_kid is None or target_kid not in self._keys:
            return None
        private_key = self._keys[target_kid]
        return public_key_to_bytes(private_key).decode("ascii")

    def rotate_key(self) -> tuple[str, str]:
        """Rotate the active signing key.

        The previous active key is marked inactive and a new key
        becomes active.

        Returns
        -------
        tuple[str, str]
            (old_kid, new_kid)
        """
        old_kid = self._active_kid or "none"

        # Mark old key inactive
        if old_kid in self._key_metadata:
            self._key_metadata[old_kid]["active"] = False
            self._key_metadata[old_kid]["rotated_at"] = datetime.now(UTC).isoformat()

        # Generate new key
        new_key = generate_private_key()
        new_kid = f"key-{uuid.uuid4().hex[:8]}"
        self._keys[new_kid] = new_key
        self._active_kid = new_kid
        self._key_metadata[new_kid] = {
            "kid": new_kid,
            "active": True,
            "created_at": datetime.now(UTC).isoformat(),
            "rotated_at": None,
        }

        logger.info("Key rotated: %s -> %s", old_kid, new_kid)
        return old_kid, new_kid

    @property
    def active_kid(self) -> str | None:
        """The key ID of the currently active signing key."""
        return self._active_kid

    @property
    def keys_info(self) -> list[dict[str, Any]]:
        """List of all signing keys with metadata."""
        return [
            {
                "kid": meta["kid"],
                "active": meta["active"],
                "created_at": meta["created_at"],
                "rotated_at": meta.get("rotated_at"),
            }
            for meta in self._key_metadata.values()
        ]
