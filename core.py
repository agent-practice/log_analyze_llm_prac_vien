"""도메인 무관 에이전트 심장.

모델은 판단을, 도구는 행동을 맡는다. 이 모듈은 둘을 연결하는 반복만
제공하며, 구체적인 손과 성격은 호출자가 주입한다.
"""

import json
import os
from pathlib import Path

import ollama
from dotenv import load_dotenv


load_dotenv()

OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen3:14b")
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
MAX_TURNS = 15
ROOT = Path(__file__).resolve().parent


def _safe_path(path: str) -> Path:
    """Return a path under the project root or reject traversal."""
    resolved = (ROOT / path).resolve()
    if not resolved.is_relative_to(ROOT):
        raise ValueError(f"프로젝트 밖 경로 접근 거부: {path}")
    return resolved


def make_client(backend: str = "ollama"):
    """Create the local model client."""
    return ollama.Client(host=OLLAMA_HOST)


def execute_tool(name: str, args: dict, tool_impls: dict) -> dict:
    """Execute one injected tool and return either its result or its error."""
    try:
        return {"result": tool_impls[name](**args)}
    except Exception as error:  # Tool failures are part of the model's context.
        return {"error": f"{type(error).__name__}: {error}"}


def agent_loop(
    client,
    contents,
    *,
    system_prompt,
    tool_declarations,
    tool_impls,
    model=None,
    backend="ollama",
    verbose=True,
) -> str:
    """Run model calls and injected tools until a final text response arrives.

    ``contents`` is updated in place so a caller can continue the conversation.
    The system message is sent to the model but is not added to that history.
    """
    messages = [{"role": "system", "content": system_prompt}, *contents]
    selected_model = model or OLLAMA_MODEL

    for turn in range(1, MAX_TURNS + 1):
        response = client.chat(
            model=selected_model,
            messages=messages,
            tools=tool_declarations,
        )
        message = response.message
        tool_calls = message.tool_calls or []
        assistant_entry = {"role": "assistant", "content": message.content or ""}
        if tool_calls:
            assistant_entry["tool_calls"] = [
                {
                    "function": {
                        "name": tool_call.function.name,
                        "arguments": dict(tool_call.function.arguments or {}),
                    }
                }
                for tool_call in tool_calls
            ]
        contents.append(assistant_entry)
        messages.append(assistant_entry)

        if not tool_calls:
            return message.content or "(빈 응답)"

        for tool_call in tool_calls:
            name = tool_call.function.name
            args = dict(tool_call.function.arguments or {})
            if verbose:
                print(f"🔧 턴 {turn} | {name}({json.dumps(args, ensure_ascii=False)})")
            outcome = execute_tool(name, args, tool_impls)
            if verbose:
                preview = json.dumps(outcome, ensure_ascii=False)
                suffix = "..." if len(preview) > 150 else ""
                print(f"   ↳ {preview[:150]}{suffix}")
            tool_entry = {
                "role": "tool",
                "content": json.dumps(outcome, ensure_ascii=False),
                "tool_name": name,
            }
            contents.append(tool_entry)
            messages.append(tool_entry)

    return f"⚠️ 최대 턴({MAX_TURNS}) 도달 — 작업 미완. MAX_TURNS를 늘리거나 질문을 좁힐 것."
