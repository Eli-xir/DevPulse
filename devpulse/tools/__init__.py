"""Tool registry. Each tool module exposes SCHEMA (OpenAI function format) and run()."""

from __future__ import annotations

import json
from typing import Any, Callable

from . import calculator, datetime_tool, github_pulse, notes, tavily_search, wikipedia

_MODULES = [tavily_search, wikipedia, calculator, datetime_tool, notes, github_pulse]

TOOL_SCHEMAS: list[dict] = [m.SCHEMA for m in _MODULES]
TOOL_FUNCTIONS: dict[str, Callable[..., dict]] = {
    m.SCHEMA["function"]["name"]: m.run for m in _MODULES
}


def call_tool(name: str, arguments: str | dict | None) -> dict[str, Any]:
    """Run a tool by name with JSON (or dict) arguments. Never raises."""
    fn = TOOL_FUNCTIONS.get(name)
    if fn is None:
        return {"error": f"Unknown tool '{name}'"}
    try:
        args = json.loads(arguments) if isinstance(arguments, str) else (arguments or {})
    except json.JSONDecodeError:
        return {"error": f"Arguments for '{name}' were not valid JSON"}
    if not isinstance(args, dict):
        return {"error": f"Arguments for '{name}' must be a JSON object"}
    try:
        return fn(**args)
    except TypeError as exc:
        return {"error": f"Bad arguments for '{name}': {exc}"}
    except Exception as exc:  # a tool failure must not crash the agent
        return {"error": f"{name} failed: {exc}"}
