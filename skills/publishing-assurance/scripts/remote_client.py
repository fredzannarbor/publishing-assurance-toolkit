#!/usr/bin/env python3
"""Small dependency-free client for the public Publishing Assurance MCP tools."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any
from urllib.request import Request, urlopen
import uuid


PROTOCOL = "2026-07-28"


def call(endpoint: str, tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
    request_id = str(uuid.uuid4())
    body = {
        "jsonrpc": "2.0",
        "id": request_id,
        "method": "tools/call",
        "params": {
            "name": tool,
            "arguments": arguments,
            "_meta": {
                "io.modelcontextprotocol/protocolVersion": PROTOCOL,
                "io.modelcontextprotocol/clientInfo": {
                    "name": "publishing-assurance-skill",
                    "version": "0.1.0",
                },
                "io.modelcontextprotocol/clientCapabilities": {},
            },
        },
    }
    encoded = json.dumps(body).encode("utf-8")
    request = Request(
        endpoint,
        data=encoded,
        headers={
            "Content-Type": "application/json",
            "Mcp-Protocol-Version": PROTOCOL,
            "Mcp-Method": "tools/call",
            "Mcp-Name": tool,
        },
        method="POST",
    )
    with urlopen(request, timeout=60) as response:
        value = json.loads(response.read())
    if "error" in value:
        raise RuntimeError(value["error"])
    result = value["result"]
    if result.get("isError"):
        raise RuntimeError(result["content"][0]["text"])
    return result.get("structuredContent") or json.loads(result["content"][0]["text"])


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--endpoint", default="https://bigfivekiller.online/mcp/pubassure"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("info")
    commands.add_parser("list")
    get = commands.add_parser("get")
    get.add_argument("challenge_id")
    evaluate = commands.add_parser("evaluate")
    evaluate.add_argument("challenge_id")
    evaluate.add_argument("submission", type=Path)
    evaluate.add_argument("--artifact", action="append", default=[])
    args = parser.parse_args()

    if args.command == "info":
        value = call(args.endpoint, "publishing_assurance_info", {})
    elif args.command == "list":
        value = call(args.endpoint, "list_publishing_challenges", {})
    elif args.command == "get":
        value = call(
            args.endpoint,
            "get_publishing_challenge",
            {"challenge_id": args.challenge_id},
        )
    else:
        artifacts: dict[str, str] = {}
        for specification in args.artifact:
            artifact_id, separator, raw_path = specification.partition("=")
            if not separator:
                parser.error("--artifact must use ID=PATH")
            artifacts[artifact_id] = Path(raw_path).read_text(encoding="utf-8")
        submission = json.loads(args.submission.read_text(encoding="utf-8"))
        value = call(
            args.endpoint,
            "evaluate_publishing_submission",
            {
                "challenge_id": args.challenge_id,
                "submission": submission,
                "artifacts": artifacts,
            },
        )
    json.dump(value, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
