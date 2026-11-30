"""Recon MCP over streamable HTTP, for claude.ai custom connectors and Claude Code.

    RECON_MCP_TOKEN=<32+ random chars> python -m recon_mcp.http

Auth: claude.ai custom connectors speak OAuth or nothing; they can't send a
static header. So the token can ride in the path instead:

    https://recon-mcp.example.com/mcp/<RECON_MCP_TOKEN>     (claude.ai connector URL)
    https://recon-mcp.example.com/mcp  + Authorization: Bearer <RECON_MCP_TOKEN>
                                                            (Claude Code, curl)

Anything else gets a bare 404, including OAuth discovery probes, which tells
clients there's no OAuth to negotiate. The path token is a shared secret: it
sits in the connector settings and in Cloudflare's edge logs, so treat the
connector URL like a password and rotate it by changing RECON_MCP_TOKEN.
Write tools stay off unless RECON_MCP_WRITE=true (see tools.py).
"""
from __future__ import annotations

import hmac
import logging
import os

import uvicorn

from recon_mcp.tools import build_server

log = logging.getLogger("recon.mcp")

MCP_PATH = "/mcp"
MIN_TOKEN_LEN = 32


def _plain(status: int, body: bytes):
    async def send_it(send):
        await send({"type": "http.response.start", "status": status,
                    "headers": [(b"content-type", b"text/plain"),
                                (b"content-length", str(len(body)).encode())]})
        await send({"type": "http.response.body", "body": body})
    return send_it


class TokenGate:
    """ASGI wrapper: checks the token, then hands /mcp requests to the MCP app."""

    def __init__(self, app, token: str):
        self.app = app
        self.token = token.encode()

    def _ok(self, candidate: str | bytes | None) -> bool:
        if not candidate:
            return False
        if isinstance(candidate, str):
            candidate = candidate.encode()
        return hmac.compare_digest(candidate, self.token)

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            return await self.app(scope, receive, send)
        if scope["type"] != "http":
            return
        path = scope.get("path", "")
        if path == "/healthz":
            return await _plain(200, b"ok")(send)

        allowed = False
        if path.startswith(MCP_PATH + "/"):
            token, _, rest = path[len(MCP_PATH) + 1:].partition("/")
            if self._ok(token):
                allowed = True
                new_path = MCP_PATH + (f"/{rest}" if rest else "")
                scope = dict(scope, path=new_path, raw_path=new_path.encode())
        elif path in (MCP_PATH, MCP_PATH + "/"):
            auth = dict(scope.get("headers") or []).get(b"authorization", b"")
            if auth[:7].lower() == b"bearer ":
                allowed = self._ok(auth[7:].strip())
            scope = dict(scope, path=MCP_PATH, raw_path=MCP_PATH.encode())

        if not allowed:
            return await _plain(404, b"not found")(send)
        return await self.app(scope, receive, send)


def build_app(token: str):
    if len(token) < MIN_TOKEN_LEN:
        raise SystemExit(f"RECON_MCP_TOKEN must be at least {MIN_TOKEN_LEN} characters "
                         "(try: python -c 'import secrets; print(secrets.token_urlsafe(32))')")
    server = build_server(stateless_http=True, json_response=True,
                          streamable_http_path=MCP_PATH)
    return TokenGate(server.streamable_http_app(), token)


def main():
    logging.basicConfig(level=logging.INFO)
    app = build_app(os.getenv("RECON_MCP_TOKEN", ""))
    port = int(os.getenv("RECON_MCP_PORT", "8011"))
    # proxy_headers off: the only client is cloudflared on localhost, and
    # nothing here keys on client IP.
    uvicorn.run(app, host="0.0.0.0", port=port, proxy_headers=False,
                log_level="info", access_log=False)


if __name__ == "__main__":
    main()
