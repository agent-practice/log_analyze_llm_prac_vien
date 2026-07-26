"""Direct unit tests for ledger-agent domain tools; no model client is needed."""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import ledger_agent
import store


def _event_lines(output: str) -> list[str]:
    return [line for line in output.splitlines() if line.startswith("2026-")]


def test_overview_includes_period_totals_types_and_agent_hour_histograms():
    output = ledger_agent.ledger_overview()

    assert "2026-07-12" in output
    assert "2026-07-14" in output
    assert "총 275건" in output
    for event_type in {
        "payment_attempt",
        "request_received",
        "transfer_attempt",
        "reputation_snapshot",
    }:
        assert event_type in output
    histogram_header = "에이전트×시간대 결제·송금 건수 (hour:건수):\n"
    _, separator, histogram = output.partition(histogram_header)
    assert separator
    histogram_lines = histogram.splitlines()
    for agent_id in {"agt_7e33", "agt_4c70", "agt_0d3f"}:
        assert any(
            re.fullmatch(
                rf"\s*{re.escape(agent_id)} → \d{{2}}:\d+(?: \d{{2}}:\d+)*",
                line,
            )
            for line in histogram_lines
        )


def test_query_events_limits_rows_combines_filters_and_handles_no_matches():
    unrestricted = ledger_agent.query_events()
    unrestricted_rows = _event_lines(unrestricted)
    assert len(unrestricted_rows) == ledger_agent.MAX_ROWS == 100
    assert "175건 생략 (총 275건)" in unrestricted

    duplicate = ledger_agent.query_events(charge_ref="inv_639")
    duplicate_rows = _event_lines(duplicate)
    assert len(duplicate_rows) == 2
    assert all("inv_639" in row for row in duplicate_rows)

    event = next(
        item
        for item in store.load_events()
        if item["event_type"] == "payment_attempt" and item.get("amount") is not None
    )
    agent_type_rows = _event_lines(
        ledger_agent.query_events(
            agent_id=event["agent_id"], event_type=event["event_type"]
        )
    )
    assert agent_type_rows
    assert all(event["agent_id"] in row and event["event_type"] in row for row in agent_type_rows)

    strict_event = max(
        (item for item in store.load_events() if item.get("amount") is not None),
        key=lambda item: float(item["amount"]),
    )
    min_amount = float(strict_event["amount"])
    min_amount_rows = _event_lines(ledger_agent.query_events(min_amount=min_amount))
    assert min_amount_rows
    assert all(float(row.split(" | ")[4].split()[0]) >= min_amount for row in min_amount_rows)
    assert len(min_amount_rows) < len(unrestricted_rows)

    date = strict_event["ts"][:10]
    date_rows = _event_lines(ledger_agent.query_events(date=date))
    assert date_rows
    assert all(row.startswith(date) for row in date_rows)
    assert len(date_rows) < len(unrestricted_rows)

    recipient_address = strict_event["recipient_address"]
    recipient_rows = _event_lines(
        ledger_agent.query_events(recipient_address=recipient_address)
    )
    assert recipient_rows
    assert all(row.split(" | ")[5] == f"→{recipient_address}" for row in recipient_rows)
    assert len(recipient_rows) < len(unrestricted_rows)
    assert ledger_agent.query_events(charge_ref="missing-ref") == "(조건에 맞는 이벤트 없음)"


def test_count_by_fields_are_descending_and_support_event_type_override():
    for field in {
        "charge_ref",
        "recipient_address",
        "task_id",
        "agent_id",
        "hour",
        "date",
    }:
        output = ledger_agent.count_by(field)
        assert output
        counts = []
        for line in output.splitlines():
            match = re.fullmatch(r"(\d+)회 \| .+", line)
            assert match, line
            counts.append(int(match.group(1)))
        assert counts == sorted(counts, reverse=True)

    assert ledger_agent.count_by("charge_ref").splitlines()[0] == "2회 | inv_639"
    reputation = ledger_agent.count_by("agent_id", event_type="reputation_snapshot")
    expected = sum(
        event["event_type"] == "reputation_snapshot" for event in store.load_events()
    )
    assert sum(int(line.split("회 | ")[0]) for line in reputation.splitlines()) == expected


def test_vendor_registry_returns_four_complete_rows():
    output = ledger_agent.get_vendor_registry()
    lines = output.splitlines()

    assert len(lines) == 4
    for vendor, line in zip(store.load_vendors(), lines):
        assert vendor["vendor_id"] in line
        assert vendor["address"] in line


def test_audit_principles_support_summary_detail_and_unknown_id():
    summary = ledger_agent.get_audit_principles()
    assert len(summary.splitlines()) == 3
    for principle_id in {
        "temporal_pattern",
        "reputation_trend",
        "novel_residual",
    }:
        assert principle_id in summary

    detail = ledger_agent.get_audit_principles("temporal_pattern")
    assert "name:" in detail
    assert "criteria:" in detail
    assert "caution:" in detail
    assert "알 수 없는" in ledger_agent.get_audit_principles("not-a-principle")


def test_tool_declarations_match_implementations_one_to_one():
    declaration_names = {
        declaration["function"]["name"]
        for declaration in ledger_agent.TOOL_DECLARATIONS
    }

    assert len(ledger_agent.TOOL_IMPLS) == 5
    assert len(ledger_agent.TOOL_DECLARATIONS) == 5
    assert declaration_names == set(ledger_agent.TOOL_IMPLS)
