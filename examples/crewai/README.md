# CapForge × CrewAI

**ACM-controlled CrewAI agent** — wraps CrewAI tools with CapForge authorization checks before tool execution.

```
pip install capforge crewai
python examples/crewai/acm_controlled_crew.py
```

---

## Architecture

```
User Task
    │
    ▼
┌──────────────────────────────────────────────────────┐
│                    Crew                              │
│                                                      │
│  ┌──────────────────────────────────────────┐        │
│  │         Agent (with tools)               │        │
│  │                                          │        │
│  │  ┌──────────────────────────────────┐   │        │
│  │  │   ACMControlledCrewTool          │   │        │
│  │  │                                  │   │        │
│  │  │  1. ACM.check() ◄── acm.json    │   │        │
│  │  │     ├─ temporal validity         │   │        │
│  │  │     ├─ capability check          │   │        │
│  │  │     └─ constraint check          │   │        │
│  │  │                                  │   │        │
│  │  │  2. [if allowed]                 │   │        │
│  │  │     inner_tool._run()            │   │        │
│  │  │                                  │   │        │
│  │  │  3. [if denied]                  │   │        │
│  │  │     raise PermissionError        │   │        │
│  │  └──────────────────────────────────┘   │        │
│  └──────────────────────────────────────────┘        │
└──────────────────────────────────────────────────────┘
```

---

## What It Demonstrates

| Scenario | Expected Outcome |
|:---------|:-----------------|
| Authorized tool (`search_kb` → `knowledge_base:read`) | ✅ Executes |
| Unauthorized tool (`delete_user` → `user_management:delete` not in ACM) | ❌ PermissionError |

---

## How It Works

CrewAI tools are callable objects with a `_run()` method (similar to LangChain). The example wraps each CrewAI tool in an `ACMControlledCrewTool` that:

1. Checks the ACM is temporally valid (not expired)
2. Checks the requested capability exists in the ACM
3. Checks runtime constraints (budget, model, blocked tools)
4. Delegates to the inner tool only if all checks pass

---

## Quick Start

```bash
# Install dependencies
pip install capforge crewai

# Run the example
python examples/crewai/acm_controlled_crew.py
```

---

## Expected Output

```
══════════════════════════════════════════════════════════════════════════
CapForge × CrewAI — ACM-Controlled Agent Example
══════════════════════════════════════════════════════════════════════════

✅ Created ACM for agent: spiffe://acme-corp.com/agent/research-bot
   Authorized capabilities: 2
     - knowledge_base:read
     - email:send

──────────────────────────────────────────────────────────────────────────
🔒 Test: AUTHORIZED tool call
   Tool: search_kb (capability: knowledge_base:read)
──────────────────────────────────────────────────────────────────────────
   ✅ Tool executed successfully: Knowledge base results for: ACM protocol

──────────────────────────────────────────────────────────────────────────
🔒 Test: UNAUTHORIZED tool call
   Tool: delete_user (capability: user_management:delete)
──────────────────────────────────────────────────────────────────────────
   ✅ Correctly blocked: ACM denied: Capability 'user_management:delete' is not authorized (constraint: capability)

══════════════════════════════════════════════════════════════════════════
Example completed successfully!
══════════════════════════════════════════════════════════════════════════
```

---

## Key Files

| File | Purpose |
|:-----|:--------|
| `acm_controlled_crew.py` | Complete runnable example |

---

## Related Documentation

- [CapForge ARCHITECTURE.md](../../ARCHITECTURE.md)
- [CapForge SPECIFICATION.md](../../SPECIFICATION.md)
