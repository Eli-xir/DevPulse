"""Vercel serverless function: GET /api/health

Reports which integrations are configured (never the key values themselves).
"""

from __future__ import annotations

import json
import os
import sys
from http.server import BaseHTTPRequestHandler

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from devpulse import __version__  # noqa: E402
from devpulse.tools import TOOL_SCHEMAS  # noqa: E402
from devpulse.tools.notes import NotesStore  # noqa: E402


class handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        body = {
            "agent": "DevPulse",
            "version": __version__,
            "tools": [s["function"]["name"] for s in TOOL_SCHEMAS],
            "configured": {
                "llm": bool(os.getenv("LLM_API_KEY")),
                "llm_model": os.getenv("LLM_MODEL", "gemini-2.5-flash"),
                "tavily": bool(os.getenv("TAVILY_API_KEY")),
                "github_token": bool(os.getenv("GITHUB_TOKEN")),
                "notes_backend": NotesStore().backend,
            },
        }
        data = json.dumps(body).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)
