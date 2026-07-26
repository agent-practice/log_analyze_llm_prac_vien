"""Unit tests for the integrated rule-and-LLM audit runner."""

import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import ledger_agent
import ledger_rules


class FakeClient:
    def __init__(self, script, call_order=None):
        self.script = script
        self.calls = []
        self.call_order = call_order

    def chat(self, *, model, messages, tools):
        self.calls.append({"model": model, "messages": messages, "tools": tools})
        if self.call_order is not None:
            self.call_order.append("llm")
        item = self.script[len(self.calls) - 1]
        if isinstance(item, Exception):
            raise item
        return item


def response(content):
    return SimpleNamespace(message=SimpleNamespace(content=content, tool_calls=[]))


def test_run_audit_isolates_failed_pass_and_preserves_other_results(monkeypatch, capsys):
    client = FakeClient(
        [
            response("temporal normal result"),
            RuntimeError("planned pass failure"),
            response("novel normal result"),
        ]
    )
    monkeypatch.setattr(ledger_agent, "make_client", lambda backend: client)

    ledger_agent.run_audit()

    output = capsys.readouterr().out
    for rule in ("R-02", "R-04", "R-06", "R-07", "R-08"):
        assert rule in output
    assert "temporal_pattern" in output
    assert "temporal normal result" in output
    assert "reputation_trend" in output
    assert "⚠️ 패스 실패(RuntimeError): planned pass failure" in output
    assert "이 관점만 건너뜀, 재실행 권장" in output
    assert "novel_residual" in output
    assert "novel normal result" in output
    assert "🔎 통합 감사 보고" in output
    assert "합성 로그 기반 학습용 분석" in output
    assert len(client.calls) == 3


def test_run_rules_precedes_the_first_llm_call(monkeypatch):
    order = []
    original_run_rules = ledger_rules.run_rules

    def recorded_run_rules():
        order.append("rules")
        return original_run_rules()

    client = FakeClient(
        [response("first"), response("second"), response("third")], call_order=order
    )
    monkeypatch.setattr(ledger_rules, "run_rules", recorded_run_rules)
    monkeypatch.setattr(ledger_agent, "make_client", lambda backend: client)

    ledger_agent.run_audit()

    assert order[0] == "rules"
    assert order.index("rules") < order.index("llm")


def test_passes_use_independent_prompts_in_declared_lens_order(monkeypatch):
    client = FakeClient([response("first"), response("second"), response("third")])
    monkeypatch.setattr(ledger_agent, "make_client", lambda backend: client)

    ledger_agent.run_audit()

    lenses = ["temporal_pattern", "reputation_trend", "novel_residual"]
    assert list(ledger_agent.LENS_QUERIES) == lenses
    assert len(client.calls) == 3
    for lens, call in zip(lenses, client.calls):
        assert call["messages"][0] == {
            "role": "system",
            "content": ledger_agent.AUDIT_PASS_PROMPT,
        }
        user_prompt = call["messages"][1]["content"]
        assert "감사 관점(이것만 본다)" in user_prompt
        assert f"id: {lens}" in user_prompt
        assert ledger_agent.LENS_QUERIES[lens] in user_prompt


def test_audit_pass_prompt_file_keeps_header_out_of_loaded_prompt():
    prompt_path = Path(__file__).resolve().parents[1] / "prompts" / "audit_pass.md"
    file_text = prompt_path.read_text(encoding="utf-8")

    assert file_text.splitlines()[0].startswith("# ")
    for phrase in ("질문·조건 요청", "event_id", "발견: 0건 (이상 없음)", "발견: N건"):
        assert phrase in ledger_agent.AUDIT_PASS_PROMPT
    assert not ledger_agent.AUDIT_PASS_PROMPT.startswith("#")
