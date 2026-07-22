# CapForge × OpenAI Agents SDK

**ACM-controlled OpenAI Agent** — wraps SDK function tools with CapForge authorization checks.

```
pip install capforge openai-agents
python examples/openai_agents/acm_controlled_agent.py
```

---

## Architecture

```
User Input
    │
    ▼
┌──────────────────────────────────────────────────────┐
│              OpenAI Agents SDK Runner                │
│                                                      │
│  ┌──────────────────────────────────────────────┐   │
│  │             Agent (with tools)               │   │
│  │                                              │   │
│  │  ┌──────────────────────────────────────┐   │   │
│  │  │   ACMControlledFunctionTool          │   │   │
│  │  │                                      │   │   │
│  │  │  1. ACM.check() ◄── acm.json        │   │   │
│  │  │     ├─ temporal validity             │   │   │
│  │  │     ├─ capability check              │   │   │
│  │  │     └─ constraint check              │   │   │
│  │  │                                      │   │   │
│  │  │  2. [if allowed]                     │   │   │
│  │  │     inner_tool.on_invoke_tool()      │   │   │
│  │  │                                      │   │   │
│  │  │  3. [if denied]                      │   │   │
│  │  │     raise PermissionError            │   │   │
│  │  └──────────────────────────────────────┘   │   │
│  └──────────────────────────────────────────────┘   │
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

The OpenAI Agents SDK uses `@function_tool` to decorate Python functions as agent tools. This example wraps each function tool with an ACM authorization check:

1. Before executing the function, `ACM.check()` is called with the tool's resource and action
2. If the check passes, the original function executes
3. If the check fails, a `PermissionError` is raised and caught by the agent

---

## Quick Start

```bash
# Install dependencies
pip install capforge openai-agents

# Run the example (no API key needed — tools don't call LLM)
python examples/openai_agents/acm_controlled_agent.py
```

---

## Expected Output

```
══════════════════════════════════════════════════════════════════════════
CapForge × OpenAI Agents SDK — ACM-Controlled Agent Example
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
| `acm_controlled_agent.py` | Complete runnable example |

---

## Related Documentation

- [CapForge ARCHITECTURE.md](../../ARCHITECTURE.md)
- [CapForge SPECIFICATION.md](../../SPECIFICATION.md)
- [OpenAI Agents SDK](https://openai.github.io/openai-agents-python/)
