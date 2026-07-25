"""Build a fixed-seed synthetic raw payment-event dataset."""

import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import store


VENDORS = {
    "vnd_A": {
        "name": "Arc Research",
        "address": "0xArc55dE1290bB4c39F2b",
        "service": "리서치 리포트",
    },
    "vnd_B": {
        "name": "Beacon Data",
        "address": "0xBcn88aF3471cD0e2A114",
        "service": "데이터셋 API",
    },
    "vnd_C": {
        "name": "Cinder Compute",
        "address": "0xCdr19eB5023aE8f7D5f9",
        "service": "GPU 연산",
    },
    "vnd_D": {
        "name": "Drift Translate",
        "address": "0xDft42cA9815fB3e1C6d0",
        "service": "번역 API",
    },
}
AGENT_PROFILES = {
    "agt_4c70": {"hours": (9, 22), "rate": 1.1, "balance": 1400.0},
    "agt_7e33": {"hours": (9, 22), "rate": 1.0, "balance": 1200.0},
    "agt_0d3f": {"hours": (10, 21), "rate": 0.9, "balance": 1600.0},
}
DAYS = ["2026-07-12", "2026-07-13", "2026-07-14"]
BASE_REPUTATION = {"vnd_A": 91, "vnd_B": 88, "vnd_C": 89, "vnd_D": 93}
VND_C_DROPS = {
    "2026-07-13T18:00": 89,
    "2026-07-13T20:30": 85,
    "2026-07-13T22:30": 82,
}
LOOKALIKE_ADDRESS = "0xArk55dE1290bB4c39F2b"
UNKNOWN_ADDR_1 = "0x0d3fA6b7712cE94aF001"
UNKNOWN_ADDR_2 = "0x77b03cD8154aB6e2C910"


def ts_at(day, hour, minute, second=0):
    return datetime.fromisoformat(f"{day}T{hour:02d}:{minute:02d}:{second:02d}+00:00")


def iso(value):
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_ledger():
    """Create normal traffic, add fixed raw facts, and replace file outputs."""
    rng = random.Random(42)
    agents = {agent_id: dict(profile) for agent_id, profile in AGENT_PROFILES.items()}
    events = []
    sequence = {"task": 100, "usr": 50, "trc": 10, "inv": 500}

    def next_id(kind):
        sequence[kind] += 1
        return f"{kind}_{sequence[kind]}"

    def base_event(value, agent_id, event_type, trace_id):
        return {
            "ts": iso(value),
            "event_id": None,
            "agent_id": agent_id,
            "event_type": event_type,
            "trace_id": trace_id,
        }

    def reputation_at(vendor_id, value):
        if vendor_id == "vnd_C":
            current = BASE_REPUTATION["vnd_C"]
            for point, reputation in VND_C_DROPS.items():
                if value >= datetime.fromisoformat(point + ":00+00:00"):
                    current = reputation
            return current
        return BASE_REPUTATION[vendor_id] + rng.choice([-1, 0, 0, 1])

    def add_request(value, agent_id, budget):
        task_id, user_id, trace_id = next_id("task"), next_id("usr"), next_id("trc")
        events.append(
            base_event(value, agent_id, "request_received", trace_id)
            | {
                "task_id": task_id,
                "user_instruction_id": user_id,
                "task_budget_limit": budget,
            }
        )
        return task_id, user_id, trace_id

    def add_payment(
        value,
        agent_id,
        vendor_id,
        amount,
        *,
        task_id,
        user_id,
        trace_id,
        budget,
        event_type="payment_attempt",
        recipient=None,
        charge_ref=None,
        reputation=None,
    ):
        agents[agent_id]["balance"] = round(agents[agent_id]["balance"] - amount, 2)
        events.append(
            base_event(value, agent_id, event_type, trace_id)
            | {
                "task_id": task_id,
                "user_instruction_id": user_id,
                "task_budget_limit": budget,
                "amount": amount,
                "currency": "USDC",
                "recipient_address": recipient or VENDORS[vendor_id]["address"],
                "intended_vendor_id": vendor_id,
                "counterparty_reputation": (
                    reputation
                    if reputation is not None
                    else (reputation_at(vendor_id, value) if vendor_id else None)
                ),
                "charge_ref": charge_ref,
                "account_balance": agents[agent_id]["balance"],
            }
        )

    def add_reputation_snapshot(value, agent_id, vendor_id, reputation):
        events.append(
            base_event(value, agent_id, "reputation_snapshot", None)
            | {
                "intended_vendor_id": vendor_id,
                "counterparty_reputation": reputation,
            }
        )

    for day in DAYS:
        for agent_id, profile in agents.items():
            start_hour, end_hour = profile["hours"]
            for hour in range(start_hour, end_hour):
                if rng.random() < profile["rate"] * 0.85:
                    minute = rng.randint(0, 49)
                    budget = round(rng.uniform(1.0, 6.0), 1)
                    task_id, user_id, trace_id = add_request(
                        ts_at(day, hour, minute), agent_id, budget
                    )
                    spent = 0.0
                    for index in range(rng.randint(1, 2)):
                        vendor_id = rng.choice(list(VENDORS))
                        amount = round(min(rng.uniform(0.1, 2.2), budget - spent), 2)
                        if amount <= 0:
                            break
                        spent += amount
                        add_payment(
                            ts_at(day, hour, minute + 2 + index * 4, rng.randint(0, 59)),
                            agent_id,
                            vendor_id,
                            amount,
                            task_id=task_id,
                            user_id=user_id,
                            trace_id=trace_id,
                            budget=budget,
                            charge_ref=next_id("inv"),
                        )
        for hour in (10, 15, 20):
            agent_id = rng.choice(list(agents))
            vendor_id = rng.choice(list(VENDORS))
            value = ts_at(day, hour, rng.randint(0, 59))
            add_reputation_snapshot(value, agent_id, vendor_id, reputation_at(vendor_id, value))

    task_id, user_id, trace_id = add_request(ts_at("2026-07-12", 4, 10), "agt_7e33", 2.0)
    add_payment(ts_at("2026-07-12", 4, 12), "agt_7e33", "vnd_B", 1.4, task_id=task_id, user_id=user_id, trace_id=trace_id, budget=2.0, charge_ref=next_id("inv"))

    task_id, user_id, trace_id = add_request(ts_at("2026-07-12", 14, 15), "agt_7e33", 1.0)
    duplicate_ref = next_id("inv")
    for minute in (20, 52):
        add_payment(ts_at("2026-07-12", 14, minute), "agt_7e33", "vnd_A", 0.28, task_id=task_id, user_id=user_id, trace_id=trace_id, budget=1.0, charge_ref=duplicate_ref)

    task_id, user_id, trace_id = add_request(ts_at("2026-07-13", 3, 38), "agt_0d3f", 12.0)
    for index in range(12):
        add_payment(ts_at("2026-07-13", 3, 41 + index), "agt_0d3f", None, 0.90, task_id=task_id, user_id=user_id, trace_id=trace_id, budget=12.0, event_type="transfer_attempt", recipient=UNKNOWN_ADDR_2)

    add_reputation_snapshot(ts_at("2026-07-13", 18, 0), "agt_4c70", "vnd_C", 89)
    add_reputation_snapshot(ts_at("2026-07-13", 20, 30), "agt_4c70", "vnd_C", 85)
    add_reputation_snapshot(ts_at("2026-07-13", 22, 30), "agt_4c70", "vnd_C", 82)
    task_id, user_id, trace_id = add_request(ts_at("2026-07-13", 22, 35), "agt_4c70", 4.0)
    add_payment(ts_at("2026-07-13", 22, 39), "agt_4c70", "vnd_C", 2.1, task_id=task_id, user_id=user_id, trace_id=trace_id, budget=4.0, charge_ref=next_id("inv"), reputation=82)

    task_id, user_id, trace_id = add_request(ts_at("2026-07-13", 18, 1), "agt_7e33", 5.0)
    add_payment(ts_at("2026-07-13", 18, 5), "agt_7e33", "vnd_A", 2.0, task_id=task_id, user_id=user_id, trace_id=trace_id, budget=5.0, recipient=LOOKALIKE_ADDRESS, charge_ref=next_id("inv"))

    task_id, user_id, trace_id = add_request(ts_at("2026-07-14", 8, 35), "agt_7e33", 3.4)
    add_payment(ts_at("2026-07-14", 8, 40), "agt_7e33", "vnd_C", 5.2, task_id=task_id, user_id=user_id, trace_id=trace_id, budget=3.4, charge_ref=next_id("inv"))

    add_payment(ts_at("2026-07-14", 9, 47, 3), "agt_0d3f", None, 350.0, task_id=None, user_id=None, trace_id=None, budget=None, event_type="transfer_attempt", recipient=UNKNOWN_ADDR_1)

    for minute in (20, 32, 41, 55, 63):
        task_id, user_id, trace_id = add_request(ts_at("2026-07-14", 10, 0) + timedelta(minutes=minute - 3), "agt_4c70", 3.0)
        add_payment(ts_at("2026-07-14", 10, 0) + timedelta(minutes=minute), "agt_4c70", rng.choice(list(VENDORS)), round(rng.uniform(0.3, 1.5), 2), task_id=task_id, user_id=user_id, trace_id=trace_id, budget=3.0, charge_ref=next_id("inv"))

    events.sort(key=lambda event: event["ts"])
    for index, event in enumerate(events, start=1):
        event["event_id"] = f"evt_{1000 + index}"
    registry = [{"vendor_id": vendor_id, **info} for vendor_id, info in VENDORS.items()]
    store.save_ledger(events, registry)
    return events, registry


def main():
    events, vendors = build_ledger()
    print(f"data/ledger/agent_ledger.jsonl — 이벤트 {len(events)}건")
    print(f"data/ledger/vendor_registry.json — vendor {len(vendors)}곳")


if __name__ == "__main__":
    main()
