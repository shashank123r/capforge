# CapForge × LangGraph

**ACM-controlled LangGraph agent** — wraps LangChain tools with ACM authorization checks before execution.

```
pip install capforge langgraph langchain-core
python examples/langgraph/basic_acm_agent.py
```

---

## Architecture

```
User Input
    │
    ▼
┌──────────────────────────────────────────────────┐
│              LangGraph StateGraph                │
│                                                  │
│    ┌──────────────────────────────────────┐      │
│    │          ToolNode                    │      │
│    │                                      │      │
│    │  ┌──────────────────────────────┐   │      │
│    │  │   ACMControlledTool          │   │      │
│    │  │                              │   │      │
│    │  │  1. ACM.check() ◄── acm.json │   │      │
│    │  │     ├─ temporal validity     │   │      │
│    │  │     ├─ capability check      │   │      │
│    │  │     └─ constraint check      │   │      │
│    │  │                              │   │      │
│    │  │  2. [if allowed]             │   │      │
│    │  │     inner_tool.invoke()      │   │      │
│    │  │                              │   │      │
│    │  │  3. [if denied]              │   │      │
│    │  │     raise PermissionError    │   │      │
│    │  └──────────────────────────────┘   │      │
│    └──────────────────────────────────────┘      │
└──────────────────────────────────────────────────┘
```

---

## What It Demonstrates

| Scenario | Expected Outcome |
|:---------|:-----------------|
| Authorized tool (`search_knowledge_base` → `knowledge_base:read`) | ✅ Executes |
| Unauthorized tool (`delete_user` → `user_management:delete` not in ACM) | ❌ PermissionError |
| Expired ACM | ❌ PermissionError |

---

## How It Works

1. **Create an ACM** that declares agent identity and authorized capabilities
2. **Sign the ACM** with an Ed25519 private key
3. **Wrap LangChain tools** with `ACMControlledTool` — each tool is paired with a `(resource, action)` capability
4. **Build a LangGraph** using the wrapped tools
5. **At runtime**, every tool invocation checks the ACM before delegating to the inner tool

---

## Quick Start

```bash
# Install dependencies
pip install capforge langgraph langchain-core

# Run the example
python examples/langgraph/basic_acm_agent.py
```

---

## Expected Output

```
══════════════════════════════════════════════════════════════════════════
CapForge × LangGraph — ACM-Controlled Agent Example
══════════════════════════════════════════════════════════════════════════

✅ Created ACM for agent: spiffe://acme-corp.com/agent/support-bot
   Authorized capabilities: 2
     - knowledge_base:read
     - email:send

──────────────────────────────────────────────────────────────────────────
🔒 Test: AUTHORIZED tool call
   Tool: search_knowledge_base (capability: knowledge_base:read)
──────────────────────────────────────────────────────────────────────────
   ✅ Tool executed: Knowledge base results for: ACM protocol docs

──────────────────────────────────────────────────────────────────────────
🔒 Test: UNAUTHORIZED tool call (capability not in ACM)
   Tool: delete_user (capability: user_management:delete)
   Expected: PermissionError
──────────────────────────────────────────────────────────────────────────
   ✅ Correctly blocked: ACM denied: Capability 'user_management:delete' is not authorized (constraint: capability)

──────────────────────────────────────────────────────────────────────────
🔒 Test: EXPIRED ACM
   Expected: PermissionError
──────────────────────────────────────────────────────────────────────────
   ✅ Correctly blocked: ACM denied: ACM manifest is expired (constraint: temporal)

══════════════════════════════════════════════════════════════════════════
Example completed successfully!
══════════════════════════════════════════════════════════════════════════
```

---

## Key Files

| File | Purpose |
|:-----|:--------|
| `basic_acm_agent.py` | Complete runnable example |
| `../capforge_langgraph/` | LangGraph adapter source (separate package) |

---

## Related Documentation

- [CapForge ARCHITECTURE.md](../../ARCHITECTURE.md)
- [CapForge SPECIFICATION.md](../../SPECIFICATION.md)
- [capforge-langgraph on PyPI](https://pypi.org/project/capforge-langgraph/)
