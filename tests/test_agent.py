"""Runs the challenge scenario through the agent loop with a scripted fake LLM.

Network tools are stubbed, so this test checks the orchestration (tool order,
argument passing, result feeding) without API keys.
"""

import json
from types import SimpleNamespace

import pytest

from devpulse import tools
from devpulse.agent import AgentConfig, DevPulseAgent
from devpulse.tools import TOOL_SCHEMAS, call_tool
from devpulse.tools.notes import NotesStore


def _tool_call(i, name, args):
    return SimpleNamespace(
        id=f"call_{i}",
        type="function",
        function=SimpleNamespace(name=name, arguments=json.dumps(args)),
    )


def _reply(content=None, tool_calls=None):
    msg = SimpleNamespace(content=content, tool_calls=tool_calls)
    return SimpleNamespace(choices=[SimpleNamespace(message=msg)])


class ScriptedLLM:
    """Plays back a fixed sequence of model turns and records what it was sent."""

    def __init__(self, turns):
        self.turns = list(turns)
        self.calls = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(json.loads(json.dumps(kwargs["messages"], default=str)))
        return self.turns.pop(0)


def test_all_six_tools_registered():
    names = {s["function"]["name"] for s in TOOL_SCHEMAS}
    assert names == {
        "tavily_search",
        "wikipedia_lookup",
        "calculator",
        "get_datetime",
        "notes_manager",
        "github_pulse",
    }


def test_call_tool_never_raises():
    assert "error" in call_tool("nope", "{}")
    assert "error" in call_tool("calculator", "not json")
    assert "error" in call_tool("calculator", {"wrong_arg": 1})


def test_challenge_scenario(tmp_path, monkeypatch):
    store = NotesStore(tmp_path / "notes.json")
    monkeypatch.setitem(
        tools.TOOL_FUNCTIONS,
        "tavily_search",
        lambda **kw: {"results": [{"title": "AI agents ship", "url": "https://example.com/a"}]},
    )
    monkeypatch.setitem(
        tools.TOOL_FUNCTIONS,
        "wikipedia_lookup",
        lambda **kw: {"title": "Intelligent agent", "summary": "An agent perceives and acts."},
    )
    monkeypatch.setitem(
        tools.TOOL_FUNCTIONS,
        "get_datetime",
        lambda **kw: {"date": "2026-12-21", "day_of_month": 21, "days_in_month": 31},
    )
    real_notes = tools.TOOL_FUNCTIONS["notes_manager"]
    monkeypatch.setitem(
        tools.TOOL_FUNCTIONS, "notes_manager", lambda **kw: real_notes(store=store, **kw)
    )

    llm = ScriptedLLM(
        [
            _reply(tool_calls=[_tool_call(1, "tavily_search", {"query": "AI agents news"})]),
            _reply(tool_calls=[_tool_call(2, "wikipedia_lookup", {"query": "Intelligent agent"})]),
            _reply(tool_calls=[_tool_call(3, "get_datetime", {"timezone": "Asia/Karachi"})]),
            _reply(tool_calls=[_tool_call(4, "calculator", {"expression": "31 - 21"})]),
            _reply(
                tool_calls=[
                    _tool_call(
                        5,
                        "notes_manager",
                        {"action": "save", "title": "AI digest", "content": "Agents ship. 10 days left."},
                    )
                ]
            ),
            _reply(content="Done: news, concept, 10 days left, note saved."),
        ]
    )
    trace = []
    agent = DevPulseAgent(
        AgentConfig(api_key="test", model="fake"),
        client=llm,
        on_tool_call=lambda name, args, result: trace.append((name, result)),
    )

    answer = agent.ask("run the challenge")

    assert answer.startswith("Done")
    assert [name for name, _ in trace] == [
        "tavily_search",
        "wikipedia_lookup",
        "get_datetime",
        "calculator",
        "notes_manager",
    ]
    assert dict(trace)["calculator"]["result"] == 10
    assert store.search("digest")["count"] == 1

    # The model saw the calculator's result in its history before answering.
    last_history = llm.calls[-1]
    tool_msgs = [m for m in last_history if m["role"] == "tool"]
    assert any('"result": 10' in m["content"] for m in tool_msgs)


def test_missing_key_is_a_clear_error(monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="LLM_API_KEY"):
        AgentConfig.from_env()
