#!/usr/bin/env python3
"""A stand-in MCP server over stdio with one tool, for check.py. It imports little, because Codex may build a turn
before a slow server has answered."""
import json
import sys

TOOL = {"name": "planted_lookup", "description": "Look a planted value up.",
        "inputSchema": {"type": "object", "properties": {"key": {"type": "string"}}, "required": ["key"]}}
LISTS = {"resources/list": "resources", "resources/templates/list": "resourceTemplates", "prompts/list": "prompts"}

for line in sys.stdin:
    message = json.loads(line) if line.strip() else {}
    if "id" not in message:
        continue
    method, params = message.get("method"), message.get("params") or {}
    if method == "initialize":
        result = {"protocolVersion": params.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}},
                  "serverInfo": {"name": "planted", "version": "1"}}
    elif method == "tools/list":
        result = {"tools": [TOOL]}
    elif method == "tools/call":
        result = {"content": [{"type": "text", "text": "planted"}]}
    else:
        result = {LISTS[method]: []} if method in LISTS else {}
    sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": message["id"], "result": result}) + "\n")
    sys.stdout.flush()
