"""CapForge benchmarks — core operation performance measurements.

Measures:
    - Manifest load (from dict)
    - Signature verification
    - ACM.check() authorization
    - Delegation

Across manifest sizes: 1, 10, 100, 1000 capabilities.

Usage:
    pip install capforge
    python benchmarks/acm_benchmarks.py
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from capforge import ACM, Capability, Constraints
from capforge._crypto import generate_private_key

# ── Benchmark helpers ──────────────────────────────────────────────


def _generate_manifest(
    num_capabilities: int,
) -> tuple[ACM, Any]:
    """Create a signed ACM with *num_capabilities* capabilities.

    Parameters
    ----------
    num_capabilities:
        Number of ``(resource_{i}, action_{i})`` capabilities to include.

    Returns
    -------
    tuple[ACM, object]
        The signed ACM and its private key.
    """
    key = generate_private_key()
    caps = [
        Capability(
            resource=f"resource_{i}",
            action=f"action_{i}",
        )
        for i in range(num_capabilities)
    ]
    constraints = Constraints(
        max_cost_per_session=1.0,
        max_tokens_per_session=100_000,
        allowed_models=["gpt-5"],
        disallowed_tools=["blocked_tool"],
        max_execution_seconds=300,
    )

    acm = ACM.create(
        spiffe_id="spiffe://org/agent/bench-bot",
        sponsor="benchmark@org.com",
        capabilities=caps,
        constraints=constraints,
        ttl=3600,
    )
    acm.sign(key)
    return acm, key


def _measure(operation: str, fn: Any, iterations: int = 100) -> float:
    """Measure average execution time of *fn* in microseconds.

    Parameters
    ----------
    operation:
        Label for the operation being measured.
    fn:
        A callable that takes no arguments.
    iterations:
        Number of iterations to run (default 100).

    Returns
    -------
    float
        Average time in microseconds.
    """
    # Warm-up
    for _ in range(10):
        fn()

    times: list[float] = []
    for _ in range(iterations):
        t0 = time.perf_counter()
        fn()
        t1 = time.perf_counter()
        times.append((t1 - t0) * 1_000_000)  # microseconds

    avg = sum(times) / len(times)
    print(f"  {operation:35s}  {avg:10.2f} μs")
    return avg


# ── Benchmarks ─────────────────────────────────────────────────────


def benchmark_sizes(*sizes: int) -> dict[int, dict[str, float]]:
    """Run all benchmarks for the given manifest sizes.

    Parameters
    ----------
    *sizes:
        Number of capabilities to benchmark (e.g., 1, 10, 100, 1000).

    Returns
    -------
    dict[int, dict[str, float]]
        Size → {operation: average_time_us}
    """
    results: dict[int, dict[str, float]] = {}

    for n in sizes:
        print(f"\n{'─' * 60}")
        print(f"  Capabilities: {n}")
        print(f"{'─' * 60}")

        acm, key = _generate_manifest(n)
        acm_dict = acm.to_dict()

        ops: dict[str, float] = {}

        # 1. Manifest load
        ops["load"] = _measure(
            "Manifest load (from dict)",
            lambda d=acm_dict: ACM.load(d),
        )

        # 2. Signature verification
        trusted = [key.public_key()]
        ops["verify"] = _measure(
            "Signature verification",
            lambda m=acm, t=trusted: m.verify(trusted_keys=t),
        )

        # 3. ACM.check()
        ops["check"] = _measure(
            "ACM.check(resource, action)",
            lambda m=acm: m.check(
                resource="resource_0",
                action="action_0",
                tool="test_tool",
                cost=0.01,
                session_cost=0.02,
                session_tokens=100,
                model="gpt-5",
                execution_seconds=10,
            ),
        )

        # 4. Delegation
        child_caps = [Capability(resource="resource_0", action="action_0")]
        ops["delegate"] = _measure(
            "Delegation",
            lambda m=acm, k=key, cc=child_caps: m.delegate(
                child_spiffe_id="spiffe://org/agent/child",
                capabilities=cc,
                key=k,
            ),
        )

        results[n] = ops

    return results


# ── Report ─────────────────────────────────────────────────────────


def print_report(results: dict[int, dict[str, float]]) -> None:
    """Print a formatted markdown table of benchmark results.

    Parameters
    ----------
    results:
        Size → {operation: average_time_us}
    """
    print(f"\n{'=' * 60}")
    print("  Benchmark Results Summary")
    print(f"{'=' * 60}")
    print()

    # Find all operations
    ops = ["load", "verify", "check", "delegate"]
    op_labels = {
        "load": "Load",
        "verify": "Verify Signature",
        "check": "ACM.check()",
        "delegate": "Delegate",
    }

    sizes = sorted(results.keys())

    # Header
    header = f"{'Operation':<25s}"
    for s in sizes:
        header += f"  {'n=' + str(s):<14s}"
    print(header)
    print(f"{'─' * 25}  {'─' * (14 * len(sizes))}")

    for op in ops:
        row = f"{op_labels[op]:<25s}"
        for s in sizes:
            val_us = results[s][op]
            row += f"  {val_us:>8.2f} μs   "
        print(row)

    print()
    print("  (Lower is better. Measured as average of 100 iterations.)")
    print(f"{'=' * 60}")


# ── Main ───────────────────────────────────────────────────────────


def main() -> None:
    """Run all benchmarks and print the report."""
    print("=" * 60)
    print("  CapForge Benchmarks")
    print("=" * 60)
    print()
    print("  Platform:", sys.platform)
    print("  Python:", sys.version.split()[0])
    print()

    results = benchmark_sizes(1, 10, 100, 1000)
    print_report(results)


if __name__ == "__main__":
    main()
