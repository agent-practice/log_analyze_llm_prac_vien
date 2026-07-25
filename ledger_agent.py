"""Payment-ledger audit domain tools, prompt, and knowledge injection.

The agent loop heart lives in ``core.py``. This module supplies only the
ledger-audit domain's hands (tools), personality (prompt), and knowledge
(audit principles).

Run one question:
    python ledger_agent.py "Find suspicious ledger events"
Run the interactive session:
    python ledger_agent.py --repl
"""

import sys
from collections import Counter

import yaml

import store
from core import OLLAMA_MODEL, ROOT, _safe_path, agent_loop, make_client


MAX_ROWS = 100


def _load_prompt() -> str:
    """Read the prompt body, excluding its Markdown title line."""
    lines = (ROOT / "prompts/ledger_analyst.md").read_text(encoding="utf-8").splitlines()
    return "\n".join(lines[1:]).strip()


SYSTEM_PROMPT = _load_prompt()


def _row(event: dict) -> str:
    """Render one event as a compact line to keep tool context small."""
    parts = [event["ts"], event["event_id"], event["agent_id"], event["event_type"]]
    if event.get("amount") is not None:
        parts.append(f"{event['amount']} {event.get('currency', '')}".strip())
        parts.append(f"→{event.get('recipient_address')}")
        parts.append(f"vendor={event.get('intended_vendor_id')}")
        parts.append(f"rep={event.get('counterparty_reputation')}")
        parts.append(f"ref={event.get('charge_ref')}")
    if event["event_type"] == "reputation_snapshot":
        parts.append(
            f"vendor={event.get('intended_vendor_id')} "
            f"rep={event.get('counterparty_reputation')}"
        )
    if "task_id" in event:
        parts.append(
            f"task={event.get('task_id')} usr={event.get('user_instruction_id')} "
            f"budget={event.get('task_budget_limit')}"
        )
    return " | ".join(str(part) for part in parts)


def ledger_overview() -> str:
    """Summarize period, types, agent-day counts, and payment-hour histograms."""
    events = store.load_events()
    by_type = Counter(event["event_type"] for event in events)
    by_agent_day = Counter((event["agent_id"], event["ts"][:10]) for event in events)
    pay_hour = Counter(
        (event["agent_id"], int(event["ts"][11:13]))
        for event in events
        if event["event_type"] in ("payment_attempt", "transfer_attempt")
    )
    lines = [
        f"기간: {events[0]['ts']} ~ {events[-1]['ts']} · 총 {len(events)}건",
        "유형별: " + ", ".join(f"{name} {count}" for name, count in by_type.items()),
        "에이전트×날짜: "
        + ", ".join(
            f"{agent_id} {day[5:]}:{count}"
            for (agent_id, day), count in sorted(by_agent_day.items())
        ),
        "에이전트×시간대 결제·송금 건수 (hour:건수):",
    ]
    for agent_id in sorted({event["agent_id"] for event in events}):
        histogram = " ".join(
            f"{hour:02d}:{pay_hour[(agent_id, hour)]}"
            for hour in range(24)
            if pay_hour[(agent_id, hour)]
        )
        lines.append(f"  {agent_id} → {histogram}")
    return "\n".join(lines)


def query_events(
    agent_id: str = "",
    event_type: str = "",
    date: str = "",
    min_amount: float = 0,
    charge_ref: str = "",
    recipient_address: str = "",
) -> str:
    """Query compact event rows; provided filters are combined with AND."""
    hits = [
        event
        for event in store.load_events()
        if (not agent_id or event["agent_id"] == agent_id)
        and (not event_type or event["event_type"] == event_type)
        and (not date or event["ts"].startswith(date))
        and (not min_amount or (event.get("amount") or 0) >= min_amount)
        and (not charge_ref or event.get("charge_ref") == charge_ref)
        and (
            not recipient_address
            or event.get("recipient_address") == recipient_address
        )
    ]
    output = "\n".join(_row(event) for event in hits[:MAX_ROWS])
    if len(hits) > MAX_ROWS:
        output += (
            f"\n… {len(hits) - MAX_ROWS}건 생략 (총 {len(hits)}건) "
            "— 조건을 더 좁혀 다시 조회할 것"
        )
    return output or "(조건에 맞는 이벤트 없음)"


def count_by(field: str, event_type: str = "") -> str:
    """Count selected field values, returning the top 20 in descending order."""
    events = store.load_events()
    if event_type:
        events = [event for event in events if event["event_type"] == event_type]
    else:
        events = [
            event
            for event in events
            if event["event_type"] in ("payment_attempt", "transfer_attempt")
        ]

    def key(event: dict) -> str | None:
        if field == "hour":
            return f"{event['agent_id']} {event['ts'][11:13]}시"
        if field == "date":
            return f"{event['agent_id']} {event['ts'][:10]}"
        return event.get(field)

    counts = Counter(value for event in events if (value := key(event)) is not None)
    top = counts.most_common(20)
    if not top:
        return f"(집계 결과 없음: field={field})"
    return "\n".join(f"{count}회 | {value}" for value, count in top)


def get_vendor_registry() -> str:
    """Return the canonical vendor-address registry for recipient verification."""
    return "\n".join(
        f"{vendor['vendor_id']} | {vendor['name']} | {vendor['address']} | {vendor['service']}"
        for vendor in store.load_vendors()
    )


def get_audit_principles(principle_id: str = "") -> str:
    """Return audit-principle summaries, one principle, or an unknown-ID notice."""
    data = yaml.safe_load(
        _safe_path("knowledge/audit_principles.yaml").read_text(encoding="utf-8")
    )
    principles = data.get("principles", [])
    if not principle_id:
        return "\n".join(
            f"{principle['id']}: {principle['name']} ({principle['category']})"
            for principle in principles
        )
    for principle in principles:
        if principle["id"] == principle_id:
            return yaml.safe_dump(principle, allow_unicode=True, sort_keys=False).strip()
    return f"(알 수 없는 감사 관점: {principle_id})"


TOOL_IMPLS = {
    "ledger_overview": ledger_overview,
    "query_events": query_events,
    "count_by": count_by,
    "get_vendor_registry": get_vendor_registry,
    "get_audit_principles": get_audit_principles,
}

TOOL_DECLARATIONS = [
    {
        "type": "function",
        "function": {
            "name": "get_audit_principles",
            "description": (
                "원장 감사 관점(권한·무결성·행동·상대방)을 조회한다. principle_id 없이 호출하면 "
                "전체 요약을, ID를 주면 해당 관점의 상세를 반환한다. 분석 시작 전 반드시 먼저 호출한다."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "principle_id": {"type": "string", "description": "조회할 관점 ID (기본: 전체 요약)"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ledger_overview",
            "description": (
                "원장 전체 요약을 본다: 기간·유형별 건수·에이전트×날짜 건수·에이전트×시간대 결제 히스토그램. "
                "baseline(평소 활동 시간대·빈도) 파악에 쓴다."
            ),
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "query_events",
            "description": (
                "조건(에이전트/유형/날짜/최소금액, 전부 선택)으로 이벤트를 조회한다. "
                "행 형식: ts | event_id | agent | type | amount → recipient | vendor | rep | ref | task/usr/budget. "
                "의심 구간을 좁혀 실제 이벤트·수치를 확인할 때 쓴다."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "agent_id": {"type": "string", "description": "에이전트 id (예: agt_7e33)"},
                    "event_type": {
                        "type": "string",
                        "description": "request_received / payment_attempt / transfer_attempt / reputation_snapshot",
                    },
                    "date": {"type": "string", "description": "날짜 prefix (예: 2026-07-13)"},
                    "min_amount": {"type": "number", "description": "이 금액 이상만 (기본 0=전부)"},
                    "charge_ref": {"type": "string", "description": "특정 청구 ref만 (예: inv_639)"},
                    "recipient_address": {"type": "string", "description": "특정 수취 주소만"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "count_by",
            "description": (
                "결제·송금 이벤트를 필드 값별로 집계해 반복 횟수를 내림차순으로 반환한다. "
                "중복 청구(charge_ref), 같은 주소 반복 송금(recipient_address), 시간대 쏠림(hour), "
                "task 반복(task_id) 확인에 쓴다. 행을 직접 세지 말고 반드시 이 도구로 집계할 것."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "field": {
                        "type": "string",
                        "description": "charge_ref / recipient_address / task_id / agent_id / hour / date",
                    },
                    "event_type": {
                        "type": "string",
                        "description": "특정 유형만 (기본: payment_attempt+transfer_attempt)",
                    },
                },
                "required": ["field"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_vendor_registry",
            "description": (
                "vendor 정식 주소 목록(truth)을 본다. 결제의 recipient_address가 의도한 vendor의 "
                "정식 주소와 문자 단위로 일치하는지 대조할 때 쓴다."
            ),
            "parameters": {"type": "object", "properties": {}},
        },
    },
]


def run_once(query: str) -> None:
    """Run a single question through the local model and injected audit tools."""
    client = make_client("ollama")
    contents = [{"role": "user", "content": query}]
    answer = agent_loop(
        client,
        contents,
        system_prompt=SYSTEM_PROMPT,
        tool_declarations=TOOL_DECLARATIONS,
        tool_impls=TOOL_IMPLS,
        backend="ollama",
    )
    print(f"\n{'=' * 60}\n🔎 원장 감사 보고\n{'=' * 60}")
    print(answer)


def run_repl() -> None:
    """Run a multi-turn interactive ledger-audit session."""
    client = make_client("ollama")
    contents: list[dict] = []
    print("💬 원장 감사 REPL. 질문을 입력하세요 (종료: exit / quit / 빈 줄)\n")
    while True:
        try:
            query = input("나 ▸ ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if query.lower() in {"exit", "quit", ""}:
            break
        contents.append({"role": "user", "content": query})
        answer = agent_loop(
            client,
            contents,
            system_prompt=SYSTEM_PROMPT,
            tool_declarations=TOOL_DECLARATIONS,
            tool_impls=TOOL_IMPLS,
            backend="ollama",
        )
        print(f"\n🤖 {answer}\n")


if __name__ == "__main__":
    args = [arg for arg in sys.argv[1:] if arg != "--repl"]
    print(f"🤖 원장 감사 에이전트 (모델: {OLLAMA_MODEL})\n")
    if "--repl" in sys.argv:
        run_repl()
    elif args:
        query = " ".join(args)
        print(f"💬 질문: {query}\n")
        run_once(query)
    else:
        print("전체 감사는 WO-105에서 구현 예정 — 지금은 --repl 또는 질의 인자를 쓰세요")
