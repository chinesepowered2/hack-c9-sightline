#!/usr/bin/env python3
"""Call a tool on the JetBrains IDE's built-in MCP server (streamable HTTP).

Usage: python3 scripts/ide-mcp-call.py <tool_name> ['<json_arguments>']
Env: IJ_MCP_PORT (default 64462). Injects projectPath for this repo when absent.
"""
import json
import os
import pathlib
import sys
import urllib.request

PORT = os.environ.get("IJ_MCP_PORT", "64462")
URL = f"http://127.0.0.1:{PORT}/stream"
ROOT = str(pathlib.Path(__file__).resolve().parent.parent)


def post(payload: dict, session: str | None) -> tuple[str | None, dict | None]:
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    if session:
        headers["Mcp-Session-Id"] = session
    req = urllib.request.Request(URL, json.dumps(payload).encode(), headers)
    with urllib.request.urlopen(req, timeout=120) as resp:
        sid = resp.headers.get("mcp-session-id", session)
        body = resp.read().decode()
    if not body.strip():
        return sid, None
    if body.lstrip().startswith("event:") or "\ndata:" in body or body.startswith("data:"):
        for line in body.splitlines():
            if line.startswith("data:"):
                return sid, json.loads(line[5:])
        return sid, None
    return sid, json.loads(body)


def main() -> None:
    tool = sys.argv[1] if len(sys.argv) > 1 else "get_project_modules"
    args = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
    args.setdefault("projectPath", ROOT)
    sid, init = post(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "sightline-conductor", "version": "1.0"},
            },
        },
        None,
    )
    assert init and "result" in init, f"initialize failed: {init}"
    post({"jsonrpc": "2.0", "method": "notifications/initialized"}, sid)
    _, result = post(
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": tool, "arguments": args},
        },
        sid,
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()