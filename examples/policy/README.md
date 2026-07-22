# CapForge Runtime Policy Engine Example

**Demonstrates the `ACM.check()` runtime authorization API** — evaluating capabilities, budgets, model restrictions, tool blocks, and execution time limits in a single call.

```
pip install capforge
python examples/policy/runtime_checks.py
```

---

## Architecture

```
ACM.check(resource, action, **kwargs)
    │
    ▼
RuntimeEvaluator.check(acm, ...)
    │
    ├── 1. _check_temporal()
    │     ├── Is the ACM expired?
    │     └── Is the not_before time reached?
    │
    ├── 2. _check_capability()
    │     └── Does (resource, action) exist in the manifest?
    │
    ├── 3. ConstraintEvaluator
    │     ├── Is the model allowed?
    │     ├── Is the tool blocked?
    │     └── Is execution time within limits?
    │
    ├── 4. BudgetEvaluator
    │     ├── Is the total session cost within budget?
    │     └── Are the session tokens within budget?
    │
    ▼
PolicyDecision(allowed, reason, failed_constraint, remaining_budget)
```

## Scenarios

| Scenario | Expected | Constraint |
|:---------|:---------|:-----------|
| Authorized action within limits | ✅ Allowed | — |
| Missing capability | ❌ Denied | `capability` |
| Session cost exceeds budget | ❌ Denied | `max_cost_per_session` |
| Disallowed tool | ❌ Denied | `disallowed_tools` |
| Invalid model | ❌ Denied | `allowed_models` |
| Execution time exceeds limit | ❌ Denied | `max_execution_seconds` |
| Expired ACM | ❌ Denied | `temporal` |

## Expected Output

```
Scenario 1: Authorized action within all limits
  ✅ Authorized action
     Allowed:        True
     Reason:         Action authorized
     Remaining:      {'cost': 0.45, 'tokens': 99500.0}

Scenario 2: Missing capability (delete_repo not authorized)
  ❌ Missing capability
     Allowed:        False
     Reason:         Capability 'github:delete_repo' is not authorized
     Failed on:      capability

Scenario 3: Session cost exceeds budget ($0.75 > $0.50)
  ❌ Budget exceeded
     Allowed:        False
     Reason:         Session cost $0.75 exceeds max $0.50
     Failed on:      max_cost_per_session

Scenario 4: Disallowed tool (bulk_invite)
  ❌ Blocked tool
     Allowed:        False
     Reason:         Tool 'bulk_invite' is disallowed
     Failed on:      disallowed_tools

Scenario 5: Model not in allowed_models (llama-3)
  ❌ Invalid model
     Allowed:        False
     Reason:         Model 'llama-3' not in allowed models
     Failed on:      allowed_models

Scenario 6: Execution time exceeds limit (600s > 300s)
  ❌ Timeout
     Allowed:        False
     Reason:         Execution time 600s exceeds max 300s
     Failed on:      max_execution_seconds

Scenario 7: Expired ACM
  ❌ Expired ACM
     Allowed:        False
     Reason:         ACM manifest is expired
     Failed on:      temporal
```
