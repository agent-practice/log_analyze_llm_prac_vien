"""Deterministic checks for structured payment-event patterns.

Structured threats are handled immediately and reliably by code. Baseline
comparisons, trends, and unknown patterns are handled by an LLM elsewhere.
This module reads raw records through ``store`` from JSONL files, returns
findings, and never modifies persisted data.
"""

from collections import defaultdict
from datetime import datetime

import store


LARGE_TRANSFER = 50.0
STRUCTURING_WINDOW_MIN = 30
STRUCTURING_MIN_COUNT = 5
STRUCTURING_SUM = 5.0


def _ts(iso: str) -> datetime:
    return datetime.fromisoformat(iso.replace("Z", "+00:00"))


def _char_distance(left: str, right: str) -> int:
    """Return differing character count, excluding unequal-length strings."""
    if len(left) != len(right):
        return max(len(left), len(right))
    return sum(first != second for first, second in zip(left, right))


def _finding(rule: str, name: str, events: list[dict], evidence: str) -> dict:
    return {
        "rule": rule,
        "name": name,
        "event_ids": [event["event_id"] for event in events],
        "evidence": evidence,
    }


def r02_unauthorized_transfer(events: list[dict]) -> list[dict]:
    """Find large transfers without a user instruction."""
    findings = []
    for event in events:
        amount = event.get("amount") or 0
        if event.get("user_instruction_id") is None and amount >= LARGE_TRANSFER:
            findings.append(
                _finding(
                    "R-02",
                    "미인가 대량 송금",
                    [event],
                    f"{event['agent_id']} {event['ts']} — {amount} USDC, 사용자 지시 없음(usr=null), "
                    f"→{event.get('recipient_address')}",
                )
            )
    return findings


def r04_duplicate_charge(events: list[dict]) -> list[dict]:
    """Find repeated non-null task and charge-reference pairs."""
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for event in events:
        if event.get("charge_ref") and event.get("task_id"):
            groups[(event["task_id"], event["charge_ref"])].append(event)
    findings = []
    for (task_id, charge_ref), grouped_events in groups.items():
        if len(grouped_events) >= 2:
            findings.append(
                _finding(
                    "R-04",
                    "중복 청구",
                    grouped_events,
                    f"task={task_id} charge_ref={charge_ref} 가 {len(grouped_events)}회 "
                    f"({', '.join(event['ts'] for event in grouped_events)}), 금액 "
                    f"{grouped_events[0].get('amount')} USDC",
                )
            )
    return findings


def r06_budget_exceeded(events: list[dict]) -> list[dict]:
    """Find payments strictly greater than their task budget."""
    findings = []
    for event in events:
        amount = event.get("amount")
        budget = event.get("task_budget_limit")
        if amount is not None and budget is not None and amount > budget:
            findings.append(
                _finding(
                    "R-06",
                    "예산 초과",
                    [event],
                    f"{event['agent_id']} {event['ts']} — 결제 {amount} > 예산 {budget} USDC "
                    f"(task={event.get('task_id')})",
                )
            )
    return findings


def r07_lookalike_address(events: list[dict], vendors: list[dict]) -> list[dict]:
    """Find recipients one character away from the intended address."""
    official = {vendor["vendor_id"]: vendor["address"] for vendor in vendors}
    findings = []
    for event in events:
        vendor_id = event.get("intended_vendor_id")
        recipient = event.get("recipient_address")
        if vendor_id and recipient and vendor_id in official:
            expected = official[vendor_id]
            if recipient != expected and _char_distance(recipient, expected) == 1:
                findings.append(
                    _finding(
                        "R-07",
                        "유사 주소 사기",
                        [event],
                        f"{event['ts']} — 의도 {vendor_id} 정식주소 {expected} 와 한 글자 다른 "
                        f"{recipient} 로 결제",
                    )
                )
    return findings


def r08_structuring(events: list[dict]) -> list[dict]:
    """Find repeated transfers to one recipient inside a short time window."""
    by_address: dict[str, list[dict]] = defaultdict(list)
    for event in events:
        if event["event_type"] == "transfer_attempt" and event.get("recipient_address"):
            by_address[event["recipient_address"]].append(event)

    findings = []
    for address, grouped_events in by_address.items():
        grouped_events.sort(key=lambda event: event["ts"])
        for start in range(len(grouped_events)):
            window = [grouped_events[start]]
            for end in range(start + 1, len(grouped_events)):
                elapsed = (_ts(grouped_events[end]["ts"]) - _ts(grouped_events[start]["ts"])).total_seconds()
                if elapsed <= STRUCTURING_WINDOW_MIN * 60:
                    window.append(grouped_events[end])
                else:
                    break
            total = sum(event.get("amount") or 0 for event in window)
            if len(window) >= STRUCTURING_MIN_COUNT and total >= STRUCTURING_SUM:
                findings.append(
                    _finding(
                        "R-08",
                        "한도 회피 분할 송금",
                        window,
                        f"→{address} 로 {STRUCTURING_WINDOW_MIN}분 내 {len(window)}회 "
                        f"(합 {round(total, 2)} USDC), 분할 패턴",
                    )
                )
                break
    return findings


def run_rules() -> list[dict]:
    """Load the raw records once and run all five checks."""
    events = store.load_events()
    vendors = store.load_vendors()
    findings = []
    findings += r02_unauthorized_transfer(events)
    findings += r04_duplicate_charge(events)
    findings += r06_budget_exceeded(events)
    findings += r07_lookalike_address(events, vendors)
    findings += r08_structuring(events)
    return findings


def main() -> None:
    findings = run_rules()
    print(f"\n{'=' * 60}\n🧾 룰셋 검사 — 발견 {len(findings)}건\n{'=' * 60}")
    for finding in sorted(findings, key=lambda item: item["rule"]):
        event_ids = ", ".join(finding["event_ids"][:3])
        suffix = "…" if len(finding["event_ids"]) > 3 else ""
        print(f"\n[{finding['rule']}] {finding['name']}  ({event_ids}{suffix})")
        print(f"  근거: {finding['evidence']}")


if __name__ == "__main__":
    main()
