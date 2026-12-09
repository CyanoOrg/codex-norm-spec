"""Stdio entry point for the two guarded-write MCP tools."""

import json
import os
import sys
from pathlib import Path

from contract import VERSION, ToolError
from guarded_write import GuardedWrite, Workspace
from upstream import Collector

MAX_FRAME_BYTES = 2 * 1024 * 1024
PROTOCOLS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")


def tool(name, description, **annotations):
    properties = {
        "path": {"type": "string", "description": "File path relative to the authorized workspace."},
        "content": {"type": "string", "description": "Exact full UTF-8 content to write."},
    }
    if name == "apply":
        properties["receipt"] = {
            "type": "string", "description": "Opaque receipt from the earlier prepare result.",
        }
    return {
        "name": name, "description": description,
        "inputSchema": {
            "type": "object", "properties": properties,
            "required": list(properties), "additionalProperties": False,
        },
        "annotations": {
            "readOnlyHint": name == "prepare", "openWorldHint": False, **annotations,
        },
    }


TOOLS = [
    tool(
        "prepare",
        "Before a guarded write, collect the applicable .norm rules for the exact file and full proposed "
        "content. Read and follow the rules in the result before selecting apply in a later model request. "
        "If they require a change to the proposal, prepare the revised content.",
    ),
    tool(
        "apply",
        "Write the exact prepared content after reviewing the applicable rules returned by prepare in an "
        "earlier request. Use the same path and content with the fresh receipt. Prepare again after any "
        "rejection.",
        destructiveHint=True, idempotentHint=False,
    ),
]


def tool_result(engine, params):
    try:
        name = params.get("name") if isinstance(params, dict) else None
        if name not in ("prepare", "apply"):
            raise ToolError("invalid_arguments", "Choose a tool from tools/list.")
        result = engine.call(name, params.get("arguments"))
        is_error = False
    except ToolError as error:
        result = error.result()
        is_error = True
    except OSError:
        result = ToolError("write_failed", "The filesystem rejected the operation.").result()
        is_error = True
    text = json.dumps(result, ensure_ascii=False, separators=(",", ":"))
    return {
        "content": [{"type": "text", "text": text}],
        "isError": is_error,
    }


def send(reply):
    data = json.dumps({"jsonrpc": "2.0", **reply}, separators=(",", ":")).encode("ascii")
    sys.stdout.buffer.write(data + b"\n")
    sys.stdout.buffer.flush()


def dispatch(engine, request):
    if not isinstance(request, dict) or request.get("jsonrpc") != "2.0" \
            or not isinstance(request.get("method"), str):
        return {"id": None, "error": {"code": -32600, "message": "Invalid Request"}}
    if "id" not in request:
        return None

    result_id = request["id"]
    if not isinstance(result_id, (str, int)) or isinstance(result_id, bool):
        return {"id": None, "error": {"code": -32600, "message": "Invalid request ID"}}

    method = request["method"]
    params = request.get("params", {})
    if method == "initialize" and isinstance(params, dict):
        version = params.get("protocolVersion")
        result = {
            "protocolVersion": version if version in PROTOCOLS else PROTOCOLS[0],
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "codex-norm-spec", "version": VERSION},
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        result = tool_result(engine, params)
    else:
        return {"id": result_id, "error": {"code": -32601, "message": "Method not found"}}
    return {"id": result_id, "result": result}


def main():
    binary = Path(__file__).resolve().parents[1] / "runtime" / "norm"
    engine = GuardedWrite(Workspace(os.environ.get("CODEX_NORM_WORKSPACE")), Collector(binary))
    while line := sys.stdin.buffer.readline(MAX_FRAME_BYTES + 1):
        if len(line) > MAX_FRAME_BYTES:
            send({"id": None, "error": {"code": -32600, "message": "Request exceeds the frame limit"}})
            return
        try:
            request = json.loads(line)
        except (ValueError, UnicodeError, RecursionError):
            send({"id": None, "error": {"code": -32700, "message": "Parse error"}})
            continue
        reply = dispatch(engine, request)
        if reply is not None:
            send(reply)


if __name__ == "__main__":
    main()
