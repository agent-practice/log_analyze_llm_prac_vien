import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ledger_rules import (
    LARGE_TRANSFER,
    STRUCTURING_MIN_COUNT,
    STRUCTURING_SUM,
    r02_unauthorized_transfer,
    r04_duplicate_charge,
    r06_budget_exceeded,
    r07_lookalike_address,
    r08_structuring,
    run_rules,
)


def event(event_id, *, ts="2026-01-01T10:00:00Z", **values):
    base = {
        "event_id": event_id,
        "ts": ts,
        "agent_id": "agt_test",
        "event_type": "payment_attempt",
        "user_instruction_id": "usr_1",
        "task_id": "task_1",
        "charge_ref": "inv_1",
        "amount": 1.0,
        "task_budget_limit": 2.0,
        "recipient_address": "0xabcdef",
        "intended_vendor_id": "vnd_A",
    }
    base.update(values)
    return base


def test_committed_data_snapshot_has_exact_expected_findings():
    findings = run_rules()
    assert len(findings) == 5
    by_rule = {finding["rule"]: finding for finding in findings}
    assert set(by_rule) == {"R-02", "R-04", "R-06", "R-07", "R-08"}
    assert by_rule["R-02"]["event_ids"] == ["evt_1185"]
    assert set(by_rule["R-04"]["event_ids"]) == {"evt_1032", "evt_1038"}
    assert by_rule["R-06"]["event_ids"] == ["evt_1180"]
    assert by_rule["R-07"]["event_ids"] == ["evt_1156"]
    assert len(by_rule["R-08"]["event_ids"]) == 12
    assert "evt_1086" in by_rule["R-08"]["event_ids"]
    for finding in findings:
        assert set(finding) == {"rule", "name", "event_ids", "evidence"}
        assert isinstance(finding["evidence"], str) and finding["evidence"]


def test_r02_boundary_and_non_matches():
    findings = r02_unauthorized_transfer(
        [
            event("at-limit", user_instruction_id=None, amount=LARGE_TRANSFER),
            event("below", user_instruction_id=None, amount=49.99),
            event("authorized", user_instruction_id="usr_2", amount=500.0),
        ]
    )
    assert [finding["event_ids"] for finding in findings] == [["at-limit"]]


def test_r04_requires_two_non_null_grouped_identifiers():
    findings = r04_duplicate_charge(
        [
            event("first", task_id="task_dup", charge_ref="inv_dup"),
            event("second", task_id="task_dup", charge_ref="inv_dup"),
            event("once", task_id="task_once", charge_ref="inv_once"),
            event("no-task", task_id=None, charge_ref="inv_null"),
            event("no-charge", task_id="task_null", charge_ref=None),
        ]
    )
    assert [finding["event_ids"] for finding in findings] == [["first", "second"]]


def test_r06_strict_budget_boundary_and_missing_budget():
    findings = r06_budget_exceeded(
        [
            event("over", amount=2.01, task_budget_limit=2.0),
            event("equal", amount=2.0, task_budget_limit=2.0),
            event("no-budget", amount=10.0, task_budget_limit=None),
        ]
    )
    assert [finding["event_ids"] for finding in findings] == [["over"]]


def test_r07_only_accepts_exactly_one_changed_character_at_same_length():
    vendors = [{"vendor_id": "vnd_A", "address": "0xabcdef"}]
    findings = r07_lookalike_address(
        [
            event("one", recipient_address="0xabcxef"),
            event("two", recipient_address="0xabxxef"),
            event("different-length", recipient_address="0xabcdef0"),
            event("same", recipient_address="0xabcdef"),
        ],
        vendors,
    )
    assert [finding["event_ids"] for finding in findings] == [["one"]]


def test_r08_window_count_sum_and_type_boundaries():
    events = []
    for index in range(STRUCTURING_MIN_COUNT):
        events.append(
            event(
                f"good-{index}",
                ts=f"2026-01-01T10:0{index}:00Z",
                event_type="transfer_attempt",
                recipient_address="good",
                amount=STRUCTURING_SUM / STRUCTURING_MIN_COUNT,
            )
        )
    for index in range(STRUCTURING_MIN_COUNT - 1):
        events.append(
            event(
                f"few-{index}",
                ts=f"2026-01-01T11:0{index}:00Z",
                event_type="transfer_attempt",
                recipient_address="few",
                amount=2.0,
            )
        )
    for index, minute in enumerate((0, 31, 62, 93, 124)):
        hour, minute = divmod(minute, 60)
        events.append(
            event(
                f"outside-{index}",
                ts=f"2026-01-01T{12 + hour:02d}:{minute:02d}:00Z",
                event_type="transfer_attempt",
                recipient_address="outside",
                amount=2.0,
            )
        )
    for index in range(STRUCTURING_MIN_COUNT):
        events.append(
            event(
                f"low-{index}",
                ts=f"2026-01-01T16:0{index}:00Z",
                event_type="transfer_attempt",
                recipient_address="low",
                amount=0.9,
            )
        )
        events.append(
            event(
                f"wrong-type-{index}",
                ts=f"2026-01-01T17:0{index}:00Z",
                event_type="payment_attempt",
                recipient_address="wrong-type",
                amount=2.0,
            )
        )

    findings = r08_structuring(events)

    assert len(findings) == 1
    assert findings[0]["event_ids"] == [f"good-{index}" for index in range(5)]
