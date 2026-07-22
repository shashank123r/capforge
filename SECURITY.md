# Security Policy

**acm-py — Agent Capability Manifest**

---

## Supported Versions

| Version | Supported |
|:--------|:----------|
| 0.1.x   | ✅ (active development) |

---

## Reporting a Vulnerability

The ACM protocol handles cryptographic identity and authorization for AI agents.
Security vulnerabilities must be taken seriously.

**Do NOT file a public GitHub issue for security vulnerabilities.**

Instead, report them privately by emailing **security@acm-py.dev**.

You should receive a response within 48 hours. If you do not, please follow up
to ensure the message was received.

### What to Include

- Description of the vulnerability
- Steps to reproduce (if applicable)
- Affected versions
- Any potential impact or exploit scenario
- Your contact information (optional)

### What to Expect

- **Acknowledgement** within 48 hours
- **Assessment** within 5 business days (valid/invalid, severity, priority)
- **Fix timeline** communicated within 10 business days
- **Disclosure** coordinated with you before public announcement

---

## Security-Relevant Areas

The following areas of the codebase are particularly security-sensitive:

| Area | Risk | Mitigation |
|:-----|:-----|:-----------|
| `acm/crypto.py` | Cryptographic signing/verification | Ed25519 with constant-time verification |
| `acm/model.py` | ACM document parsing | Pydantic strict validation |
| `acm/validator.py` | Temporal and delegation validation | Explicit error handling |
| `acm/cli/main.py` | Key file handling | PEM file validation |
| `pyproject.toml` | Dependency management | Pinned versions in CI |

---

## Cryptographic Practices

- **Algorithm:** Ed25519 (Curve25519)
- **Signature format:** Base64-encoded raw 64-byte signature
- **Canonicalization:** Sorted-key JSON with no whitespace
- **Key format:** PEM-encoded PKCS#8 (private) / SubjectPublicKeyInfo (public)
- **Key storage:** File system with `0600` permissions recommended

---

## Security Assumptions

ACM makes the following security assumptions:

1. **Trust roots are provisioned out-of-band.** The protocol does not define how
   trust roots are distributed. Implementations must handle this securely.
2. **Private keys remain private.** Any compromise of a signing key invalidates
   all ACMs signed with that key.
3. **SPIFFE ID is the identity anchor.** ACM delegates identity issuance to the
   SPIFFE/SPIRE ecosystem. Weaknesses in SPIFFE identity affect ACM.
4. **Cryptographic verification is not behavioral safety.** A validly signed ACM
   does not guarantee the agent will behave safely or correctly.

---

## Responsible Disclosure

We follow a 90-day responsible disclosure timeline:
- Initial report → 48h acknowledgement
- 0–90 days: Fix development
- 90 days: Coordinated public disclosure

---

*This document was last updated for Phase 2 (2026-07-22).*
