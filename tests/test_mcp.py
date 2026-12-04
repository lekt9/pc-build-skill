"""Stdio client against a fake `unb mcp` that speaks one JSON-RPC message per line."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

from pcbuild.mcp import UnbrowseClient, chunk_pages, unwrap_tool_result

ROOT = Path(__file__).resolve().parents[1]
FAKE = ROOT / "tests" / "fake_mcp.py"


class McpClientTests(unittest.TestCase):
    def test_fields_pages_and_ask_follow_the_documented_tools(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory) / "mcp.log"
            self._run_client(log)

    def _run_client(self, log: Path) -> None:
        command = [sys.executable, str(FAKE), str(log)]
        with UnbrowseClient(command, request_timeout=5) as client:
            resumed = client.do(
                goal="search Dynacore products",
                url="https://slow.example/search?q=7800X3D",
                fields=["*"],
                wait_ms=45000,
            )
            batch = client.do(
                goal="price PC parts",
                pages=[
                    {"url": "https://dynacoretech.com/search/suggest.json?q=a", "goal": "search Dynacore products"},
                    {"url": "https://www.amazon.sg/s?k=a", "goal": "search Amazon.sg"},
                ],
            )
            found = client.search("dynacore")
        self.assertEqual(resumed["result"]["data"]["resumed"], True)
        self.assertEqual(batch["how"], "pages")
        self.assertEqual(len(batch["pages"]), 2)
        self.assertEqual(batch["pages"][0]["ms"], 100)
        self.assertEqual(found["routes"], [])
        messages = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        log.unlink(missing_ok=True)
        tools = [message for message in messages if message.get("method") == "tools/call"]
        names = [message["params"]["name"] for message in tools]
        self.assertEqual(names[0], "unbrowse_do")
        self.assertEqual(names[-1], "unbrowse_search")
        do_calls = [message["params"]["arguments"] for message in tools if message["params"]["name"] == "unbrowse_do"]
        self.assertTrue(all(call["fields"] == ["*"] for call in do_calls))
        self.assertEqual(do_calls[1]["ask"], "ask-1")
        self.assertNotIn("goal", do_calls[1])
        self.assertEqual(len(do_calls[2]["pages"]), 2)
        raw = "\n".join(json.dumps(message) for message in messages)
        self.assertNotIn("Content-Length", raw)
        self.assertEqual(messages[0]["method"], "initialize")

    def test_unwrap_and_chunk(self) -> None:
        payload = unwrap_tool_result(
            {"content": [{"type": "text", "text": json.dumps({"how": "called", "result": {"ok": True}})}]}
        )
        self.assertEqual(payload["how"], "called")
        self.assertEqual([len(chunk) for chunk in chunk_pages([{"url": str(i)} for i in range(101)])], [100, 1])
        structured = unwrap_tool_result({"structuredContent": {"how": "pages", "pages": []}, "content": []})
        self.assertEqual(structured["how"], "pages")


if __name__ == "__main__":
    unittest.main()
