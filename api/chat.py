"""Vercel serverless function: POST /api/chat

Request:  {"message": "...", "history": [{"role": "user"|"assistant", "content": "..."}]}
Response: {"reply": "...", "tools": [{"name": ..., "args": {...}, "ok": true}]}
"""

from __future__ import annotations

import json
import os
import sys
from http.server import BaseHTTPRequestHandler

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from devpulse.agent import AgentConfig, DevPulseAgent  # noqa: E402

MAX_BODY = 200_000
MAX_MESSAGE = 4_000


def _handle(payload: dict) -> tuple[int, dict]:
    message = (payload.get("message") or "").strip()
    if not message:
        return 400, {"error": "Message is empty."}
    if len(message) > MAX_MESSAGE:
        return 400, {"error": f"Message too long (max {MAX_MESSAGE} characters)."}

    try:
        config = AgentConfig.from_env()
    except RuntimeError as exc:
        return 500, {"error": f"Server not configured: {exc}"}

    trace: list[dict] = []
    agent = DevPulseAgent(
        config,
        on_tool_call=lambda name, args, result: trace.append(
            {"name": name, "args": args, "ok": not (isinstance(result, dict) and "error" in result)}
        ),
    )
    history = payload.get("history")
    agent.load_history(history if isinstance(history, list) else [])

    try:
        reply = agent.ask(message)
    except Exception as exc:  # LLM provider errors (auth, quota, network)
        return 502, {"error": f"LLM request failed: {exc}", "tools": trace}
    return 200, {"reply": reply, "tools": trace}


class handler(BaseHTTPRequestHandler):
    def _send(self, status: int, body: dict) -> None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > MAX_BODY:
            self._send(400, {"error": "Invalid request body."})
            return
        try:
            payload = json.loads(self.rfile.read(length))
        except json.JSONDecodeError:
            self._send(400, {"error": "Body must be JSON."})
            return
        if not isinstance(payload, dict):
            self._send(400, {"error": "Body must be a JSON object."})
            return
        status, body = _handle(payload)
        self._send(status, body)

    def do_GET(self) -> None:  # noqa: N802
        self._send(405, {"error": "Use POST with {\"message\": \"...\"}."})
