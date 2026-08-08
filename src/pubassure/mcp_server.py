"""Dependency-free MCP Streamable HTTP server for publishing assurance tools.

The server implements the stateless MCP 2026-07-28 core used by this project
and a minimal legacy initialization path for 2025-era clients. It intentionally
does not implement subscriptions, prompts, resources, or server-side storage.
"""

from __future__ import annotations

import argparse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sys
from typing import Any, Mapping, Sequence

from . import __version__
from .challenges import ChallengeRegistry
from .provenance import certificate_from_events


MODERN_PROTOCOL = "2026-07-28"
LEGACY_PROTOCOL = "2025-11-25"
SERVER_INFO = {"name": "pubassure", "version": __version__}
SERVER_INFO_META_KEY = "io.modelcontextprotocol/serverInfo"
PROTOCOL_META_KEY = "io.modelcontextprotocol/protocolVersion"
CAPABILITIES_META_KEY = "io.modelcontextprotocol/clientCapabilities"
MAX_REQUEST_BYTES = 4 * 1024 * 1024


def tool_definitions() -> list[dict[str, Any]]:
    """Return a stable, deterministic tool list."""
    tools = [
        {
            "name": "publishing_assurance_info",
            "title": "Publishing Assurance Integration Guide",
            "description": (
                "Explain the provenance and generative-publishing evaluation "
                "capabilities, privacy boundaries, and available integration modes."
            ),
            "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        },
        {
            "name": "list_publishing_challenges",
            "title": "List Publishing Evaluation Challenges",
            "description": (
                "List public generation, classification, and repair challenges. "
                "Answer keys and scoring rules are never returned."
            ),
            "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        },
        {
            "name": "get_publishing_challenge",
            "title": "Get a Publishing Evaluation Challenge",
            "description": (
                "Get the public task input for a challenge without its evaluator-only checks."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {"challenge_id": {"type": "string", "minLength": 1}},
                "required": ["challenge_id"],
                "additionalProperties": False,
            },
        },
        {
            "name": "evaluate_publishing_submission",
            "title": "Evaluate an Inline Publishing Submission",
            "description": (
                "Score a submission using ephemeral in-memory/local temporary files. "
                "The service does not retain artifacts. Do not send confidential, "
                "personal, or unpublished material to a server you do not control."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "challenge_id": {"type": "string", "minLength": 1},
                    "submission": {"type": "object"},
                    "artifacts": {
                        "type": "object",
                        "description": "Map artifact ids to UTF-8 text or {text, media_type} objects.",
                    },
                },
                "required": ["challenge_id", "submission"],
                "additionalProperties": False,
            },
        },
        {
            "name": "verify_provenance_chain",
            "title": "Verify a Publishing Provenance Chain",
            "description": (
                "Verify canonical public or redacted provenance events and return a "
                "summary certificate. Prefer local verification for private ledgers."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "events": {"type": "array", "items": {"type": "object"}},
                    "project_name": {"type": "string", "minLength": 1},
                    "claims": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["events", "project_name"],
                "additionalProperties": False,
            },
        },
    ]
    return sorted(tools, key=lambda item: item["name"])


class MCPApplication:
    """Stateless JSON-RPC application independent of its HTTP transport."""

    def __init__(self, challenge_dir: Path | str | None = None) -> None:
        self.registry = ChallengeRegistry(challenge_dir)
        self._tools = {item["name"]: item for item in tool_definitions()}

    @staticmethod
    def _result_meta() -> dict[str, Any]:
        return {SERVER_INFO_META_KEY: dict(SERVER_INFO)}

    @staticmethod
    def _rpc_error(request_id: Any, code: int, message: str, data: Any = None) -> dict[str, Any]:
        error: dict[str, Any] = {"code": code, "message": message}
        if data is not None:
            error["data"] = data
        return {"jsonrpc": "2.0", "id": request_id, "error": error}

    def _call_tool(self, name: str, arguments: Mapping[str, Any]) -> dict[str, Any]:
        if name == "publishing_assurance_info":
            return {
                "service": "Publishing Assurance Toolkit",
                "integration_modes": [
                    "remote MCP over Streamable HTTP",
                    "portable agent skill",
                    "Python SDK and command-line interface",
                ],
                "capabilities": [
                    "tamper-evident provenance",
                    "human expressive-contribution records",
                    "generation, classification, and repair evaluations",
                    "portable JSON and HTML reports",
                ],
                "privacy": (
                    "Use the local SDK for confidential work. The hosted evaluator is "
                    "stateless and retains no artifacts, but submissions still transit the network."
                ),
            }
        if name == "list_publishing_challenges":
            return {"challenges": self.registry.list_public()}
        if name == "get_publishing_challenge":
            return self.registry.get_public(str(arguments.get("challenge_id") or ""))
        if name == "evaluate_publishing_submission":
            submission = arguments.get("submission")
            artifacts = arguments.get("artifacts")
            if not isinstance(submission, Mapping):
                raise ValueError("submission must be an object")
            if artifacts is not None and not isinstance(artifacts, Mapping):
                raise ValueError("artifacts must be an object")
            return self.registry.score_inline(
                str(arguments.get("challenge_id") or ""),
                submission,
                artifacts,
            )
        if name == "verify_provenance_chain":
            events = arguments.get("events")
            if not isinstance(events, list):
                raise ValueError("events must be an array")
            return certificate_from_events(
                events,
                public_project_name=str(arguments.get("project_name") or ""),
                claims=list(arguments.get("claims") or []),
            )
        raise KeyError(name)

    def handle(self, request: Mapping[str, Any], headers: Mapping[str, str]) -> tuple[int, dict[str, Any] | None]:
        request_id = request.get("id")
        if request.get("jsonrpc") != "2.0" or not isinstance(request.get("method"), str):
            return HTTPStatus.BAD_REQUEST, self._rpc_error(request_id, -32600, "Invalid Request")
        method = request["method"]
        params = request.get("params") or {}
        if not isinstance(params, Mapping):
            return HTTPStatus.BAD_REQUEST, self._rpc_error(request_id, -32602, "Invalid params")

        request_meta = params.get("_meta") if isinstance(params.get("_meta"), Mapping) else {}
        body_protocol = request_meta.get(PROTOCOL_META_KEY)
        header_protocol = headers.get("mcp-protocol-version")
        modern = body_protocol == MODERN_PROTOCOL or header_protocol == MODERN_PROTOCOL
        if modern:
            mismatches = []
            if body_protocol != MODERN_PROTOCOL or header_protocol != MODERN_PROTOCOL:
                mismatches.append("Mcp-Protocol-Version")
            if request_meta.get(CAPABILITIES_META_KEY) is None:
                mismatches.append("clientCapabilities metadata")
            if headers.get("mcp-method") != method:
                mismatches.append("Mcp-Method")
            expected_name = params.get("name") if method == "tools/call" else None
            if expected_name is not None and headers.get("mcp-name") != expected_name:
                mismatches.append("Mcp-Name")
            if mismatches:
                return HTTPStatus.BAD_REQUEST, self._rpc_error(
                    request_id,
                    -32020,
                    "HeaderMismatch",
                    {"mismatches": mismatches},
                )

        if method == "notifications/initialized":
            return HTTPStatus.ACCEPTED, None
        if method == "initialize":
            result = {
                "protocolVersion": LEGACY_PROTOCOL,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": dict(SERVER_INFO),
                "instructions": "Publishing provenance and generative-system evaluation tools.",
            }
        elif method == "server/discover":
            result = {
                "resultType": "complete",
                "supportedVersions": [MODERN_PROTOCOL, LEGACY_PROTOCOL],
                "capabilities": {"tools": {"listChanged": False}},
                "instructions": (
                    "Use public challenges for evaluation. Keep confidential manuscripts "
                    "and private provenance in the local SDK."
                ),
                "ttlMs": 300000,
                "cacheScope": "public",
            }
        elif method == "tools/list":
            result = {
                "resultType": "complete",
                "tools": list(self._tools.values()),
                "ttlMs": 300000,
                "cacheScope": "public",
            }
        elif method == "tools/call":
            name = params.get("name")
            arguments = params.get("arguments") or {}
            if not isinstance(name, str) or not isinstance(arguments, Mapping):
                return HTTPStatus.OK, self._rpc_error(request_id, -32602, "Invalid params")
            if name not in self._tools:
                return HTTPStatus.OK, self._rpc_error(request_id, -32602, f"Unknown tool: {name}")
            try:
                structured = self._call_tool(name, arguments)
                result = {
                    "resultType": "complete",
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(structured, ensure_ascii=False, indent=2),
                        }
                    ],
                    "structuredContent": structured,
                    "isError": False,
                }
            except (KeyError, TypeError, ValueError) as exc:
                result = {
                    "resultType": "complete",
                    "content": [{"type": "text", "text": str(exc)}],
                    "isError": True,
                }
        else:
            return HTTPStatus.OK, self._rpc_error(request_id, -32601, "Method not found")

        if modern:
            result["_meta"] = self._result_meta()
        return HTTPStatus.OK, {"jsonrpc": "2.0", "id": request_id, "result": result}


def _allowed_hosts() -> set[str]:
    configured = os.environ.get(
        "PUBASSURE_ALLOWED_HOSTS", "bigfivekiller.online,localhost,127.0.0.1"
    )
    return {item.strip().casefold() for item in configured.split(",") if item.strip()}


def make_handler(
    application: MCPApplication,
    mcp_path: str = "/mcp/pubassure",
) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        server_version = "pubassure-mcp"

        def _host_allowed(self) -> bool:
            host = (self.headers.get("Host") or "").split(":", 1)[0].casefold()
            return host in _allowed_hosts()

        def _send_json(self, status: int, value: Mapping[str, Any]) -> None:
            body = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802
            if not self._host_allowed():
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "host not allowed"})
                return
            if self.path == "/healthz":
                self._send_json(HTTPStatus.OK, {"status": "ok", "service": "pubassure-mcp"})
                return
            if self.path == mcp_path:
                self.send_response(HTTPStatus.METHOD_NOT_ALLOWED)
                self.send_header("Allow", "POST")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})

        def do_POST(self) -> None:  # noqa: N802
            if not self._host_allowed():
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "host not allowed"})
                return
            if self.path != mcp_path:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})
                return
            try:
                length = int(self.headers.get("Content-Length") or "0")
            except ValueError:
                length = -1
            if length < 0 or length > MAX_REQUEST_BYTES:
                self._send_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "request too large"})
                return
            try:
                request = json.loads(self.rfile.read(length))
            except (UnicodeDecodeError, json.JSONDecodeError):
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    MCPApplication._rpc_error(None, -32700, "Parse error"),
                )
                return
            if not isinstance(request, Mapping):
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    MCPApplication._rpc_error(None, -32600, "Invalid Request"),
                )
                return
            normalized_headers = {key.casefold(): value for key, value in self.headers.items()}
            status, response = application.handle(request, normalized_headers)
            if response is None:
                self.send_response(status)
                self.send_header("Content-Length", "0")
                self.end_headers()
            else:
                self._send_json(status, response)

        def log_message(self, format: str, *args: Any) -> None:
            # Deliberately log only transport metadata; never request bodies.
            print(
                f'{self.address_string()} - {format % args}',
                file=sys.stderr,
                flush=True,
            )

    return Handler


def serve(
    host: str = "0.0.0.0",
    port: int = 8522,
    *,
    challenge_dir: Path | str | None = None,
    mcp_path: str = "/mcp/pubassure",
) -> None:
    application = MCPApplication(challenge_dir)
    server = ThreadingHTTPServer((host, port), make_handler(application, mcp_path))
    print(f"pubassure MCP listening on {host}:{port}{mcp_path}", file=sys.stderr)
    server.serve_forever()


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pubassure-mcp")
    parser.add_argument("--host", default=os.environ.get("PUBASSURE_HOST", "0.0.0.0"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("PUBASSURE_PORT", "8522")))
    parser.add_argument("--challenge-dir", type=Path)
    parser.add_argument(
        "--path",
        default=os.environ.get("PUBASSURE_MCP_PATH", "/mcp/pubassure"),
    )
    args = parser.parse_args(argv)
    serve(args.host, args.port, challenge_dir=args.challenge_dir, mcp_path=args.path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
