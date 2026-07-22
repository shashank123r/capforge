"""CapForge — Agent Capability Manifest (ACM) SDK.

CapForge is the reference Python implementation of the Agent Capability
Manifest (ACM) protocol. It provides a clean API for creating, signing,
verifying, delegating, saving, and loading ACM documents.

Basic usage::

    from capforge import ACM, Capability, Constraints

    # Create a new manifest
    manifest = ACM.create(
        spiffe_id="spiffe://org/agent/my-bot",
        sponsor="user@org.com",
        capabilities=[Capability(resource="kb", action="read")],
        constraints=Constraints(max_cost_per_session=0.05),
    )

    # Sign, save, load, verify
    manifest.sign("my-key.pem").save("manifest.json")
    loaded = ACM.load("manifest.json")
    loaded.verify(trusted_keys=["my-key.pub"])
"""

from __future__ import annotations

from capforge._acm import ACM
from capforge._exceptions import (
    ACMError,
    ACMExpiredError,
    ACMInvalidError,
    ACMSignatureError,
    ACMValidationError,
)
from capforge._model import Capability, Constraints
from capforge._policy import PolicyDecision
from capforge._version import __version__

__all__: list[str] = [
    "ACM",
    "ACMError",
    "ACMExpiredError",
    "ACMInvalidError",
    "ACMSignatureError",
    "ACMValidationError",
    "Capability",
    "Constraints",
    "PolicyDecision",
    "__version__",
]
