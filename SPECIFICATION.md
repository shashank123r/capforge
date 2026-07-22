# Agent Capability Manifest (ACM) Protocol Specification v1.0

**Document:** `SPECIFICATION.md` (canonical) / `SPEC.md` (alias)  
**Protocol:** Agent Capability Manifest (ACM)  
**Version:** 1.0  
**Status:** Draft  
**Last Updated:** July 22, 2026

---

## 1. Abstract

The Agent Capability Manifest (ACM) is a minimal, language-agnostic protocol
for binding an AI agent's cryptographic identity to its authorized capabilities,
constraints, and human sponsor. It enables verifiable, scoped authorization for
AI agent actions across any framework, model, or provider.

ACM does **not** define identity issuance, policy evaluation, attestation, or
audit storage. It composes with existing standards (SPIFFE, OPA, RATS,
OpenTelemetry) rather than replacing them.

---

## 2. Motivation

### 2.1 The Problem

When an AI agent executes in production, there is no standard way to answer:

- **Who is this agent?** (identity)
- **What is it allowed to do?** (authorization scope)
- **Who is responsible for its actions?** (accountability)
- **What are its limits?** (constraints)
- **Can I verify this information cryptographically?** (integrity)

Teams today solve this ad-hoc: hardcoded API keys, custom middleware, manual
review, and informal documentation. This does not scale to multi-agent,
cross-organization, or regulated environments.

### 2.2 Design Constraints

ACM is designed around five constraints:

1. **Minimal** — Define only what existing standards do not cover.
2. **Composable** — Integrate with SPIFFE, OPA, RATS, and OTel rather than
   replacing them.
3. **Verifiable** — Every ACM document is cryptographically signed and
   independently verifiable.
4. **Scopable** — Delegation chains can only narrow scope, never expand it.
5. **Framework-agnostic** — ACM works with LangGraph, CrewAI, AutoGen, OpenAI
   Agents SDK, or custom frameworks.

---

## 3. Document Format

### 3.1 Representation

An ACM document is a signed JSON object conforming to the
[ACM JSON Schema](spec/acm-schema.json).

### 3.2 Top-Level Fields

| Field | Required | Type | Description |
|-------|----------|------|-------------|
| `acm_version` | Yes | string (const: `"1.0"`) | Protocol version. |
| `agent` | Yes | object | Identifies the agent (see §3.3). |
| `human_sponsor` | Yes | string | Email or SPIFFE ID of the responsible human/team. |
| `capabilities` | Yes | array[Capability] | List of granted capabilities (see §3.4). |
| `constraints` | No | Constraints | Global constraints (see §3.5). |
| `delegation_chain` | No | array[string] | Ordered SPIFFE IDs representing delegation path. |
| `issuer` | Yes | string | SPIFFE ID of the signing entity. |
| `expires_at` | Yes | string (ISO 8601) | Expiration timestamp (UTC). |
| `not_before` | No | string (ISO 8601) | Not-valid-before timestamp (UTC). |
| `signature` | No | string | Base64-encoded Ed25519 signature. |
| `metadata` | No | object | Extension point for implementation data. |

### 3.3 Agent Object

| Field | Required | Type | Description |
|-------|----------|------|-------------|
| `spiffe_id` | Yes | string | SPIFFE workload identifier. Pattern: `^spiffe://` |
| `model` | No | string | LLM model name (e.g., `"gpt-5"`, `"claude-4"`). |
| `provider` | No | string | Model provider (e.g., `"openai"`, `"anthropic"`). |

### 3.4 Capability Object

| Field | Required | Type | Description |
|-------|----------|------|-------------|
| `resource` | Yes | string | Resource type (e.g., `"knowledge_base"`). |
| `action` | Yes | string | Action (e.g., `"read"`, `"write"`, `"execute"`). |
| `constraints` | No | object (string→string) | Scoping constraints (e.g., `{"status": "resolved_only"}`). |

### 3.5 Constraints Object

| Field | Type | Description |
|-------|------|-------------|
| `max_cost_per_session` | number (≥0) | Maximum USD cost per session. |
| `max_tokens_per_session` | integer (≥0) | Maximum tokens per session. |
| `allowed_models` | array[string] | Allowed model names (if absent, any is allowed). |
| `disallowed_tools` | array[string] | Forbidden tool names. |
| `max_execution_seconds` | integer (≥0) | Maximum wall-clock execution time. |

---

## 4. Cryptographic Signing

### 4.1 Signing Algorithm

ACM documents are signed using **Ed25519**. The signing key corresponds to the
issuer's SPIFFE identity.

### 4.2 Canonicalization

Before signing or verifying, the ACM document MUST be canonicalized:

1. Remove the `signature` field (if present).
2. Serialize with keys sorted lexicographically.
3. Compact encoding (no whitespace).
4. No trailing newline.

### 4.3 Signature

The canonicalized bytes are signed with Ed25519. The signature is
base64-encoded and stored in the `signature` field.

### 4.4 Verification

1. Extract the `signature` field.
2. Canonicalize the document without the `signature` field.
3. Verify the canonicalized bytes against the signature using the issuer's
   public key.
4. Verify the issuer's public key is trusted (see §6.1).
5. Verify `expires_at` has not passed.
6. If `not_before` is set, verify it has passed.

---

## 5. Delegation

### 5.1 Delegation Rule

When an agent holder of a parent ACM delegates scope to a child agent, the
child's capabilities MUST be a subset of the parent's capabilities. The child's
constraints MUST be at least as restrictive as the parent's constraints.

### 5.2 Delegation Chain

The `delegation_chain` field records the path of delegation. Each entry is a
SPIFFE ID, ordered from the original authority (entry 0) to the immediate
issuer (last entry).

### 5.3 Scope Narrowing

For each hop in the delegation chain:
- Every child capability must match or be narrower than a parent capability.
- Every child constraint must be equal to or more restrictive than the
  corresponding parent constraint.
- Capabilities not present in the parent cannot appear in the child.

---

## 6. Trust Model

### 6.1 Trust Roots

A verifier maintains a set of trusted root public keys (organization CAs,
human sponsor keys, platform signing keys). It must resolve a SPIFFE ID to a
public key through an authenticated channel (SPIRE, key server, or local trust
store).

### 6.2 Chain of Trust

```
Trust Root → Issuer's SPIFFE ID → ACM Signature → ACM Contents
```

### 6.3 Revocation

Implementations SHOULD support explicit revocation lists, short-lived ACMs
(with short `expires_at` windows), and regular key rotation.

---

## 7. Integration With Existing Standards

| Standard | Role | How ACM Integrates |
|----------|------|-------------------|
| **SPIFFE/SPIRE** | Workload identity | SPIFFE ID format for `agent.spiffe_id` and `issuer`. |
| **OPA/Rego** | Policy evaluation | Coarse capabilities; OPA evaluates detailed policies. |
| **IETF RATS/EAT** | Attestation | EAT tokens in metadata for verifiable execution. |
| **OpenTelemetry** | Observability | ACM ID as OTel span attribute for audit correlation. |
| **OAuth 2.0 RAR** | Authorization | Capability expressions compatible with RAR types. |

---

## 8. Security Considerations

### 8.1 Cryptographic Agility

Currently specified as Ed25519. Future versions may support additional
algorithms via negotiation.

### 8.2 Timing Attacks

Signature verification MUST use constant-time comparison.

### 8.3 Replay Attacks

`not_before` and `expires_at` limit the validity window. Implementations may
add a nonce in `metadata` for additional protection.

### 8.4 Key Compromise

If a signing key is compromised: (1) all ACMs signed with that key become
suspect, (2) add the key to the revocation list, (3) re-issue ACMs from a
trusted key.

### 8.5 What ACM Does Not Guarantee

ACM provides cryptographic integrity and authorization scope but does NOT
guarantee: correct agent behavior, safe model outputs, secure execution
environment, or that the human sponsor has reviewed the agent's behavior.

---

## 9. Example Document

```json
{
  "acm_version": "1.0",
  "agent": {
    "spiffe_id": "spiffe://acme-corp.com/agent/support-bot",
    "model": "gpt-5",
    "provider": "openai"
  },
  "human_sponsor": "alice@acme-corp.com",
  "capabilities": [
    {"resource": "knowledge_base", "action": "read"},
    {"resource": "tickets", "action": "read"},
    {"resource": "tickets", "action": "write",
     "constraints": {"status": "resolved_only"}}
  ],
  "constraints": {
    "max_cost_per_session": 0.05,
    "disallowed_tools": ["delete_user", "send_email"]
  },
  "delegation_chain": [
    "spiffe://acme-corp.com/user/alice",
    "spiffe://acme-corp.com/dept/support"
  ],
  "issuer": "spiffe://acme-corp.com/dept/support",
  "expires_at": "2026-08-22T00:00:00Z",
  "not_before": "2026-07-22T00:00:00Z",
  "signature": "base64_encoded_signature_here"
}
```

---

## 10. Versioning

| Version | Date | Changes |
|---------|------|---------|
| 1.0 | 2026-07-22 | Initial specification. |

---

## 11. References

- [SPIFFE Standard](https://spiffe.io/) — Workload identity (CNCF)
- [Open Policy Agent](https://www.openpolicyagent.org/) — Policy engine (CNCF)
- [IETF RATS (RFC 9334)](https://datatracker.ietf.org/doc/rfc9334/) — Remote Attestation
- [OAuth 2.0 RAR (RFC 9396)](https://datatracker.ietf.org/doc/rfc9396/) — Rich Authorization
- [OpenTelemetry](https://opentelemetry.io/) — Observability framework (CNCF)
- [JSON Schema 2020-12](https://json-schema.org/) — Schema definition
- [Ed25519](https://ed25519.cr.yp.to/) — Signature algorithm
