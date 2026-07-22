# CapForge CLI Examples

**End-to-end CLI workflow** — key generation, ACM creation, signing, inspection, verification, delegation.

```
bash examples/cli/run_cli_examples.sh
```

---

## Workflow

```
Step 1: capforge keygen                    Generate Ed25519 key pair
    │
    ▼
Step 2: capforge create                    Create + sign ACM document
    │
    ▼
Step 3: capforge info                      Inspect document
    │
    ▼
Step 4: capforge verify                    Verify temporal + crypto
    │
    ▼
Step 5: capforge validate                  Validate temporal + structural
    │
    ▼
Step 6: capforge delegate                  Delegate scope to sub-agent
    │
    ▼
Step 7: Python SDK                         Runtime authorization check
```

---

## Commands Reference

| Command | Description |
|:--------|:------------|
| `capforge keygen --output <prefix>` | Generate Ed25519 key pair |
| `capforge create --spiffe-id --sponsor --capability ...` | Create and sign ACM |
| `capforge verify <file> --trusted-roots <pubkey>` | Verify temporal + crypto |
| `capforge validate <file>` | Validate temporal + structural |
| `capforge info <file>` | Display human-readable ACM info |
| `capforge delegate --parent --child-spiffe-id --capability` | Create delegated ACM |

---

## Expected Output

```
══════════════════════════════════════════════════════════════════════════
CapForge CLI — Full Workflow Example
══════════════════════════════════════════════════════════════════════════

──────────────────────────────────────────────────────────────────────────
Step 1: Generate Ed25519 key pair
──────────────────────────────────────────────────────────────────────────
Private key: /tmp/.../agent-key.pem
Public key:  /tmp/.../agent-key.pub

──────────────────────────────────────────────────────────────────────────
Step 2: Create and sign an ACM document
──────────────────────────────────────────────────────────────────────────
Written to /tmp/.../manifest.json

──────────────────────────────────────────────────────────────────────────
Step 3: Inspect the ACM document
──────────────────────────────────────────────────────────────────────────
ACM Version:         1.0
Agent SPIFFE ID:     spiffe://acme-corp.com/agent/support-bot
...
```
