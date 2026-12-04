#!/usr/bin/env python3
"""Line-delimited JSON-RPC stand-in for `unb mcp`.

Logs every inbound message as one JSON line to the path in argv[1].
Speaks the stdio shape from unb.rs (`fn mcp`): one JSON object per line, no
Content-Length framing. A notification gets no reply.
"""

from __future__ import annotations

import json
import sys

LOG = sys.argv[1] if len(sys.argv) > 1 else ""


def log(message: dict) -> None:
    if not LOG:
        return
    with open(LOG, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(message) + "\n")


def reply(mid: object, result: dict) -> None:
    sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": mid, "result": result}) + "\n")
    sys.stdout.flush()


def tool(payload: dict) -> dict:
    return {"content": [{"type": "text", "text": json.dumps(payload)}], "isError": False}


def main() -> None:
    for line in sys.stdin:
        text = line.strip()
        if not text:
            continue
        try:
            message = json.loads(text)
        except json.JSONDecodeError:
            reply(None, {})
            continue
        log(message)
        method = message.get("method")
        mid = message.get("id", None)
        if method == "initialize":
            reply(
                mid,
                {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "fake-unbrowse", "version": "0"},
                },
            )
            continue
        if mid is None:
            continue
        if method != "tools/call":
            reply(mid, {})
            continue
        params = message.get("params") or {}
        name = params.get("name")
        args = params.get("arguments") or {}
        if name == "unbrowse_search":
            reply(mid, tool({"routes": [], "checked": False}))
            continue
        if name != "unbrowse_do":
            reply(mid, {"content": [{"type": "text", "text": "unknown tool"}], "isError": True})
            continue
        if not args.get("fields"):
            reply(mid, {"content": [{"type": "text", "text": "missing fields"}], "isError": True})
            continue
        if args.get("ask"):
            reply(mid, tool({"how": "called", "result": {"ok": True, "data": {"resumed": True}, "ms": 5}}))
            continue
        url = str(args.get("url") or "")
        if "slow.example" in url:
            reply(
                mid,
                tool(
                    {
                        "how": "working",
                        "ask": "ask-1",
                        "phase": "learning",
                        "outcome": "still_working",
                        "outcome_from": "fake",
                        "next": {},
                    }
                ),
            )
            continue
        pages = args.get("pages")
        if isinstance(pages, list):
            answers = []
            for index, page in enumerate(pages):
                page_url = page["url"] if isinstance(page, dict) else page
                answers.append(
                    {
                        "url": page_url,
                        "how": "called",
                        "ms": 100 + index,
                        "ok": True,
                        "data": {"echo": page_url},
                        "error": None,
                    }
                )
            reply(
                mid,
                tool(
                    {
                        "how": "pages",
                        "ms": 100 + len(pages),
                        "count": {"called": len(pages)},
                        "pages": answers,
                        "fields": {},
                    }
                ),
            )
            continue
        reply(mid, tool({"how": "learned", "result": {"ok": True, "data": {"url": url, "text": "list"}, "ms": 40}}))


if __name__ == "__main__":
    main()
