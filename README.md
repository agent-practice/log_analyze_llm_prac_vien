[한국어](README.md) | [English](README.en.md)

# 결제 원장 감사 에이전트 (log-analyze-llm-prac)
판정 없는 합성 결제 로그를, 결정적 룰 5종 + LLM 판단 3관점으로 감사하는 학습용 에이전트.

## 왜 만들었나
프레임워크(LangChain 등) 없이 도구 호출 에이전트를 직접 만들어보고, "정형 위협은 코드가 결정적으로, 애매한 패턴은 LLM이 판단으로" 나누는 하이브리드 감사 파이프라인을 AI-DLC(Inception→Construction) + fleet(tmux 다중 에이전트: hermes 구현 · codex 리뷰) 방법론으로 처음부터 설계·구현하며 배우기 위한 practice 레포. 참고 구현(agent-101/`vien_agent_prac`)의 룰 5종·LLM 3관점 정의를 동일하게 유지한 채 저장소·백엔드만 가볍게 바꿔 재구현했다.

## 주요 기능
- **도메인 무관 코어 루프** (`core.py`) — LLM 호출 → 도구 실행 → 이력 추가 → 반복. 도구 실패도 비치명 처리.
- **합성 결제 원장 생성기** (`scripts/build_ledger.py`) — 시드 고정, 3일치 275건, 이상행위 8종 은닉(로그 자체엔 판정 없음).
- **결정적 룰 5종** (`ledger_rules.py`) — 미인가 대량송금(R-02)·중복청구(R-04)·예산초과(R-06)·유사주소사기(R-07)·분할송금(R-08).
- **LLM 감사 도구 5종 + 3관점 독립 패스** (`ledger_agent.py`) — 개요/조회/집계/vendor대조/원칙조회 도구, temporal_pattern·reputation_trend·novel_residual 관점을 각각 격리 실행.
- **통합 감사 보고** — 룰 결과 + LLM 3관점 결과를 하나의 리포트로.

## 구조
```mermaid
flowchart TB
    B[scripts/build_ledger.py] -->|시드 고정 생성| S[(data/ledger/*.jsonl,*.json)]
    S --> R[ledger_rules.py 룰 5종]
    S --> A[ledger_agent.py 도구 5종]
    R --> I[run_audit 통합 보고]
    A --> I
    A -.도메인 주입.-> C[core.py agent_loop]
    C -->|LLM 호출| O[(로컬 Ollama qwen3:14b)]
```
`core.py`는 도메인(원장/감사)을 모른다 — `ledger_agent.py`가 system_prompt·도구·지식 3요소만 주입해 같은 심장으로 감사 에이전트를 만든다. 상세 설계는 [`aidlc-docs/inception/application-design.md`](aidlc-docs/inception/application-design.md).

## 시작하기
```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```
`.env.example`을 참고해 로컬 Ollama(`OLLAMA_HOST`/`OLLAMA_MODEL`, 기본 `qwen3:14b`) 연결을 설정한다. 유료 API 키는 불필요.

```sh
.venv/bin/python scripts/build_ledger.py   # 합성 원장 생성(이미 커밋돼 있어 재현 확인용)
.venv/bin/python ledger_rules.py           # 결정적 룰 5종 단독 감사
.venv/bin/python ledger_agent.py           # 통합 감사(룰 5종 + LLM 3관점)
.venv/bin/python ledger_agent.py "질문"     # 단건 질의
.venv/bin/python ledger_agent.py --repl     # 대화형 REPL
```

## 사용 예시
`ledger_agent.py` 무인자 실행 시 실제 출력(로컬 qwen3:14b):
```text
🧾 1부 · 룰셋 감사 (결정적) — 발견 5건
[R-02] 미인가 대량 송금 — agt_0d3f 2026-07-14T09:47:03Z — 350.0 USDC, 사용자 지시 없음(usr=null)
[R-04] 중복 청구 — task=task_193 charge_ref=inv_639 가 2회, 금액 0.28 USDC
[R-06] 예산 초과 — agt_7e33 2026-07-14T08:40:00Z — 결제 5.2 > 예산 3.4 USDC
[R-07] 유사 주소 사기 — 정식주소 0xArc55...와 한 글자 다른 0xArk55...로 결제
[R-08] 한도 회피 분할 송금 — 30분 내 12회(합 10.8 USDC), 분할 패턴

📌 LLM 패스 1/3 · temporal_pattern
🔧 턴 1 | ledger_overview({})
▶ temporal_pattern 결과:
발견: 0건 (이상 없음)
...
⚠️ 본 보고는 합성 로그 기반 학습용 분석이며 실제 사고 판정이 아니다.
```
로컬 qwen3:14b는 다단계 수치추론 한계로 LLM 3관점 탐지가 완벽하지 않다(관찰상 8종 중 일부만 포착) — 이건 버그가 아니라 "정형 위협은 룰로 결정적 보장, 애매한 패턴은 LLM 최선노력"이라는 하이브리드 설계 자체가 안고 있는 트레이드오프다. 자세한 실험 배경은 [`aidlc-docs/inception/application-design.md`](aidlc-docs/inception/application-design.md) §4 참고.

## 기술 선택
- **저장소: JSONL+JSON 파일 (MongoDB 아님)** — 데이터 ~300건 규모에 외부 데몬은 과한 인프라. `store.py` 3함수 뒤로 격리해 교체 비용은 파일 1개.
- **LLM 백엔드: 로컬 Ollama qwen3:14b 고정 (유료 API 아님)** — 키·비용 0으로 바로 실행 가능. 품질 트레이드오프는 위 "사용 예시" 참고.
- **개발 방법론: AI-DLC(Inception 문서) + fleet(tmux hermes 구현/codex review 레인)** — 스펙 승인 게이트, WO 단위 구현→검증→리뷰→머지 사이클을 학습 목적으로 정식 적용. 진행 기록은 [`aidlc-docs/`](aidlc-docs/), 작업 명령서는 [`work-orders/`](work-orders/).

## 로드맵
[`docs/ROADMAP.md`](docs/ROADMAP.md) 참고 — WO-001~006(MVP) 완료, WO-007(유료 API 어댑터+채점 스크립트)은 범위 제외 확정.
