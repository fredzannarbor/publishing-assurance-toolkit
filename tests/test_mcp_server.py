from __future__ import annotations

from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import threading
import unittest
from urllib.request import Request, urlopen

from pubassure.mcp_server import (
    CAPABILITIES_META_KEY,
    MCPApplication,
    MODERN_PROTOCOL,
    PROTOCOL_META_KEY,
    make_handler,
)


ROOT = Path(__file__).resolve().parents[1]


def modern_request(method: str, params: dict | None = None) -> tuple[dict, dict[str, str]]:
    supplied = dict(params or {})
    supplied["_meta"] = {
        PROTOCOL_META_KEY: MODERN_PROTOCOL,
        CAPABILITIES_META_KEY: {},
        "io.modelcontextprotocol/clientInfo": {"name": "test", "version": "1"},
    }
    request = {"jsonrpc": "2.0", "id": "test-1", "method": method, "params": supplied}
    headers = {
        "mcp-protocol-version": MODERN_PROTOCOL,
        "mcp-method": method,
    }
    if method == "tools/call":
        headers["mcp-name"] = supplied["name"]
    return request, headers


class MCPApplicationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.application = MCPApplication(ROOT / "challenges")

    def test_modern_discover_and_tool_list(self) -> None:
        request, headers = modern_request("server/discover")
        status, response = self.application.handle(request, headers)
        self.assertEqual(status, 200)
        self.assertIn(MODERN_PROTOCOL, response["result"]["supportedVersions"])
        self.assertEqual(response["result"]["cacheScope"], "public")

        request, headers = modern_request("tools/list")
        _, response = self.application.handle(request, headers)
        names = [tool["name"] for tool in response["result"]["tools"]]
        self.assertEqual(names, sorted(names))
        self.assertIn("evaluate_publishing_submission", names)

    def test_public_challenge_never_contains_checks(self) -> None:
        request, headers = modern_request(
            "tools/call",
            {
                "name": "get_publishing_challenge",
                "arguments": {"challenge_id": "classification.genre-mini.v1"},
            },
        )
        _, response = self.application.handle(request, headers)
        challenge = response["result"]["structuredContent"]
        self.assertNotIn("checks", challenge)
        self.assertNotIn("answers", json.dumps(challenge))

    def test_inline_classification_is_scored_without_artifacts(self) -> None:
        submission = json.loads(
            (ROOT / "examples/submissions/genre-mini.json").read_text(encoding="utf-8")
        )
        request, headers = modern_request(
            "tools/call",
            {
                "name": "evaluate_publishing_submission",
                "arguments": {
                    "challenge_id": "classification.genre-mini.v1",
                    "submission": submission,
                    "artifacts": {},
                },
            },
        )
        _, response = self.application.handle(request, headers)
        report = response["result"]["structuredContent"]
        self.assertEqual(report["verdict"], "pass")
        self.assertEqual(report["retention"], "No submission or artifact persistence by pubassure.")

    def test_modern_header_mismatch_is_rejected(self) -> None:
        request, headers = modern_request("tools/list")
        headers["mcp-method"] = "tools/call"
        status, response = self.application.handle(request, headers)
        self.assertEqual(status, 400)
        self.assertEqual(response["error"]["code"], -32020)

    def test_legacy_initialize_remains_available(self) -> None:
        request = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2025-11-25", "capabilities": {}},
        }
        status, response = self.application.handle(request, {})
        self.assertEqual(status, 200)
        self.assertEqual(response["result"]["protocolVersion"], "2025-11-25")


class MCPHTTPTests(unittest.TestCase):
    def test_health_and_modern_tool_call_over_http(self) -> None:
        application = MCPApplication(ROOT / "challenges")
        server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(application))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{server.server_port}"
            with urlopen(base + "/healthz", timeout=2) as response:
                self.assertEqual(json.loads(response.read())["status"], "ok")
            body, headers = modern_request(
                "tools/call", {"name": "list_publishing_challenges", "arguments": {}}
            )
            wire_headers = {key.title(): value for key, value in headers.items()}
            wire_headers["Content-Type"] = "application/json"
            request = Request(
                base + "/mcp/pubassure",
                data=json.dumps(body).encode("utf-8"),
                headers=wire_headers,
                method="POST",
            )
            with urlopen(request, timeout=2) as response:
                value = json.loads(response.read())
            self.assertFalse(value["result"]["isError"])
            self.assertEqual(len(value["result"]["structuredContent"]["challenges"]), 3)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
