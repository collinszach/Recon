"""stdio transport: `python -m recon_mcp` (Claude Desktop / Claude Code on the tailnet)."""
from recon_mcp.tools import build_server


def main():
    build_server().run()


if __name__ == "__main__":
    main()
