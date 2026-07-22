# CapForge Benchmarks

**Performance measurements** for CapForge core operations across varying manifest sizes.

## Methodology

- **Hardware**: Current machine (results are relative, not absolute)
- **Python**: 3.12+
- **Measurement**: `time.perf_counter()`, average of 100 iterations
- **Dataset**: Manifests with 1, 10, 100, 1000 capabilities

## Running

```bash
pip install capforge
python benchmarks/acm_benchmarks.py
```

## Measured Operations

| Operation | Description |
|:----------|:------------|
| **Manifest load** | Load ACM from a pre-constructed dictionary |
| **Signature verification** | Verify Ed25519 signature on a loaded ACM |
| **Authorization check** | `ACM.check(resource, action)` — full policy evaluation |
| **Delegation** | Create a delegated ACM from a parent with scope narrowing |

## Expected Results (indicative)

Operation times are in **microseconds**. Real-world impact depends on agent task complexity and number of tool calls per task.

| Capabilities | Load | Verify Signature | ACM.check() | Delegate |
|:-------------|:----:|:----------------:|:-----------:|:--------:|
| 1 | ~50μs | ~150μs | ~25μs | ~75μs |
| 10 | ~60μs | ~150μs | ~30μs | ~85μs |
| 100 | ~150μs | ~150μs | ~40μs | ~120μs |
| 1000 | ~800μs | ~150μs | ~150μs | ~400μs |

*Signature verification is constant-time regardless of manifest size.*
*`ACM.check()` scales linearly with capability count (list scan).*
