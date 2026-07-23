# CapForge MCP Adapter

**ACM-controlled AI agent tool execution via the Model Context Protocol.**

---

## Overview

`capforge-mcp` is the official [Model Context Protocol](https://modelcontextprotocol.io/) integration for [CapForge](https://github.com/shashank123r/capforge). It lets you protect every MCP tool invocation against an [Agent Capability Manifest (ACM)](https://github.com/shashank123r/capforge/blob/main/SPEC.md) — a signed policy document that defines what actions an agent is allowed to perform.

Every tool call passes through `ACM.check()` before execution. Unauthorized attempts are rejected with a structured `MCPPermissionError`.

## Installation

```bash
pip install capforge-mcp
```

Requires Python 3.12+.

## Quick Start

```python
from capforge import ACM
from capforge_mcp import ACMProtectedMCP

# Load your signed capability manifest
acm = ACM.load("manifest.json")

# Create an ACM-protected MCP server
mcp = ACMProtectedMCP("MyServer", acm=acm)

# Register a protected tool
@mcp.tool(resource="email", action="send")
def send_email(to: str, body: str) -> str:
    return f"Sent to {to}: {body}"

# Run the server
mcp.run(transport="stdio")
```

## API

| Symbol | Description |
|:-------|:------------|
| `ACMProtectedMCP` | `FastMCP` wrapper with built-in ACM authorization |
| `acm_protected` | Decorator for adding ACM checks to any MCP tool |
| `MCPPermissionError` | Structured error raised on denied tool invocations |

## Dependency

`capforge-mcp` requires the [capforge](https://pypi.org/project/capforge/) core package (`pip install capforge`) and the [MCP Python SDK](https://pypi.org/project/mcp/) (`mcp>=1.28,<2`). Both are installed automatically as dependencies.

## License

Apache 2.0
