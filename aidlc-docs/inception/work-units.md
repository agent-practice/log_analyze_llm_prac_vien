# 작업 단위 분해 (fleet WO 매핑) — log_analyze_llm_prac

각 단위는 fleet WO 1건으로 발행된다: hermes 레인 구현 → review 레인이 "완료 기준"을
항목별 재실행·재검증 → 오케스트레이터 머지. 브랜치 `wo/NNN-<slug>`.
의존 순서상 순차 진행이 기본이며, WO-003와 WO-002은 상호 독립이라 병렬 가능.

---

## WO-001 — 프로젝트 스캐폴드
- **목표**: 빈 레포에 구조·의존성·환경 예시를 깐다.
- **범위**: 디렉터리 골격(prompts/ knowledge/ scripts/ data/ledger/ docs/ tests/ work-orders/),
  `requirements.txt`(ollama, python-dotenv, PyYAML, pytest), `.env.example`(OLLAMA_HOST/OLLAMA_MODEL),
  `.gitignore`(.venv, data/ledger 산출물 여부는 포함 권장 — 재현 확인용이므로 커밋), `README.md` 뼈대,
  `aidlc-docs/aidlc-state.md` 초기화, `docs/agent-ledger-schema.md` 이식(저장소 항목만 파일 기반으로 수정).
- **의존**: 없음.
- **완료 기준**:
  1. `python -m venv .venv && .venv/bin/pip install -r requirements.txt` 성공.
  2. 스키마 문서에 MongoDB 표기가 남아 있지 않고 저장 계층(store.py, JSONL) 기준으로 수정됨.
  3. README에 실행 예정 커맨드 3종(build/rules/audit) 명시.

## WO-002 — 도메인 무관 코어 루프 (core.py)
- **목표**: 에이전트의 심장 — LLM 호출→도구 실행→이력 추가→반복 루프.
- **범위**: `agent_loop / execute_tool / make_client / MAX_TURNS=15 / _safe_path`.
  ollama 백엔드만 실구현(backend 파라미터 자리만 유지). verbose 도구 호출 로그.
  `tests/test_core.py`: 가짜 클라이언트(스크립트된 응답 시퀀스)로 LLM 없이 검증.
- **의존**: WO-001.
- **완료 기준**:
  1. 테스트: 도구 요청→실행→tool 이력 추가→최종 답 반환 경로 통과.
  2. 테스트: 미등록 도구/예외 발생 도구 호출 시 `{"error": ...}`가 이력에 남고 루프 계속.
  3. 테스트: 도구만 계속 요청하는 클라이언트에서 MAX_TURNS 도달 메시지 반환.
  4. 테스트: `_safe_path("../x")` 거부.
  5. core.py에 도메인(원장/감사) 참조가 전무 — `grep -i "ledger\|audit\|vendor" core.py` 무히트.

## WO-003 — 스키마 확정 + 합성 원장 생성기 + 저장 계층
- **목표**: 판정 없는 raw 원장을 시드 고정으로 재현 생성.
- **범위**: `store.py`(save_ledger/load_events/load_vendors — JSONL+JSON),
  `scripts/build_ledger.py`(seed 42, agent 3·vendor 4·3일치·약 300건, 정상 트래픽 + 이상 8종 각 1회 은닉:
  R-02/04/06/07/08 검출용 5종 + temporal 2건(비활동 시간대, 빈도 급증)·reputation 1건),
  `tests/test_build_ledger.py`.
- **의존**: WO-001 (WO-002과 병렬 가능).
- **완료 기준**:
  1. 2회 연속 실행 산출물이 동일(diff 없음) — 재현성.
  2. 테스트: 전 이벤트에 판정성 필드/값("사기", "차단", "label", "status" 등) 부재.
  3. 테스트: 스키마 외 필드 없음, ts 오름차순, event_id 유일.
  4. 테스트: 은닉 이상 8종의 존재를 raw 사실로 확인 가능
     (예: usr=null&amount≥50 이벤트 존재, 동일 task+charge_ref 2회 존재, 해밍거리 1 주소 존재 등).
  5. vendor 레지스트리 4건 로드 가능.

## WO-004 — 룰셋 5종 (결정적 감사)
- **목표**: 정형 위협 5종을 코드로 즉시·확실히 검출.
- **범위**: `ledger_rules.py` — R-02/R-04/R-06/R-07/R-08, 임계값 상수
  (LARGE_TRANSFER=50.0 / WINDOW=30분 / COUNT≥5 / SUM≥5.0 — 참고 구현과 동일),
  `run_rules()`, `__main__` 단독 실행 출력. `tests/test_ledger_rules.py`.
- **의존**: WO-003.
- **완료 기준**:
  1. `.venv/bin/python ledger_rules.py` 실행 시 은닉 5종이 전부 검출되고 각각 rule/name/event_ids/evidence 출력.
  2. 테스트: 룰별 합성 미니 케이스로 검출·비검출(경계값 포함: 해밍거리 2는 미검출, 예산 동액은 미검출 등) 통과.
  3. 테스트: 생성 로그 대비 검출 결과 스냅샷 고정(회귀 방지).
  4. LLM/네트워크 완전 불필요로 동작.

## WO-005 — LLM 감사 도구 + 도메인 주입 (단건 실행까지)
- **목표**: LLM에게 줄 손(도구 5종)과 성격(프롬프트)·지식(관점 3종)을 만들고 코어에 주입.
- **범위**: `ledger_agent.py`의 TOOL_IMPLS/TOOL_DECLARATIONS
  (ledger_overview / query_events(MAX_ROWS=100) / count_by / get_vendor_registry / get_audit_principles),
  압축 행 포맷 `_row`, `prompts/ledger_analyst.md`, `knowledge/audit_principles.yaml`
  (temporal_pattern / reputation_trend / novel_residual — 참고 구현 관점 정의 동일 유지),
  `run_once(query)`·`run_repl()`. `tests/test_ledger_tools.py`(도구 함수 직접 호출 검증, LLM 불필요).
- **의존**: WO-002 + WO-003.
- **완료 기준**:
  1. 테스트: 도구 5종 각각 — overview에 기간·유형별·시간대 히스토그램 포함, query 조건 AND·행 제한·초과 안내,
     count_by 내림차순·field 6종, registry 4건, principles id 조회/전체 요약.
  2. 테스트: TOOL_DECLARATIONS의 name이 TOOL_IMPLS 키와 1:1 일치.
  3. Ollama 기동 상태에서 `.venv/bin/python ledger_agent.py "원장에서 이상행위를 찾아줘"` 완주 —
     도구 호출 로그가 보이고 에러/빈 응답이 아님(내용 품질은 판정하지 않음).

## WO-006 — 3관점 독립 패스 + 통합 감사 보고 (MVP 완성)
- **목표**: 룰 결과와 LLM 3관점 결과를 하나의 감사 보고로 통합.
- **범위**: `LENS_QUERIES` 3종(관점별 집중 지시 — 룰 기검출 유형 중복 보고 금지 지시 포함),
  `prompts/audit_pass.md`(배치 전용 경량 프롬프트: 질문 금지·근거 필수·0건 정직 보고·출력 형식),
  `run_audit()`(룰 1부 → 관점별 try/except 격리 패스 → 통합 출력 + 학습용 면책 문구),
  `__main__` 라우팅(무인자=통합 감사 / 인자=단건 / --repl).
- **의존**: WO-004 + WO-005.
- **완료 기준**:
  1. `.venv/bin/python ledger_agent.py` 1커맨드로 1부(룰 5건)+2부(3관점)+통합 요약 출력 완주.
  2. 격리 검증: 한 패스에 강제 예외 주입(테스트 또는 임시 조작) 시 나머지 패스·룰 결과가 보고에 보존되고 "건너뜀" 표기.
  3. temporal_pattern·reputation_trend 패스 출력에 event_id/수치 근거가 포함되는 형식 준수
     (탐지 성공 자체는 로컬 모델 비결정성상 강제하지 않되, review 레인은 도구 호출 로그로 탐사 과정 확인).
  4. novel_residual 패스가 무발견 시 "발견 0건"으로 종료하는 프롬프트 지시 확인.

## WO-007 — 백엔드 어댑터 + 탐지 채점 【범위 제외 확정】
- **상태**: **범위 제외 확정 (2026-07-26, 사용자 확정 — open-questions Q4 = (b))**. MVP는 WO-001~006로 종료한다.
- **제외 사유**: Q2에서 로컬 Ollama qwen3:14b 고정이 확정되어 유료 API 어댑터의 전제가 사라졌고,
  학습 목적상 MVP 범위로 충분하다고 사용자가 판단.
- **보존 메모 (추후 부활 시 참조)**: 원 계획 — (a) 유료 API 백엔드(예: Gemini/Anthropic) 어댑터를
  core에 추가(환경변수로만 전환), (b) 채점 스크립트: 생성기의 은닉 목록(ground truth)과 룰/LLM 발견을
  대조해 탐지율 출력. 의존: WO-006. 완료 기준이었던 것: (a) 키 없는 환경에서 기본 경로 무영향 +
  전환 시 코어/도메인 무수정, (b) 룰 5종 채점 자동 판정, LLM 3종은 event_id 매칭 기준 리포트.

---

## 순서·병렬성 요약

| WO | 의존 | LLM 필요 | 병렬 가능 |
|---|---|---|---|
| 001 | - | X | - |
| 002 | 001 | X | 003과 병렬 |
| 003 | 001 | X | 002와 병렬 |
| 004 | 003 | X | 005와 병렬(둘 다 003 이후) |
| 005 | 002,003 | 스모크만 | 004와 병렬 |
| 006 | 004,005 | O | - |
| 007 | — | — | **제외** (2026-07-26, Q4 확정) |
