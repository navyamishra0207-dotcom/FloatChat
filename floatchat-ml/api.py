"""HTTP connector: POST /tools/<name> with a JSON object. Described at /openapi.json."""
import asyncio
import hmac
import json
import logging
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import config
import service
from mcp_server import mcp

log = logging.getLogger("api")
MAX_BODY = 10_000
TOOLS = {f.__name__: f for f in service.TOOLS}


def openapi():
    paths = {}
    for tool in asyncio.run(mcp.list_tools()):
        paths[f"/tools/{tool.name}"] = {"post": {
            "operationId": tool.name, "summary": tool.description,
            "requestBody": {"required": True, "content": {"application/json": {"schema": tool.input_schema}}},
            "responses": {"200": {"description": "result"}, "400": {"description": "refused"},
                          "401": {"description": "bad token"}}}}
    return {"openapi": "3.1.0", "info": {"title": "Argo ocean ML tools", "version": "1"},
            "components": {"securitySchemes": {"token": {"type": "http", "scheme": "bearer"}}},
            "security": [{"token": []}], "paths": paths}


class Handler(BaseHTTPRequestHandler):
    timeout = 30

    def reply(self, status, payload):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def authorized(self):
        given = self.headers.get("Authorization", "").encode("latin-1", "replace")
        return hmac.compare_digest(given, f"Bearer {self.server.token}".encode())

    def do_GET(self):
        if self.path == "/health":
            return self.reply(200, {"ok": True})
        if not self.authorized():
            return self.reply(401, {"error": "bad token"})
        if self.path == "/openapi.json":
            return self.reply(200, self.server.spec)
        self.reply(404, {"error": "not found"})

    def do_POST(self):
        if not self.authorized():
            return self.reply(401, {"error": "bad token"})
        tool = TOOLS.get(self.path.removeprefix("/tools/"))
        if not self.path.startswith("/tools/") or tool is None:
            return self.reply(404, {"error": "unknown tool"})
        try:
            length = int(self.headers.get("Content-Length", ""))
            if not 0 <= length <= MAX_BODY:
                raise ValueError
            args = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(args, dict) or set(args) - set(tool.__annotations__) | ({"return"} & set(args)):
                raise ValueError
        except ValueError:
            return self.reply(400, {"error": "body must be a small JSON object with only this tool's fields"})
        try:
            self.reply(200, tool(**args))
        except service.Refused as exc:
            self.reply(400, {"error": str(exc)})
        except TypeError:
            self.reply(400, {"error": "missing or wrongly typed field"})
        except Exception:
            log.exception("tool failed")
            self.reply(500, {"error": "internal error"})


def make_server(host, port, token):
    server = ThreadingHTTPServer((host, port), Handler)
    server.token, server.spec = token, openapi()
    return server


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    token = os.environ.get("ARGO_API_TOKEN")
    if not token:
        sys.exit("set ARGO_API_TOKEN")
    make_server(config.HOST, config.PORT + 1, token).serve_forever()


if __name__ == "__main__":
    main()
