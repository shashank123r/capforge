# Security Policy

**CapForge — Agent Capability Manifest (ACM) SDK**

---

## Supported Versions

| Version | Supported |
|:--------|:----------|
| 0.4.x   | ✅ Security fixes |
| 0.5.x   | ✅ Active development |

Older versions (0.1.x–0.3.x) are not supported. Please upgrade to the latest
release.

---

## Reporting a Vulnerability

CapForge handles cryptographic identity and authorization for AI agents.
Security vulnerabilities must be taken seriously.

**Do NOT file a public GitHub issue for security vulnerabilities.**

Instead, report them privately by emailing **shashank.r2005@gmail.com**.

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
| `capforge/_crypto.py` | Cryptographic signing/verification | Ed25519 with constant-time verification |
| `capforge/_model.py` | ACM document parsing | Pydantic strict validation |
| `capforge/_validator.py` | Temporal and delegation validation | Explicit error handling |
| `capforge/_policy.py` | Runtime authorization decisions | Structured decision output with failure reasons |
| `capforge/cli/main.py` | Key file handling | PEM file validation |
| `pyproject.toml` | Dependency management | Pinned versions in CI |

---

## Cryptographic Practices

- **Algorithm:** Ed25519 (Curve25519)
- **Signature format:** Base64-encoded raw 64-byte signature
- **Canonicalization:** Sorted-key JSON with no whitespace (signature field excluded)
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
5. **ACM.check() evaluates at call time.** It does not prevent actions between
   checks. Implementations must check before every action.

---

## Threat Model

| Threat | Impact | Mitigation |
|:-------|:-------|:-----------|
| Private key theft | Attacker can sign arbitrary ACMs | HSMs, key rotation, short TTLs |
| ACM tampering | Modified capabilities/constraints | Ed25519 signature verification |
| Replay attack | Expired ACM reused | `not_before` + `expires_at` bounds |
| Delegation escalation | Child ACM exceeds parent scope | Scope narrowing enforcement |
| Side-channel attack | Key recovery from timing | Constant-time comparison |

---

## Responsible Disclosure

We follow a 90-day responsible disclosure timeline:

- Initial report → 48h acknowledgement
- 0–90 days: Fix development
- 90 days: Coordinated public disclosure

---

*This document was last updated for Phase 5 (2026-07-22).*
