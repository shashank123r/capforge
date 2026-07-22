# CapForge × GitHub Actions

**Verify ACM documents during CI/CD** before deploying AI agents.

---

## Use Case

Prevent deploying an AI agent with an expired, invalid, or unauthorized ACM. Add ACM verification as a deployment gate in your CI pipeline.

## Architecture

```
Push/Pull Request
    │
    ▼
┌──────────────────────────────────────────────────────┐
│              GitHub Actions Workflow                 │
│                                                      │
│  1. Validate structural integrity                    │
│     ├── capforge validate manifests/agent-acm.json   │
│                                                      │
│  2. Verify cryptographic signature                   │
│     ├── capforge verify ... --trusted-roots ...      │
│                                                      │
│  3. Check required capabilities                      │
│     ├── Python: manifest.check(resource, action)     │
│                                                      │
│  4. Deployment gate                                  │
│     └── [if all pass] → proceed to deploy            │
└──────────────────────────────────────────────────────┘
```

## Quick Start

Create the following files in your repository:

### 1. ACM manifest (e.g., `manifests/agent-acm.json`)

```bash
capforge create \
  --spiffe-id "spiffe://acme-corp.com/agent/support-bot" \
  --sponsor "alice@acme-corp.com" \
  --capability knowledge_base:read \
  --capability knowledge_base:write \
  --capability email:send \
  --key-file ci/agent-key.pem \
  --output manifests/agent-acm.json
```

### 2. Trusted root public key (`manifests/trusted-roots.pub`)

```bash
# Share the public key alongside the manifest
cp ci/agent-key.pub manifests/trusted-roots.pub
```

### 3. Workflow (`.github/workflows/verify-acm.yml`)

Copy `verify_acm.yml` to your repository's `.github/workflows/` directory.

## File Structure

```
your-repo/
├── .github/
│   └── workflows/
│       └── verify-acm.yml        # ← Copy from here
├── manifests/
│   ├── agent-acm.json            # ACM document
│   └── trusted-roots.pub         # Public key(s) for verification
└── agents/
    └── support-bot/
        └── ...
```

## Expected GitHub Actions Output

```
Run capforge validate manifests/agent-acm.json
  Validation PASSED (temporal + structural)
  ✅ ACM is structurally valid

Run capforge verify manifests/agent-acm.json ...
  Verification PASSED (signature valid)
  ✅ ACM signature verified against trusted roots

Run python -c "from capforge import ACM; ..."
  ✅ knowledge_base:read
  ✅ knowledge_base:write
  ✅ email:send
  ✅ All capability checks passed

══════════════════════════════════════════════════════
  ACM verification passed — proceeding to deploy
══════════════════════════════════════════════════════
```

## Security Notes

- **Never commit private keys** to the repository
- Use GitHub Actions Secrets for any sensitive key material
- Rotate trusted root keys periodically
- Consider using short-lived ACMs (TTL of hours, not days) for deployments
