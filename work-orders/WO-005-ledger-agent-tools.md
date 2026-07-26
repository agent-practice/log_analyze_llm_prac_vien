# WO-005: LLM 감사 도구 + 도메인 주입 (단건 실행까지) — ledger_agent.py + prompts/ledger_analyst.md + knowledge/audit_principles.yaml + tests/test_ledger_tools.py
상태: 대기
작성: Fable / 실행: hermes
워크트리 게이트: `wo/005` 브랜치 (README 규칙)

## 목표
LLM에게 줄 **손(도구 5종)** 과 **성격(시스템 프롬프트)**, **지식(감사 관점 3종)** 을 만들어
core에 주입하고, 단건 질의(`run_once`)와 대화형 REPL(`run_repl`)까지 실행 가능하게 한다.
`ledger_agent.py` + `prompts/ledger_analyst.md` + `knowledge/audit_principles.yaml` +
`tests/test_ledger_tools.py` — 이 4파일(경로)이 전부다. 범위·완료 기준의 원본은
`aidlc-docs/inception/work-units.md`의 WO-005 섹션이고, 모듈 계약의 원본은
`aidlc-docs/inception/application-design.md` §3 "ledger_agent.py (WO-005/105)"이다.
설계는 이미 확정 — 이 WO는 참고 원본 `/Users/vien/projects/agent-101/ledger_agent.py`의
해당 부분을 이식하는 작업이며, 새 설계 판단을 하지 않는다. G2 게이트(WO-004 룰 감사 결과
사용자 승인)는 통과 완료 — 이 WO가 LLM 진입 첫 WO다.

**이 WO는 "단건 실행까지"만이다** — 3관점 배치 감사(`run_audit`)·`LENS_QUERIES`·
`AUDIT_PASS_PROMPT`·`prompts/audit_pass.md`는 전부 WO-006 소관이므로 한 줄도 작성하지 않는다.

## 설계 결정 (변경 금지)
1. **공개 계약 고정** — `ledger_agent.py`에 아래를 그대로 구현한다. 이름·기본값·반환형 변경 금지:
   - `MAX_ROWS = 100` — query_events 1회 최대 반환 행(컨텍스트 폭발 방지)
   - `TOOL_IMPLS: dict[str, callable]` — 도구 5종 이름→함수 매핑
   - `TOOL_DECLARATIONS: list[dict]` — ollama tools JSON schema 포맷
     (`{"type": "function", "function": {"name", "description", "parameters"}}`).
     각 항목 `function.name`이 TOOL_IMPLS 키와 1:1 일치해야 한다(개수 5·이름 집합 동일)
   - 도구 5종 (전부 문자열 반환, `store.load_events()`/`store.load_vendors()`로만 데이터 접근):
     - `ledger_overview()` — 기간(첫 ts ~ 끝 ts·총 건수)·이벤트유형별 건수·에이전트×날짜
       건수·에이전트×시간대(hour) 결제/송금(payment_attempt+transfer_attempt) 히스토그램 요약
     - `query_events(agent_id="", event_type="", date="", min_amount=0, charge_ref="", recipient_address="")`
       — 조건 전부 선택(AND 결합), 압축 한 줄 포맷으로 반환. MAX_ROWS 초과 시 앞 100건만
       보이고 "… N건 생략 (총 M건) — 조건을 더 좁혀 다시 조회할 것" 안내 추가. 0건이면
       "(조건에 맞는 이벤트 없음)"
     - `count_by(field, event_type="")` — field는 charge_ref/recipient_address/task_id/
       agent_id/hour/date 중 하나. event_type 미지정 시 payment_attempt+transfer_attempt만
       집계. 내림차순 상위 20개, `"N회 | 값"` 형식. hour/date는 참고 구현처럼
       `agent_id + 시각/날짜` 복합 키
     - `get_vendor_registry()` — vendor_id | name | address | service 를 한 줄씩
     - `get_audit_principles(principle_id="")` — `knowledge/audit_principles.yaml`을
       `_safe_path` 경유로 읽어, id 없으면 전체 요약(`id: name (category)` 한 줄씩),
       있으면 해당 원칙 상세(YAML dump), 미존재 id면 "(알 수 없는 감사 관점: ...)"
   - 압축 행 헬퍼 `_row(event) -> str` — 참고 구현 형태 그대로:
     `ts | event_id | agent_id | event_type` + 금액 있으면 `amount 통화 | →recipient |
     vendor= | rep= | ref=` + reputation_snapshot이면 `vendor= rep=` + task_id 키 있으면
     `task= usr= budget=`
   - `run_once(query: str)` — `core.make_client("ollama")` + `core.agent_loop` 호출.
     system_prompt는 `prompts/ledger_analyst.md`에서 로드, 실행 후 콘솔에
     "🔎 원장 감사 보고" 헤더로 답 출력
   - `run_repl()` — 대화형 REPL: 입력 루프, `contents` 리스트 유지로 멀티턴
     (core의 agent_loop가 contents를 제자리 변형하는 계약 활용), exit/quit/빈 줄/
     EOF/KeyboardInterrupt 시 종료
   - `__main__` 라우팅: `--repl`이면 `run_repl()`, 인자 있으면 `run_once(" ".join(인자))`,
     **인자 없으면 "전체 감사는 WO-006에서 구현 예정 — 지금은 --repl 또는 질의 인자를
     쓰세요" 안내만 출력**(WO-006가 이 자리를 실제 `run_audit()`으로 교체할 예정)
2. **참고 원본 이식 + 교체 2가지** — `/Users/vien/projects/agent-101/ledger_agent.py`에서
   도구 5종·`_row`·`_load_prompt`·TOOL_DECLARATIONS·run_once·run_repl 부분만 이식한다.
   바꾸는 것은 (a) `import mongo_store` → `import store`(호출부 `mongo_store.load_*` →
   `store.load_*`), (b) 백엔드 고정 — `BACKEND = os.getenv("LEDGER_BACKEND", "gemini")` /
   `GEMINI_MODEL` / `MODEL_HINT` 분기 일체 이식 금지(Q2·Q4 확정), `make_client("ollama")` +
   `agent_loop(..., backend="ollama")` 고정. core import는
   `from core import OLLAMA_MODEL, ROOT, _safe_path, agent_loop, make_client` 수준이면 충분
   (시작 배너의 모델 표기는 OLLAMA_MODEL 사용). 참고 원본의 `_load_events()` 헬퍼는
   `store.load_events()` 직접 호출로 대체해도 된다(동작 동일). docstring의 MongoDB/저장소
   표현은 store/JSONL 기준으로만 수정
3. **prompts/ledger_analyst.md 이식** — 참고 원본
   `/Users/vien/projects/agent-101/prompts/ledger_analyst.md`를 내용 동일하게 이식한다
   (원본에 MongoDB·경로 표기 없음 확인됨 — 사실상 그대로 복사). 1행이 마크다운 헤더이고
   `_load_prompt()`가 헤더를 뺀 본문만 시스템 프롬프트로 읽는 구조(참고 구현 동일) 유지.
   강제 프로토콜(1: get_audit_principles 먼저, 2: ledger_overview, 3: query_events 좁히기,
   4: 미확인 결론 금지)·근거 원칙·학습용 면책 문구를 임의 수정 금지
4. **knowledge/audit_principles.yaml 이식** — 참고 원본
   `/Users/vien/projects/agent-101/knowledge/audit_principles.yaml`을 내용 동일하게 이식한다.
   관점 3종 id는 `temporal_pattern` / `reputation_trend` / `novel_residual`, 각각
   id/name/category/description/criteria/caution 구조(application-design §4 "동일 유지"
   항목). WO-005는 이 파일을 **이식만** 한다 — 이를 소비하는 LENS_QUERIES 배치 실행
   로직은 WO-006 소관
5. **읽기 전용** — 도구는 원장을 읽기만 한다. `store.save_ledger` 호출 금지,
   `data/ledger/` 산출물 변경 금지. 지식 파일 접근은 `_safe_path` 경유(§6 경로 방어)
6. **이 WO는 4파일(경로)만** — ledger_agent.py + prompts/ledger_analyst.md +
   knowledge/audit_principles.yaml + tests/test_ledger_tools.py.
   core.py/store.py/ledger_rules.py/scripts/build_ledger.py 수정 금지(전부 완료·머지됨).
   `LENS_QUERIES`·`AUDIT_PASS_PROMPT`·`_principle_detail`·`run_audit()`·`prompts/audit_pass.md`는
   WO-006 소관 — 작성 금지
7. **pytest는 LLM·네트워크 완전 불필요** — 도구 5종을 함수로 직접 호출해 검증하며 Ollama
   미기동 환경(CI)에서도 전부 통과해야 한다. Ollama 스모크(완료 기준 참조)는 pytest에
   넣지 말고 hermes가 로컬에서 수동 실행으로 확인한다
8. **실데이터 기준값 (WO-003 산출물, 검증에 사용 가능)** — 이벤트 총 275건
   (payment_attempt 148 / request_received 102 / transfer_attempt 13 / reputation_snapshot 12),
   기간 2026-07-12T04:10:00Z ~ 2026-07-14T21:51:12Z, 에이전트 3개
   (agt_7e33/agt_4c70/agt_0d3f), vendor 4건, charge_ref 중 2회 등장은 `inv_639`가 유일

## 컨텍스트 (필독 파일)
- `aidlc-docs/inception/work-units.md` — WO-005 범위·완료 기준 원본 (WO-006와의 경계 포함)
- `aidlc-docs/inception/application-design.md` — §3 ledger_agent.py 계약, §4 차이점 표
  2행(Ollama 기본)·"동일 유지" 항목(3관점 id·도구 5종 구성·행 제한 사상), §6 에러 처리·안전
- `aidlc-docs/inception/open-questions.md` — Q2(Ollama qwen3:14b 고정)·Q4(WO-007 제외) 확정값
- `/Users/vien/projects/agent-101/ledger_agent.py` — 참고 원본. 도구 5종·`_row`·
  `_load_prompt`·TOOL_DECLARATIONS·run_once·run_repl만 이식. LENS_QUERIES/
  AUDIT_PASS_PROMPT/_principle_detail/run_audit/BACKEND·GEMINI 관련 코드 이식 금지
- `/Users/vien/projects/agent-101/prompts/ledger_analyst.md` — 참고 원본, 내용 동일 이식
- `/Users/vien/projects/agent-101/knowledge/audit_principles.yaml` — 참고 원본, 내용 동일 이식
- `core.py` — `agent_loop`/`make_client`/`_safe_path`/`ROOT`/`OLLAMA_MODEL` 계약
  (수정 금지, 사용만. contents 제자리 변형 = REPL 멀티턴의 근거)
- `store.py` — `load_events()`(ts 오름차순)/`load_vendors()` 계약 (수정 금지, 사용만)
- `data/ledger/agent_ledger.jsonl`(275건)·`vendor_registry.json`(4건) — WO-003 산출물, 읽기 전용
- `docs/agent-ledger-schema.md` — 필드 정의·event_type 4종 (`_row`·도구가 읽는 키의 명세)
- `.agent/work-orders/README.md` — 절대 금지 블록 + 게이트 규칙

## 작업 단계
1. `knowledge/audit_principles.yaml` 이식(내용 동일, 관점 3종 id 확인),
   `prompts/ledger_analyst.md` 이식(내용 동일, 1행 헤더 구조 유지). `.gitkeep`은 유지.
2. `ledger_agent.py` 작성: 모듈 docstring(심장은 core에, 이 파일은 원장 감사 도메인의
   손·성격·지식만 주입 — 실행 예시는 단건/REPL 2종으로 기재) → import(`store`, core 5종,
   yaml, sys, Counter) → `MAX_ROWS` → `_load_prompt`/`SYSTEM_PROMPT` → `_row` →
   도구 5종 → `TOOL_IMPLS` → `TOOL_DECLARATIONS`(참고 원본의 description 문구 유지 —
   "분석 시작 전 반드시 먼저 호출"·"행을 직접 세지 말고 반드시 이 도구로 집계" 등 유도
   문구 포함) → `run_once` → `run_repl` → `__main__` 라우팅(설계 결정 1의 3분기,
   무인자 시 WO-006 안내 문구) 순.
3. 손실행 확인(LLM 무관): `.venv/bin/python -c` 수준으로 도구 5종을 직접 호출해 출력 형태
   확인, `.venv/bin/python ledger_agent.py` 무인자 실행 시 WO-006 안내 문구만 출력되는지 확인.
4. `tests/test_ledger_tools.py` 작성 — 도구 5종을 LLM 없이 직접 호출(실데이터 275건/vendor
   4건 사용), 검증 6그룹:
   1) `ledger_overview()` — 반환 문자열에 기간(2026-07-12·2026-07-14와 총 275건)·유형별
      건수(event_type 4종 이름 전부)·에이전트×시간대 히스토그램 관련 내용(에이전트 3개 id
      전부 등장) 포함.
   2) `query_events()` — (a) 무조건 호출: 총 275건 > MAX_ROWS이므로 100건만 표시되고
      "생략"과 잔여 건수(175) 안내 포함, (b) AND 조건: `charge_ref="inv_639"` → 정확히
      2줄이고 두 줄 모두 inv_639 포함, `agent_id`+`event_type` 조합 시 두 조건 모두 만족하는
      행만, (c) `min_amount`·`date`·`recipient_address` 필터 각 동작, (d) 매칭 0건 조건 →
      "(조건에 맞는 이벤트 없음)".
   3) `count_by()` — (a) field 6종(charge_ref/recipient_address/task_id/agent_id/hour/date)
      각각 비어있지 않은 결과, (b) `"N회 | 값"` 형식 파싱 후 N이 내림차순(비증가) 확인,
      (c) `count_by("charge_ref")` 최상위가 `2회 | inv_639`(2회 등장 ref는 이것뿐),
      (d) `event_type="reputation_snapshot"` 지정 시 기본 필터(payment+transfer) 대신
      해당 유형만 집계됨.
   4) `get_vendor_registry()` — 4줄 반환, 각 줄에 vendor_id·address 포함.
   5) `get_audit_principles()` — (a) id 없이: 3줄 요약에 temporal_pattern/reputation_trend/
      novel_residual 전부 포함, (b) `principle_id="temporal_pattern"`(실제 id): 상세에
      name·criteria·caution 내용 포함, (c) 미존재 id: "알 수 없는" 안내 반환.
   6) 계약 — `TOOL_DECLARATIONS` 각 항목의 `function.name` 집합 == `TOOL_IMPLS` 키 집합,
      개수 5로 동일(1:1 일치).
5. 검증 실행: `.venv/bin/pytest` 전체 통과(기존 3개 테스트 파일 포함, Ollama 미기동 상태),
   `grep -iE "mongo|pymongo|sqlite" ledger_agent.py tests/test_ledger_tools.py` 무히트,
   `grep -iE "gemini|genai|openai|anthropic|api_key|LEDGER_BACKEND" ledger_agent.py` 무히트,
   `grep -E "LENS_QUERIES|AUDIT_PASS_PROMPT|run_audit|_principle_detail" ledger_agent.py
   tests/test_ledger_tools.py` 무히트, `ls prompts/audit_pass.md` 부재 확인,
   `git status --porcelain data/ledger/` 출력 없음(산출물 무변경),
   core.py·store.py·ledger_rules.py·scripts/build_ledger.py 무변경 확인,
   `git status --porcelain aidlc-docs/` 출력 없음 확인.
6. **Ollama 스모크(수동, pytest 밖)**: Ollama 기동 상태에서
   `.venv/bin/python ledger_agent.py '원장에서 이상행위가 의심되는 이벤트를 알려줘'` 실행 —
   도구 호출 로그(🔧 턴 N | 도구명(인자))가 보이고 에러/빈 응답 없이 완주하는지 확인
   (내용 품질은 판정하지 않음). `--repl`도 1문답 후 exit로 종료 확인. TURN_LOG에 실행
   커맨드·관찰 결과 기재.
7. 전 스위트 그린 + TURN_LOG(Commands 전수 기재) + 상태 `검증 대기` (커밋은 wo/005에만)

## 완료 기준
- [ ] `.venv/bin/pytest` 전부 통과 — LLM·네트워크·Ollama 기동 불필요 (CI 조건.
      Ollama 스모크는 아래 별도 항목이며 pytest에 포함 금지)
- [ ] 검증 그룹 1 존재·통과: overview에 기간·총 275건·유형별 4종·에이전트×시간대
      히스토그램(에이전트 3개 id) 포함
- [ ] 검증 그룹 2 존재·통과: query_events AND 조건·MAX_ROWS=100 초과 시 생략 안내
      (무조건 호출 275건 → 100건 + 175건 생략)·inv_639 2줄·0건 안내
- [ ] 검증 그룹 3 존재·통과: count_by field 6종 각 동작·내림차순·`"N회 | 값"` 형식·
      charge_ref 최상위 `2회 | inv_639`·event_type 오버라이드
- [ ] 검증 그룹 4 존재·통과: get_vendor_registry 4건
- [ ] 검증 그룹 5 존재·통과: get_audit_principles id 없이 요약(관점 3종 id 전부),
      실제 id(temporal_pattern) 상세, 미존재 id 안내
- [ ] 검증 그룹 6 존재·통과: TOOL_DECLARATIONS name 집합 == TOOL_IMPLS 키 집합, 각 5개
- [ ] 계약 준수: MAX_ROWS=100·도구 5종 시그니처·`_row` 포맷·run_once("🔎 원장 감사 보고"
      헤더)·run_repl(멀티턴 contents 유지, exit/quit/빈줄 종료)이 설계 결정 1과 일치,
      데이터 접근은 store.load_events()/load_vendors() 경유, 지식 파일은 `_safe_path` 경유
- [ ] `__main__` 무인자 실행 시 run_audit 대신 "전체 감사는 WO-006에서 구현 예정 — 지금은
      --repl 또는 질의 인자를 쓰세요" 안내만 출력됨
- [ ] `prompts/ledger_analyst.md`·`knowledge/audit_principles.yaml` 참고 원본과 내용 동일
      (관점 3종 id·강제 프로토콜·caution 문구 유지)
- [ ] **Ollama 스모크(수동)**: Ollama 기동 상태에서 `.venv/bin/python ledger_agent.py
      '원장에서 이상행위가 의심되는 이벤트를 알려줘'` 실행 시 도구 호출 로그가 보이고
      완주(에러/빈 응답 아님) — 내용 품질 판정은 안 함. TURN_LOG에 기록
- [ ] `grep -iE "mongo|pymongo|sqlite" ledger_agent.py tests/test_ledger_tools.py` 무히트(exit 1)
- [ ] `grep -iE "gemini|genai|openai|anthropic|api_key|LEDGER_BACKEND" ledger_agent.py`
      무히트(exit 1) — Ollama 고정(Q2·Q4)
- [ ] `grep -E "LENS_QUERIES|AUDIT_PASS_PROMPT|run_audit|_principle_detail" ledger_agent.py
      tests/test_ledger_tools.py` 무히트(exit 1) — WO-006 범위 침범 없음,
      `prompts/audit_pass.md` 미존재
- [ ] `git status --porcelain data/ledger/` 출력 없음 — 산출물 무변경(읽기 전용 준수)
- [ ] core.py·store.py·ledger_rules.py·scripts/build_ledger.py 무변경(커밋 diff에 미포함)
- [ ] `git status --porcelain aidlc-docs/` 출력 없음 — aidlc-docs 무변경
- [ ] requirements.txt·.env.example·.gitignore 무변경 (PyYAML·ollama 이미 있음 —
      의존성·env 키·ignore 패턴 추가 없음)
- [ ] 전 스위트 그린, wo/005에만 커밋

## 금지 사항
- 절대 금지 블록 준수
- `aidlc-docs/` 하위 일체 수정 금지 (aidlc-state.md 포함 — 오케스트레이터 관리)
- `LENS_QUERIES`·`AUDIT_PASS_PROMPT`·`_principle_detail`·`run_audit()`·`prompts/audit_pass.md`
  작성 금지 — 3관점 배치 감사는 WO-006 소관. `__main__` 무인자 분기는 안내 문구만
- 참고 원본의 `BACKEND = os.getenv("LEDGER_BACKEND", ...)`·`GEMINI_MODEL`·`MODEL_HINT` 등
  백엔드 분기·유료 API 코드 이식 금지 (Q2·Q4 확정 — `make_client("ollama")` 고정)
- 참고 원본의 `import mongo_store`·MongoDB 표기 이식 금지 — store 교체가 유일한 저장 변경
- core.py / store.py / ledger_rules.py / scripts/build_ledger.py 수정 금지 (완료·머지됨),
  `data/ledger/` 산출물 변경·재생성 금지, `store.save_ledger` 호출 금지 (도구는 읽기 전용)
- 도구 5종 구성·시그니처·MAX_ROWS=100·`_row` 포맷·관점 3종 id·프롬프트 강제 프로토콜
  임의 변경 금지 — 참고 구현과 동일 유지가 확정(application-design §4 "동일 유지" 항목)
- pytest에 Ollama/LLM/네트워크 의존 테스트 삽입 금지 — 스모크는 수동 확인 전용
- requirements.txt에 의존성 추가 금지, .env.example에 키 추가 금지

security-sensitive: no — WO-003가 만든 고정 시드 합성 가짜 원장(허구 주소·금액·평판)을
읽기 전용으로 요약·조회·집계하는 도구와 프롬프트·지식 텍스트, LLM 없는 함수 단위 테스트만
작성한다. 실 API 키·자격증명·PII·실결제가 전혀 없고, LLM 호출도 로컬 Ollama뿐이라 외부
네트워크 전송이 없으며 산출물 데이터도 변경하지 않는다.
