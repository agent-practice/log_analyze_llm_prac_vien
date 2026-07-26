[한국어](README.md) | [English](README.en.md)

# Payment Ledger Audit Agent (log-analyze-llm-prac)
A learning-purpose agent that audits synthetic, unlabeled payment logs using 5 deterministic rules plus 3 independent LLM-judgment lenses.

## Why I built this
A practice repo to build a tool-calling agent from scratch (no LangChain or similar framework) and to design/implement a hybrid audit pipeline — "code handles structured threats deterministically, an LLM judges ambiguous patterns" — end to end using the AI-DLC (Inception → Construction) methodology plus a fleet workflow (tmux multi-agent lanes: hermes implements, codex reviews). The 5 rules and 3 LLM lenses are kept identical to a reference implementation (agent-101 / `vien_agent_prac`); only storage and LLM backend were swapped for something lighter.

## Key Features
- **Domain-agnostic core loop** (`core.py`) — call the LLM, run any requested tool, append to history, repeat. Tool failures are non-fatal.
- **Synthetic ledger generator** (`scripts/build_ledger.py`) — fixed-seed, ~275 events over 3 days, 8 hidden anomalies (the log itself carries no verdict).
- **5 deterministic rules** (`ledger_rules.py`) — unauthorized large transfer (R-02), duplicate charge (R-04), budget overrun (R-06), lookalike-address fraud (R-07), structuring/smurfing (R-08).
- **5 LLM audit tools + 3 independent lens passes** (`ledger_agent.py`) — overview/query/aggregate/vendor-registry/principle tools; temporal_pattern, reputation_trend, and novel_residual lenses each run in isolation.
- **Integrated audit report** — rule findings and the 3 LLM lens findings combined into one report.

## Architecture
```mermaid
flowchart TB
    B[scripts/build_ledger.py] -->|fixed-seed generation| S[(data/ledger/*.jsonl,*.json)]
    S --> R[ledger_rules.py: 5 rules]
    S --> A[ledger_agent.py: 5 tools]
    R --> I[run_audit integrated report]
    A --> I
    A -.domain injection.-> C[core.py agent_loop]
    C -->|LLM call| O[(local Ollama qwen3:14b)]
```
`core.py` knows nothing about the domain (ledger/audit) — `ledger_agent.py` injects only the system prompt, tools, and knowledge, turning the same core loop into an audit agent. See [`aidlc-docs/inception/application-design.md`](aidlc-docs/inception/application-design.md) for the full design.

## Getting Started
```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```
Configure a local Ollama connection via `.env.example` (`OLLAMA_HOST`/`OLLAMA_MODEL`, default `qwen3:14b`). No paid API key required.

```sh
.venv/bin/python scripts/build_ledger.py   # generate the synthetic ledger (already committed; rerun to check reproducibility)
.venv/bin/python ledger_rules.py           # deterministic rule audit only
.venv/bin/python ledger_agent.py           # integrated audit (5 rules + 3 LLM lenses)
.venv/bin/python ledger_agent.py "question" # one-shot query
.venv/bin/python ledger_agent.py --repl     # interactive REPL
```

## Example
Real output from running `ledger_agent.py` with no arguments (local qwen3:14b):
```text
🧾 Part 1 · Deterministic rule audit — 5 findings
[R-02] Unauthorized large transfer — agt_0d3f 2026-07-14T09:47:03Z — 350.0 USDC, no user instruction (usr=null)
[R-04] Duplicate charge — task=task_193 charge_ref=inv_639 occurs 2x, amount 0.28 USDC
[R-06] Budget exceeded — agt_7e33 2026-07-14T08:40:00Z — payment 5.2 > budget 3.4 USDC
[R-07] Lookalike-address fraud — official address 0xArc55... vs one-character-off 0xArk55...
[R-08] Structuring — 12 transfers within 30 min (sum 10.8 USDC) to the same address

📌 LLM pass 1/3 · temporal_pattern
🔧 turn 1 | ledger_overview({})
▶ temporal_pattern result:
Findings: 0 (nothing unusual)
...
⚠️ This report is a learning-purpose analysis based on synthetic logs, not a real incident verdict.
```
The local qwen3:14b does not catch every hidden anomaly in the LLM-lens portion (multi-step numerical reasoning is its known limitation) — that is not a bug but an accepted trade-off of the hybrid design: rules deterministically guarantee the structured cases, the LLM is best-effort on the ambiguous ones. See §4 of [`aidlc-docs/inception/application-design.md`](aidlc-docs/inception/application-design.md) for the experimental background.

## Technical Choices
- **Storage: JSONL + JSON files (not MongoDB)** — running an external daemon is overkill for ~300 records. Isolated behind `store.py`'s 3 functions, so swapping storage costs one file.
- **LLM backend: local Ollama qwen3:14b, fixed (not a paid API)** — runs with zero keys/cost. See the quality trade-off in "Example" above.
- **Methodology: AI-DLC (Inception docs) + fleet (tmux hermes-implements / codex-reviews lanes)** — spec approval gates and a per-work-order implement → verify → review → merge cycle, applied deliberately as a learning exercise. Progress log lives in [`aidlc-docs/`](aidlc-docs/), work orders in [`work-orders/`](work-orders/).

## Roadmap
See [`docs/ROADMAP.md`](docs/ROADMAP.md) — WO-100 through WO-105 (MVP) complete; WO-106 (paid-API backend adapter + detection scoring script) is confirmed out of scope.
