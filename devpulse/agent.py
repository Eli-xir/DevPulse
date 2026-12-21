"""DevPulse agent: an LLM tool-calling loop over the six DevPulse tools.

Works with any OpenAI-compatible chat API (Google Gemini, Groq, OpenAI, OpenRouter,
Ollama...). The model decides which tools to call; the loop executes them and feeds
results back until the model produces a final answer.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Callable

from openai import OpenAI

from .tools import TOOL_SCHEMAS, call_tool

MAX_TOOL_ROUNDS = 10

SYSTEM_PROMPT = """You are DevPulse, an AI assistant for software developers.
Your field is software development, AI/ML and developer tooling.

You have these tools and you MUST use them instead of guessing:
- tavily_search: latest news and real-time information (always cite source URLs)
- wikipedia_lookup: background knowledge on a concept
- calculator: ALL arithmetic, however simple; never do math in your head
- get_datetime: current date, time and weekday in any time zone
- notes_manager: save, list, search and delete the user's notes
- github_pulse: GitHub repo stats, latest releases and trending repos

Rules:
1. For multi-part requests, complete every part, calling tools in a sensible order.
2. For "days left in the month", call get_datetime first, then pass
   days_in_month - day_of_month to the calculator.
3. When saving a summary, save the actual content you produced (with source URLs),
   not a placeholder, and confirm the saved note's id.
4. If a tool returns an error, say so plainly and continue with the other parts.
5. Keep answers concise and well structured. End with a "Sources" list when you used
   web or Wikipedia results.
The user's default time zone is {timezone}."""


@dataclass
class AgentConfig:
    api_key: str
    model: str
    base_url: str | None = None
    timezone: str = "UTC"

    @classmethod
    def from_env(cls) -> "AgentConfig":
        api_key = os.getenv("LLM_API_KEY")
        if not api_key:
            raise RuntimeError("LLM_API_KEY is not set. Copy .env.example to .env and fill it in.")
        return cls(
            api_key=api_key,
            model=os.getenv("LLM_MODEL", "gemini-2.5-flash"),
            base_url=os.getenv(
                "LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/"
            ),
            timezone=os.getenv("DEVPULSE_TIMEZONE", "UTC"),
        )


@dataclass
class DevPulseAgent:
    config: AgentConfig
    client: object | None = None
    on_tool_call: Callable[[str, dict, dict], None] | None = None
    messages: list[dict] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.client is None:
            self.client = OpenAI(api_key=self.config.api_key, base_url=self.config.base_url)
        self.reset()

    def reset(self) -> None:
        """Start a new conversation."""
        self.messages = [
            {"role": "system", "content": SYSTEM_PROMPT.format(timezone=self.config.timezone)}
        ]

    def load_history(self, history: list[dict], max_turns: int = 20) -> None:
        """Restore a prior chat (user/assistant text only) for stateless servers."""
        self.reset()
        for item in history[-max_turns:]:
            role, content = item.get("role"), item.get("content")
            if role in ("user", "assistant") and isinstance(content, str) and content.strip():
                self.messages.append({"role": role, "content": content[:8000]})

    def ask(self, user_message: str) -> str:
        """Send a message and run tools until the model gives a final answer."""
        self.messages.append({"role": "user", "content": user_message})

        for _ in range(MAX_TOOL_ROUNDS):
            response = self.client.chat.completions.create(
                model=self.config.model,
                messages=self.messages,
                tools=TOOL_SCHEMAS,
                tool_choice="auto",
            )
            message = response.choices[0].message
            tool_calls = message.tool_calls or []

            assistant_entry = _assistant_entry(message, tool_calls)
            self.messages.append(assistant_entry)

            if not tool_calls:
                return message.content or ""

            self._run_tools(tool_calls)

        return "I stopped after too many tool calls without reaching an answer. Please try a narrower request."

    def _run_tools(self, tool_calls) -> None:
        for tc in tool_calls:
            result = call_tool(tc.function.name, tc.function.arguments)
            if self.on_tool_call:
                try:
                    args = json.loads(tc.function.arguments or "{}")
                except json.JSONDecodeError:
                    args = {"raw": tc.function.arguments}
                self.on_tool_call(tc.function.name, args, result)
            self.messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps(result, ensure_ascii=False, default=str),
                }
            )


def _assistant_entry(message, tool_calls) -> dict:
    """Turn the model's reply into a history entry.

    Uses the SDK's own serialisation when available so provider-specific fields
    (e.g. Gemini's thought signatures on tool calls) survive the round trip.
    """
    if hasattr(message, "model_dump"):
        entry = message.model_dump(exclude_none=True)
        entry["role"] = "assistant"
        entry.setdefault("content", "")
        if entry["content"] is None:
            entry["content"] = ""
        for key in ("refusal", "audio", "function_call", "annotations"):
            entry.pop(key, None)
        return entry

    entry: dict = {"role": "assistant", "content": message.content or ""}
    if tool_calls:
        entry["tool_calls"] = [
            {
                "id": tc.id,
                "type": "function",
                "function": {"name": tc.function.name, "arguments": tc.function.arguments},
            }
            for tc in tool_calls
        ]
    return entry
