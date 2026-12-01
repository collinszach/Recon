"""Recon's MCP server.

Named `recon_mcp`, not `mcp`: the old `api/mcp/` package shadowed the `mcp`
SDK on the import path (the API image runs from /app, so `import mcp` found
the local folder first), which meant `from mcp.server.fastmcp import FastMCP`
always failed and the server never started.

    python -m recon_mcp            # stdio, for Claude Desktop / Claude Code locally
    python -m recon_mcp.http       # streamable HTTP, for claude.ai connectors
"""
