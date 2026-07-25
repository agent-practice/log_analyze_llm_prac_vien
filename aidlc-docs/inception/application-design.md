# 애플리케이션 설계 — 결제 원장 감사 에이전트

## 1. 아키텍처 개요

참고 구현과 동일한 3층 분리를 유지한다:

```
┌───────────────────────────────────────────────────────────┐
│ 진입점  audit  = 룰셋 실행 + LLM 3관점 패스 + 통합 보고     │
│         (ledger_agent.py: run_audit / run_once / repl)    │
├──────────────────────────┬────────────────────────────────┤
│ 결정적 감사 (룰 5종)       │ 판단형 감사 (LLM 3관점)          │
│ ledger_rules.py          │ 도메인 주입 3요소:               │
│  R-02/04/06/07/08        │  prompts/ledger_analyst.md      │
│  임계값 상수              │  knowledge/audit_principles.yaml│
│                          │  도구 5종 (impls + declarations)│
├──────────────────────────┴────────────────────────────────┤
│ 코어 (도메인 무관 심장)  core.py                            │
│  agent_loop / execute_tool / make_client / MAX_TURNS      │
├───────────────────────────────────────────────────────────┤
│ 데이터  store.py (저장 계층) ← scripts/build_ledger.py 생성 │
│  data/ledger/agent_ledger.jsonl + vendor_registry.json    │
└───────────────────────────────────────────────────────────┘
```

핵심 원칙 (참고 구현에서 그대로 계승):
- **같은 심장, 다른 도메인**: core는 system_prompt / tool_declarations / tool_impls 주입만 받는다.
- **로그에 판정 없음**: 이상 목록은 생성기 코드에만 존재. 감사기는 사실만 보고 스스로 의심한다.
- **역할 분담**: 딱 떨어지는 정형 위협은 코드(룰), "평소 대비·추세·미지"는 LLM.
- **계획은 코드가, 판단은 LLM이**: 관점 순회는 코드 루프, LLM은 한 번에 한 관점만.

## 2. 디렉터리 구조 (제안)

```
log_analyze_llm_prac/
├── core.py                      # 도메인 무관 에이전트 루프 (WO-101)
├── store.py                     # 저장 계층 — save/load 만 노출 (WO-102)
├── ledger_rules.py              # 룰 5종 결정적 감사 (WO-103)
├── ledger_agent.py              # 도구·프롬프트 주입 + run_audit/run_once/repl (WO-104/105)
├── prompts/
│   ├── ledger_analyst.md        # 대화형(REPL/단건) 시스템 프롬프트
│   └── audit_pass.md            # 배치 관점 패스 전용 경량 프롬프트
├── knowledge/
│   └── audit_principles.yaml    # LLM 감사 관점 3종 (temporal/reputation/novel)
├── scripts/
│   └── build_ledger.py          # 합성 원장 생성기 (빌드타임 전용, 시드 42)
├── data/ledger/                 # 생성 산출물 (JSONL + registry JSON)
├── docs/
│   └── agent-ledger-schema.md   # 스키마 단일 명세 (참고 구현 문서 이식·저장소 항목만 수정)
├── tests/
│   ├── test_core.py             # 가짜 클라이언트로 루프 검증 (LLM 불필요)
│   ├── test_build_ledger.py     # 재현성·라벨 부재·은닉 존재 검증
│   ├── test_ledger_rules.py     # 룰별 검출/비검출
│   └── test_ledger_tools.py     # 도구 5종 함수 단위 검증
├── work-orders/                 # fleet WO 문서
├── aidlc-docs/                  # 본 Inception 문서 + aidlc-state.md
├── requirements.txt             # ollama, python-dotenv, PyYAML (+pytest dev)
└── .env.example
```

참고 구현처럼 **flat 단일 패키지 없이 루트 모듈**로 간다 — 학습 가독성 우선, 파일 6개 수준이라 패키지 계층이 오히려 소음이다.

## 3. 모듈 계약 (WO 간 인터페이스 고정)

### core.py (WO-101)
- `agent_loop(client, contents, *, system_prompt, tool_declarations, tool_impls, model=None, backend="ollama", verbose=True) -> str`
- `execute_tool(name, args, tool_impls) -> dict` — 성공 `{"result": ...}` / 실패 `{"error": "Type: msg"}`
- `make_client(backend="ollama")`
- `MAX_TURNS = 15`, `_safe_path(path) -> Path` (루트 밖 접근 거부)
- MVP는 ollama 백엔드만 실구현. backend 파라미터·분기 자리는 남겨 옵션 확장(WO-106)에 대비.

### store.py (WO-102)
- `save_ledger(events: list[dict], vendors: list[dict]) -> None` — 전체 재적재(덮어쓰기 = 재현 가능)
- `load_events() -> list[dict]` — ts 오름차순
- `load_vendors() -> list[dict]`
- 기본 구현: JSONL(`data/ledger/agent_ledger.jsonl`) + JSON(`vendor_registry.json`).
  이 3함수 시그니처는 스토리지 결정(open-questions Q1)과 무관하게 고정 — 교체 시 store.py만 바뀐다.

### ledger_rules.py (WO-103)
- 임계값 상수: `LARGE_TRANSFER=50.0, STRUCTURING_WINDOW_MIN=30, STRUCTURING_MIN_COUNT=5, STRUCTURING_SUM=5.0` (참고 구현과 동일)
- `r02_…(events)`, `r04_…(events)`, `r06_…(events)`, `r07_…(events, vendors)`, `r08_…(events)` → 각 `list[dict]`
- `run_rules() -> list[dict]` — finding: `{"rule","name","event_ids","evidence"}`

### ledger_agent.py (WO-104/105)
- `TOOL_IMPLS: dict[str, callable]`, `TOOL_DECLARATIONS: list[dict]` (JSON schema, ollama tools 포맷)
- 도구 5종: `ledger_overview() / query_events(...) / count_by(field, event_type="") / get_vendor_registry() / get_audit_principles(principle_id="")`
- `MAX_ROWS = 100` (query_events 행 제한)
- `LENS_QUERIES: dict[lens_id, 지시문]` — temporal_pattern / reputation_trend / novel_residual
- `run_audit()` — ① run_rules ② 관점별 try/except 격리 패스 ③ 통합 출력
- `run_once(query)`, `run_repl()`

### scripts/build_ledger.py (WO-102)
- `random.Random(42)` 고정. agent 3(활동시간대·시간당 rate·잔고 프로필), vendor 4, 3일치, 약 300건.
- 정상 트래픽 생성 → 이상 8종 은닉(각 1회) → ts 정렬 → event_id 일련번호 → `store.save_ledger`.

## 4. 참고 구현과의 차이점과 근거

| # | 항목 | 참고 구현 | 본 설계 | 근거 |
|---|---|---|---|---|
| 1 | 스토리지 | MongoDB (로컬 mongod, drop 후 재적재) | **JSONL + JSON 파일 (store.py 격리)** — 기본안, Q1로 사용자 확정 | 학습 practice에 외부 데몬(mongod 설치·기동)은 과한 인프라. 데이터 ~300건·전량 메모리 로드 패턴이라 DB 질의 능력을 안 씀(참고 구현도 find 전량 후 파이썬 집계). 파일이면 git diff로 재현성 확인 가능. 참고 구현 스키마 문서도 "초기엔 JSONL이었으나 실서비스 저장소 학습차 Mongo로 교체"라 명시 — 그 학습 목적은 이미 참고 레포에서 달성됨. SQLite는 스키마 선언·마이그레이션 소음 대비 이득(질의)을 이번 규모에선 안 쓰므로 차선 |
| 2 | LLM 백엔드 기본값 | ledger 도메인만 기본 gemini (`LEDGER_BACKEND=gemini`) — qwen3:14b 탈선 실측 3/8 때문 | **Ollama 로컬 기본** (키·비용 0). 유료 API는 WO-106 옵션 어댑터 | 요구사항이 "키 없이 바로 실행" 우선. 탈선 리스크는 이미 구조(독립 패스·집중 지시·count_by 위임)로 완화돼 있고, 잔여 품질 트레이드오프는 Q2로 사용자에게 명시적으로 묻는다 |
| 3 | core의 백엔드 분기 | core.py 안에 `_gemini_loop` 동거 (약 60줄) | MVP core는 ollama 루프만. 옵션 백엔드는 WO-106에서 어댑터로 추가 | MVP 최소화. 처음부터 두 백엔드를 넣으면 WO-101 검증 범위가 늘고 키 없는 환경에서 죽은 코드가 생김 |
| 4 | 도메인 수 | 멀티 도메인 동거 (pick_agent, web UI, 투자 잔재) | **감사 도메인 단일** — web/, pick 계열 없음 | 이 레포 목적이 감사 파이프라인 하나. "같은 심장 다른 도메인" 개념은 core 분리로 이미 담보 |
| 5 | 테스트 시점 | 구현 후 추가 | **WO마다 완료 기준에 테스트 포함** | fleet review 레인이 기계적으로 재검증하려면 WO 단위 테스트가 필수 |
| 6 | 배치 패스 프롬프트 | ledger_agent.py 내 문자열 상수 | `prompts/audit_pass.md` 파일로 분리 | 프롬프트 2종(대화형/배치형)을 같은 저장 방식으로 통일, diff 리뷰 용이. 로직 차이 없음 |
| 7 | 개발 프로세스 | 경량 (문서 사후 정리) | AI-DLC Inception 문서 → WO → hermes/review 레인 | 이번 프로젝트의 학습 목표 자체가 AI-DLC + fleet 체계 연습 |

**동일 유지 (변경 금지)**: 룰 5종 정의·임계값, LLM 3관점 id·판단 원칙·caution, 로그 스키마 필드와 "판정 없는 로그" 원칙, 은닉 이상 8종 구성, 도구 5종 구성과 행 제한 사상, 관점별 독립 패스 격리, MAX_TURNS, 도구 실패 비치명 처리.

## 5. 데이터 흐름

```
[빌드타임]  build_ledger.py --(seed 42)--> store.save_ledger --> data/ledger/*.jsonl|.json
[감사 1부]  store.load_events/vendors --> ledger_rules.run_rules --> rule findings
[감사 2부]  for lens in 3관점:  (격리 try/except)
              agent_loop(ollama, 관점 프롬프트+지시, 도구 5종)
                └─ 도구가 store.load_* 를 읽어 요약/조회/집계 반환
[통합]      rule findings + 3관점 보고 --> 콘솔 통합 보고 (학습용 면책 문구 포함)
```

## 6. 에러 처리·안전

- 도구 레벨: execute_tool이 예외를 `{"error"}`로 변환 — LLM 자가 회복 유도.
- 패스 레벨: run_audit이 관점 패스를 try/except로 격리 — 부분 실패 시 해당 관점만 "건너뜀" 표기.
- 루프 레벨: MAX_TURNS 상한.
- 경로: 지식/프롬프트 파일 접근은 `_safe_path`로 루트 제한.
- 컨텍스트: query_events MAX_ROWS 제한 + 압축 행 포맷(이벤트 1건=1줄).
