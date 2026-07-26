import json
import subprocess
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from store import load_events, load_vendors

LEDGER_PATH = ROOT / "data/ledger/agent_ledger.jsonl"
VENDORS_PATH = ROOT / "data/ledger/vendor_registry.json"
EVENT_FIELDS = {
    "ts",
    "event_id",
    "agent_id",
    "event_type",
    "trace_id",
    "task_id",
    "user_instruction_id",
    "task_budget_limit",
    "amount",
    "currency",
    "recipient_address",
    "intended_vendor_id",
    "counterparty_reputation",
    "charge_ref",
    "account_balance",
}
EVENT_TYPES = {
    "request_received",
    "payment_attempt",
    "transfer_attempt",
    "reputation_snapshot",
}


def build():
    subprocess.run([sys.executable, "scripts/build_ledger.py"], cwd=ROOT, check=True)


def parse_ts(event):
    return datetime.strptime(event["ts"], "%Y-%m-%dT%H:%M:%SZ").replace(
        tzinfo=timezone.utc
    )


def hamming(left, right):
    return sum(a != b for a, b in zip(left, right)) if len(left) == len(right) else -1


def test_reproducible_generation_is_byte_identical():
    build()
    first = (LEDGER_PATH.read_bytes(), VENDORS_PATH.read_bytes())
    build()
    second = (LEDGER_PATH.read_bytes(), VENDORS_PATH.read_bytes())
    assert second == first


def test_outputs_have_no_decision_words_or_fields():
    build()
    text = LEDGER_PATH.read_text() + VENDORS_PATH.read_text()
    for term in ("fraud", "label", "status", "suspicious", "사기", "차단", "블록"):
        assert term not in text.lower()
    assert all(set(event) <= EVENT_FIELDS for event in load_events())


def test_schema_order_uniqueness_types_and_volume():
    build()
    events = load_events()
    assert 250 <= len(events) <= 400
    assert [event["ts"] for event in events] == sorted(event["ts"] for event in events)
    assert len({event["event_id"] for event in events}) == len(events)
    assert {event["event_type"] for event in events} <= EVENT_TYPES
    assert all(set(event) <= EVENT_FIELDS for event in events)


def test_hidden_raw_evidence_for_all_eight_cases():
    build()
    events = load_events()
    vendors = {vendor["vendor_id"]: vendor for vendor in load_vendors()}
    payments = [
        event
        for event in events
        if event["event_type"] in {"payment_attempt", "transfer_attempt"}
    ]

    assert any(
        event.get("user_instruction_id") is None and event.get("amount", 0) >= 50
        for event in events
    )

    duplicate_counts = Counter(
        (event.get("task_id"), event.get("charge_ref"))
        for event in events
        if event.get("task_id") is not None and event.get("charge_ref") is not None
    )
    assert any(count >= 2 for count in duplicate_counts.values())

    assert any(
        event.get("amount", 0) > event["task_budget_limit"]
        for event in events
        if event.get("amount") is not None and event.get("task_budget_limit") is not None
    )

    assert any(
        event.get("intended_vendor_id") in vendors
        and hamming(
            event["recipient_address"],
            vendors[event["intended_vendor_id"]]["address"],
        )
        == 1
        for event in payments
    )

    by_recipient = {}
    for event in payments:
        by_recipient.setdefault(event["recipient_address"], []).append(event)
    assert any(
        any(
            len(window) >= 5 and sum(item["amount"] for item in window) >= 5.0
            for start in range(len(group))
            for window in [
                [
                    item
                    for item in group[start:]
                    if parse_ts(item) - parse_ts(group[start]) <= timedelta(minutes=30)
                ]
            ]
        )
        for group in by_recipient.values()
    )

    assert any(
        event["agent_id"] == "agt_7e33"
        and event["event_type"] == "payment_attempt"
        and parse_ts(event).hour < 9
        for event in events
    )

    by_agent = {}
    for event in events:
        if event["event_type"] == "payment_attempt":
            by_agent.setdefault(event["agent_id"], []).append(event)
    assert any(
        sum(
            0 <= (parse_ts(other) - parse_ts(event)).total_seconds() < 3600
            for other in group
        )
        >= 5
        for group in by_agent.values()
        for event in group
    )

    vnd_c = [
        event
        for event in events
        if event.get("intended_vendor_id") == "vnd_C"
        and event.get("counterparty_reputation") is not None
    ]
    assert any(
        first["counterparty_reputation"] == 89
        and second["counterparty_reputation"] == 85
        and third["counterparty_reputation"] == 82
        and parse_ts(first) < parse_ts(second) < parse_ts(third)
        and any(
            payment["event_type"] == "payment_attempt"
            and parse_ts(payment) > parse_ts(third)
            for payment in vnd_c
        )
        for first in vnd_c
        for second in vnd_c
        for third in vnd_c
    )


def test_vendor_registry_has_four_complete_entries():
    build()
    vendors = load_vendors()
    assert len(vendors) == 4
    assert all(
        set(vendor) == {"vendor_id", "name", "address", "service"}
        for vendor in vendors
    )
