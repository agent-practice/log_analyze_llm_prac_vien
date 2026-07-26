import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core import MAX_TURNS, ROOT, _safe_path, agent_loop, execute_tool


class FakeClient:
    def __init__(self, responses):
        self.responses = responses
        self.calls = []

    def chat(self, *, model, messages, tools):
        self.calls.append({"model": model, "messages": messages, "tools": tools})
        index = len(self.calls) - 1
        return self.responses[min(index, len(self.responses) - 1)]


def response(content="", calls=None):
    return SimpleNamespace(
        message=SimpleNamespace(content=content, tool_calls=calls or [])
    )


def tool_call(name, arguments=None):
    return SimpleNamespace(
        function=SimpleNamespace(name=name, arguments=arguments or {})
    )


def run(client, contents, tools):
    return agent_loop(
        client,
        contents,
        system_prompt="You are helpful.",
        tool_declarations=[],
        tool_impls=tools,
        verbose=False,
    )


def test_tool_request_adds_history_and_returns_final_answer():
    client = FakeClient(
        [
            response(calls=[tool_call("double", {"number": 3})]),
            response("The result is 6."),
        ]
    )
    contents = [{"role": "user", "content": "Calculate this."}]

    answer = run(client, contents, {"double": lambda number: number * 2})

    assert answer == "The result is 6."
    assert len(client.calls) == 2
    assert contents[1]["role"] == "assistant"
    assert contents[1]["tool_calls"] == [
        {"function": {"name": "double", "arguments": {"number": 3}}}
    ]
    assert contents[2]["role"] == "tool"
    assert contents[2]["tool_name"] == "double"
    assert json.loads(contents[2]["content"]) == {"result": 6}
    assert contents[3] == {"role": "assistant", "content": "The result is 6."}
    assert client.calls[0]["messages"][0] == {
        "role": "system",
        "content": "You are helpful.",
    }


def test_tool_failures_are_recorded_and_do_not_stop_loop():
    def broken():
        raise RuntimeError("broken tool")

    assert execute_tool("missing", {}, {}) == {
        "error": "KeyError: 'missing'"
    }
    assert execute_tool("broken", {}, {"broken": broken}) == {
        "error": "RuntimeError: broken tool"
    }

    client = FakeClient(
        [
            response(calls=[tool_call("missing"), tool_call("broken")]),
            response("Recovered after checking the errors."),
        ]
    )
    contents = [{"role": "user", "content": "Try both."}]

    answer = run(client, contents, {"broken": broken})

    assert answer == "Recovered after checking the errors."
    assert len(client.calls) == 2
    outcomes = [
        json.loads(entry["content"])
        for entry in contents
        if entry["role"] == "tool"
    ]
    assert outcomes == [
        {"error": "KeyError: 'missing'"},
        {"error": "RuntimeError: broken tool"},
    ]


def test_tool_only_responses_stop_at_max_turns():
    client = FakeClient([response(calls=[tool_call("ping")])])
    contents = [{"role": "user", "content": "Keep going."}]

    answer = run(client, contents, {"ping": lambda: "pong"})

    assert "최대 턴" in answer
    assert "작업 미완" in answer
    assert len(client.calls) == MAX_TURNS == 15


def test_safe_path_rejects_traversal_and_accepts_relative_path():
    with pytest.raises(ValueError):
        _safe_path("../x")

    assert _safe_path("tests/example.txt") == ROOT / Path("tests/example.txt")
