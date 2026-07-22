"""Cryptographic signing and verification for ACM documents.

Uses Ed25519 signatures with canonical JSON serialization.
The canonical form is: JSON with sorted keys, no whitespace, no signature field.
"""

from __future__ import annotations

import base64
import json
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
    PublicFormat,
    load_pem_private_key,
    load_pem_public_key,
)

from capforge._exceptions import ACMSignatureError


def generate_private_key() -> Ed25519PrivateKey:
    """Generate a new Ed25519 private key."""
    return Ed25519PrivateKey.generate()


def private_key_to_bytes(key: Ed25519PrivateKey) -> bytes:
    """Serialize a private key to PKCS#8 PEM bytes."""
    return key.private_bytes(
        encoding=Encoding.PEM,
        format=PrivateFormat.PKCS8,
        encryption_algorithm=NoEncryption(),
    )


def public_key_to_bytes(key: Ed25519PrivateKey | Ed25519PublicKey) -> bytes:
    """Serialize a public key to SubjectPublicKeyInfo PEM bytes."""
    pub = key.public_key() if isinstance(key, Ed25519PrivateKey) else key
    return pub.public_bytes(
        encoding=Encoding.PEM,
        format=PublicFormat.SubjectPublicKeyInfo,
    )


def load_private_key(path: str | Path) -> Ed25519PrivateKey:
    """Load an Ed25519 private key from a PEM file."""
    data = Path(path).read_bytes()
    key = load_pem_private_key(data, password=None)
    if not isinstance(key, Ed25519PrivateKey):
        msg = f"Expected Ed25519 private key, got {type(key).__name__}"
        raise TypeError(msg)
    return key


def load_public_key(path: str | Path) -> Ed25519PublicKey:
    """Load an Ed25519 public key from a PEM file."""
    data = Path(path).read_bytes()
    key = load_pem_public_key(data)
    if not isinstance(key, Ed25519PublicKey):
        msg = f"Expected Ed25519 public key, got {type(key).__name__}"
        raise TypeError(msg)
    return key


def canonical_json(acm_dict: dict[str, object]) -> bytes:
    """Serialize an ACM document to canonical JSON bytes.

    The canonical form:
    - Removes the ``signature`` field (if present).
    - Sorts all keys lexicographically.
    - Compact encoding (no whitespace).
    - No trailing newline.
    """
    payload = {k: v for k, v in acm_dict.items() if k != "signature"}
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def sign(canonical_bytes: bytes, private_key: Ed25519PrivateKey) -> str:
    """Sign canonical ACM bytes and return a base64-encoded signature."""
    sig = private_key.sign(canonical_bytes)
    return base64.b64encode(sig).decode("ascii")


def verify(canonical_bytes: bytes, signature: str, public_key: Ed25519PublicKey) -> bool:
    """Verify an ACM signature against canonical bytes.

    Returns True if valid.
    Raises ACMSignatureError if the signature is invalid.
    """
    try:
        sig_bytes = base64.b64decode(signature)
        public_key.verify(sig_bytes, canonical_bytes)
        return True
    except Exception as exc:
        raise ACMSignatureError(f"Signature verification failed: {exc}") from exc


def sign_dict(acm_dict: dict[str, object], private_key: Ed25519PrivateKey) -> str:
    """Canonicalize an ACM dict and sign it, returning the base64 signature."""
    canon = canonical_json(acm_dict)
    return sign(canon, private_key)


def verify_dict(
    acm_dict: dict[str, object],
    signature: str,
    public_key: Ed25519PublicKey,
) -> bool:
    """Canonicalize an ACM dict and verify its signature."""
    canon = canonical_json(acm_dict)
    return verify(canon, signature, public_key)


def write_key_pair(
    private_key: Ed25519PrivateKey,
    public_key: Ed25519PublicKey | None = None,
    path_prefix: str = "capforge-key",
) -> tuple[str, str]:
    """Write a key pair to PEM files.

    Parameters
    ----------
    private_key:
        The private key to write.
    public_key:
        The public key to write. If None, it is derived from the private key.
    path_prefix:
        Path prefix for the output files. ``{prefix}.pem`` (private)
        and ``{prefix}.pub`` (public) will be created.

    Returns
    -------
    tuple[str, str]
        (private_key_path, public_key_path)
    """
    priv_path = f"{path_prefix}.pem"
    Path(priv_path).write_bytes(private_key_to_bytes(private_key))

    if public_key is None:
        public_key = private_key.public_key()

    pub_path = f"{path_prefix}.pub"
    Path(pub_path).write_bytes(public_key_to_bytes(public_key))

    return priv_path, pub_path
