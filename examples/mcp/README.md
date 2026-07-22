# MCP Integration Example

Demonstrates how to protect MCP (Model Context Protocol) tool execution
using CapForge's Agent Capability Manifest (ACM).

## Overview

Every tool invocation passes through `ACM.check()` before execution.
If the ACM denies the request, the tool raises `MCPPermissionError`
with a structured error response.

```
┌──────────────────┐     Tool Call      ┌──────────────────────┐
│   MCP Client     │ ──────────────────►│   MCP Server         │
│  (Claude, etc.)  │                    │                      │
└──────────────────┘                    │  ┌────────────────┐  │
                                        │  │ ACM.check()    │  │
                                        │  │ ┌───────────┐  │  │
                                        │  │ │ Temporal  │  │  │
                                        │  │ │ Capability│  │  │
                                        │  │ │ Budget    │  │  │
                                        │  │ │ Model     │  │  │
                                        │  │ │ Tool      │  │  │
                                        │  │ │ Time      │  │  │
                                        │  │ └───────────┘  │  │
                                        │  └────────┬───────┘  │
                                        │    ┌──────┴───────┐  │
                                        │    │  Allowed?    │  │
                                        │    └──┬──────┬────┘  │
                                        │   Yes │      │ No    │
                                        │    ┌──┘      └──┐   │
                                        │    ▼            ▼    │
                                        │ Tool      MCPPermission│
                                        │ Executes  Error       │
                                        │    ▼            ▼    │
                ┌───────────────────────┴──────────────────┘
                │
                ▼
         Result or Error
```

## Tools

| Tool | Capability Required | Description |
|:-----|:--------------------|:------------|
| `send_email` | `email:send` | Send an email |
| `query_database` | `database:read` | Execute a read query |
| `write_database` | `database:write` | Write data to database |
| `get_weather` | `weather:read` | Get weather for a city |
| `delete_user` | `user_management:delete` | Delete a user |

All tools are authorized by the ACM manifest in `manifest.json`.

## Prerequisites

```bash
pip install capforge capforge-mcp mcp
```

## Quick Start

```bash
# 1. Start the server
uv run examples/mcp/server.py

# 2. In another terminal, test with MCP Inspector
npx @modelcontextprotocol/inspector

# 3. Or run the automated demo
bash examples/mcp/demo.sh
```

## Expected Behavior

| Scenario | Result | Description |
|:---------|:-------|:------------|
| Authorized tool | ✅ Success | Tool executes normally |
| Unauthorized capability | ❌ `MCPPermissionError` | Resource:action not in ACM |
| Expired ACM | ❌ `MCPPermissionError` | Temporal validity check |
| Budget exceeded | ❌ `MCPPermissionError` | Cost/token budget check |
| Blocked tool | ❌ `MCPPermissionError` | Tool on disallowed list |

## Architecture

```
Server Setup:
  MCP Server (FastMCP) ─── ACMProtectedMCP ─── ACM (signed manifest)
                           │
                           ├── tool("email:send")        → ACM.check()
                           ├── tool("database:read")     → ACM.check()
                           ├── tool("database:write")    → ACM.check()
                           ├── tool("weather:read")      → ACM.check()
                           └── tool("user_management:delete") → ACM.check()
```

## Files

| File | Purpose |
|:-----|:--------|
| `server.py` | MCP server with ACM-protected tools |
| `manifest.json` | Signed ACM manifest authorizing capabilities |
| `demo.sh` | Automated demo script |
| `README.md` | This file |

## See Also

- [CapForge README](../../README.md)
- [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)
- [FastMCP Documentation](https://py.sdk.modelcontextprotocol.io/)
