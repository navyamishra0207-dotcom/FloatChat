"""MCP connector. `python mcp_server.py` (stdio) or `--http` (token required)."""
import argparse
import hmac
import os
import sys

from mcp.server import MCPServer

import config
import service

mcp = MCPServer("argo-ocean")
for tool in service.TOOLS:
    mcp.tool()(tool)


def require_token(app, token):
    expected = f"Bearer {token}".encode()

    async def guarded(scope, receive, send):
        if scope["type"] == "http":
            given = dict(scope["headers"]).get(b"authorization", b"")
            if not hmac.compare_digest(given, expected):
                await send({"type": "http.response.start", "status": 401, "headers": []})
                await send({"type": "http.response.body", "body": b"unauthorized"})
                return
        await app(scope, receive, send)

    return guarded


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--http", action="store_true")
    if not parser.parse_args().http:
        mcp.run()
        return
    token = os.environ.get("ARGO_API_TOKEN")
    if not token:
        sys.exit("set ARGO_API_TOKEN")
    import uvicorn
    app = mcp.streamable_http_app(host=config.HOST, stateless_http=True, json_response=True)
    uvicorn.run(require_token(app, token), host=config.HOST, port=config.PORT + 2)


if __name__ == "__main__":
    main()
