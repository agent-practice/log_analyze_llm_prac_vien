"""JSONL and JSON storage for raw event records."""

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent
LEDGER_PATH = ROOT / "data" / "ledger" / "agent_ledger.jsonl"
VENDOR_PATH = ROOT / "data" / "ledger" / "vendor_registry.json"


def save_ledger(events: list[dict], vendors: list[dict]) -> None:
    """Replace both persisted datasets with the supplied complete snapshots."""
    LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LEDGER_PATH.open("w", encoding="utf-8", newline="\n") as handle:
        for event in events:
            handle.write(
                json.dumps(event, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
            )
            handle.write("\n")
    with VENDOR_PATH.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(vendors, handle, ensure_ascii=False, sort_keys=True, indent=2)
        handle.write("\n")


def load_events() -> list[dict]:
    """Load event lines in ascending timestamp order."""
    if not LEDGER_PATH.exists():
        return []
    with LEDGER_PATH.open(encoding="utf-8") as handle:
        events = [json.loads(line) for line in handle if line.strip()]
    return sorted(events, key=lambda event: event["ts"])


def load_vendors() -> list[dict]:
    """Load the vendor registry list."""
    if not VENDOR_PATH.exists():
        return []
    with VENDOR_PATH.open(encoding="utf-8") as handle:
        return json.load(handle)
