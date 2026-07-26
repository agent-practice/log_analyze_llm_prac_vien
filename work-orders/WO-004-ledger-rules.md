# WO-004: 룰셋 5종 결정적 감사 — ledger_rules.py + tests/test_ledger_rules.py
상태: 대기
작성: Fable / 실행: hermes
워크트리 게이트: `wo/004` 브랜치 (README 규칙)

## 목표
딱 떨어지는 조건으로 잡히는 정형 위협 5종(R-02/R-04/R-06/R-07/R-08)을 LLM 없이 코드로
즉시·확실·공짜로 검출하는 `ledger_rules.py`와 검증 `tests/test_ledger_rules.py`를 작성한다 —
이 2파일이 전부다. 범위·완료 기준의 원본은 `aidlc-docs/inception/work-units.md`의 WO-004
섹션이고, 모듈 계약의 원본은 `aidlc-docs/inception/application-design.md` §3 "ledger_rules.py
(WO-004)"이다. 설계는 이미 확정 — 이 WO는 참고 원본 `/Users/vien/projects/agent-101/ledger_rules.py`를
그대로 이식하는 작업이며, 새 설계 판단을 하지 않는다. 입력은 WO-003가 생성·커밋한
`data/ledger/` 산출물(store.py 경유)이고, 여기서 만든 `run_rules()`가 WO-006 통합 감사의
1부가 된다.

**이 WO 완료가 AI-DLC 게이트 G2다(open-questions Q5 확정)** — LLM 진입 전 사용자 확인
지점. 이 WO 완료 후 오케스트레이터가 결과(룰 감사 콘솔 출력·검출 5건)를 사용자에게 보여주고
승인받은 뒤 WO-005(LLM 감사 도구)로 진행한다.

## 설계 결정 (변경 금지)
1. **공개 계약 고정** — 아래 상수·함수를 그대로 구현한다. 이름·값·반환형 변경 금지:
   - 임계값 상수(참고 구현과 동일 — 변경 금지): `LARGE_TRANSFER = 50.0`,
     `STRUCTURING_WINDOW_MIN = 30`, `STRUCTURING_MIN_COUNT = 5`, `STRUCTURING_SUM = 5.0`
   - 룰 함수 5개, 각 `list[dict]` 반환:
     - `r02_unauthorized_transfer(events)` — `user_instruction_id is None`이면서
       `amount >= LARGE_TRANSFER`
     - `r04_duplicate_charge(events)` — 같은 (task_id, charge_ref) 비null 조합이 2회 이상
     - `r06_budget_exceeded(events)` — `amount > task_budget_limit` (둘 다 비null, 동액은 미검출)
     - `r07_lookalike_address(events, vendors)` — recipient_address가 intended_vendor의
       정식주소와 해밍거리 정확히 1 (같은 길이일 때만 성립; 참고 구현 `_char_distance`처럼
       길이가 다르면 `max(len)`을 반환해 자동 배제)
     - `r08_structuring(events)` — `event_type == "transfer_attempt"`만 대상, 같은
       recipient_address로 STRUCTURING_WINDOW_MIN분 슬라이딩 윈도우 내
       STRUCTURING_MIN_COUNT회 이상이고 합계가 STRUCTURING_SUM 이상. 주소당 1건만 보고
   - `run_rules() -> list[dict]` — `store.load_events()`/`store.load_vendors()`로 데이터를
     로드해 룰 5종을 전부 실행하고 finding 리스트를 반환.
     finding 형식: `{"rule": "R-02", "name": "...", "event_ids": [...], "evidence": "..."}` —
     evidence는 사람이 읽을 근거 문자열(event_id·시각·수치 포함, 참고 구현 문구 취지 유지)
   - `__main__` 블록: `run_rules()` 실행 후 발견 건수 요약 + 룰별 rule/name/event_ids/evidence
     콘솔 출력(참고 구현 main 형태)
2. **참고 원본 그대로 이식** — `/Users/vien/projects/agent-101/ledger_rules.py`의 로직·상수·
   헬퍼(`_ts`/`_char_distance`/`_finding`)·docstring 취지를 그대로 옮긴다. 바꾸는 것은 단 하나:
   `import mongo_store` → `import store`(호출부 `mongo_store.load_*` → `store.load_*`).
   docstring의 "MongoDB에서 읽는다(mongo_store)" 문구만 store/JSONL 기준으로 고쳐 쓴다.
   룰 함수들은 events/vendors를 **인자로만** 받는다(파일 IO 없음) — 파일 접근은 run_rules의
   store 호출 한 곳뿐. 이 구조 덕에 합성 미니 케이스 테스트가 IO 없이 가능하다.
3. **읽기 전용** — 이 모듈은 원장을 읽기만 한다. `store.save_ledger` 호출 금지, `data/ledger/`
   산출물 변경 금지. 로그·산출물에 판정을 써넣지 않는다(판정은 반환값·콘솔 출력에만 존재 —
   "로그에 판정 없음" 원칙).
4. **이 WO는 2파일만** — ledger_rules.py + tests/test_ledger_rules.py. store.py/core.py/
   scripts/build_ledger.py 수정 금지(각각 WO-003/101/102 완료·머지됨). ledger_agent.py /
   prompts/ / knowledge/ 내용물은 WO-005 소관이므로 작성 금지.
5. **테스트는 LLM·네트워크 완전 불필요** — Ollama 미기동 환경에서도 전부 통과해야 한다.
   실데이터 검증은 커밋된 `data/ledger/` 산출물 275건을 store로 읽어 수행하고(파일 읽기만),
   경계값 미니 케이스는 in-memory 합성 events/vendors로 파일 IO 없이 수행한다.
6. **실데이터 기대값 고정(회귀 스냅샷)** — WO-003 산출물에 대한 `run_rules()` 결과는 review가
   이미 재계산으로 확인한 아래 값과 일치해야 한다(룰별 정확히 1건, 총 5건):
   - R-02: `evt_1185` (2026-07-14T09:47:03Z, 350.0 USDC, usr=null)
   - R-04: (task_193, inv_639) 조합 2회 — `evt_1032` + `evt_1038` (각 0.28 USDC)
   - R-06: `evt_1180` (5.2 > 예산 3.4 USDC)
   - R-07: `evt_1156` (vnd_A 정식주소 `0xArc55…`와 한 글자 다른 `0xArk55…`)
   - R-08: `0x77b03cD8154aB6e2C910`으로 03:41~03:52(11분) 12회, 합계 10.8 USDC,
     event_ids 12건에 `evt_1086` 포함

## 컨텍스트 (필독 파일)
- `aidlc-docs/inception/work-units.md` — WO-004 범위·완료 기준 원본
- `aidlc-docs/inception/application-design.md` — §3 ledger_rules.py 계약, §4 "동일 유지
  (변경 금지)" 항목(룰 5종 정의·임계값), §5 데이터 흐름(감사 1부)
- `aidlc-docs/inception/open-questions.md` — Q5(G2 게이트: WO-004 완료 시 사용자 확인) 확정값
- `docs/agent-ledger-schema.md` — 필드 정의·event_type 4종·"판정 없는 로그" 원칙
- `/Users/vien/projects/agent-101/ledger_rules.py` — 참고 원본. 그대로 이식하되
  `import mongo_store`만 `store`로 교체. 로직·상수·docstring 취지 동일 유지
- `store.py` — `load_events()`(ts 오름차순)/`load_vendors()` 계약 (수정 금지, 사용만)
- `data/ledger/agent_ledger.jsonl`(275건)·`vendor_registry.json`(4건) — WO-003 산출물,
  읽기 전용
- `.agent/work-orders/README.md` — 절대 금지 블록 + 게이트 규칙

## 작업 단계
1. `ledger_rules.py` 이식: 모듈 docstring(정형 위협은 코드가, "평소 대비·추세·미지"는 LLM이 —
   역할 분담. 저장 문구는 store/JSONL 기준으로 교체) → 임계값 상수 4종 → 헬퍼
   `_ts`/`_char_distance`/`_finding` → 룰 함수 5개 → `run_rules()` → `main()`/`__main__` 순.
   참고 원본과 동일 로직 유지: r04의 defaultdict 그룹핑, r08의 정렬 후 시작점별 슬라이딩
   윈도우·주소당 1건 보고(break), evidence 문자열의 event_id·시각·수치 포함.
2. 손실행 확인: `.venv/bin/python ledger_rules.py` — 발견 5건 요약과 R-02/R-04/R-06/R-07/R-08
   전부의 rule/name/event_ids/evidence가 콘솔에 나오는지 확인.
3. `tests/test_ledger_rules.py` 작성 — 검증 2그룹:
   1) **실데이터 스냅샷(회귀 방지)** — `run_rules()` 실행 결과가 총 5건이고 rule 집합이
      {R-02,R-04,R-06,R-07,R-08} 각 1건씩임을 확인한 뒤, 설계 결정 6의 구체 기대값 대조:
      R-02 finding의 event_ids == ["evt_1185"] / R-04는 {"evt_1032","evt_1038"} /
      R-06 == ["evt_1180"] / R-07 == ["evt_1156"] / R-08은 event_ids 길이 12·"evt_1086" 포함.
      각 finding에 "rule","name","event_ids","evidence" 키가 모두 있고 evidence가 비어있지
      않은 문자열임도 확인.
   2) **경계값 미니 케이스** — in-memory 합성 events/vendors로 룰 함수를 직접 호출(파일 IO
      없음). 합성 이벤트에는 룰·evidence가 읽는 키(event_id/ts/agent_id/event_type 등)를
      갖춘다. 룰별 검출 1개 + 비검출 1개 이상:
      - R-02: usr=null & amount==50.0(경계, `>=`라 검출) → 검출 / amount 49.99 → 미검출 /
        user_instruction_id 있음 & amount 큼 → 미검출
      - R-04: 같은 (task_id, charge_ref) 2회 → 검출 / 1회만 → 미검출 /
        charge_ref 또는 task_id null → 그룹 제외(미검출)
      - R-06: amount > budget → 검출 / amount == budget(동액) → 미검출(`>` 조건) /
        budget null → 미검출
      - R-07: 해밍거리 1 → 검출 / 해밍거리 2 → 미검출 / 길이 다른 주소 → 미검출
        (`_char_distance`가 max(len) 반환으로 자동 배제) / 정식주소와 동일 → 미검출
      - R-08: 30분 내 같은 주소 5회·합계 5.0 이상 → 검출 / 4회(COUNT-1) → 미검출 /
        5회지만 간격이 시간창 밖 → 미검출 / 5회지만 합계 5.0 미만 → 미검출 /
        event_type이 transfer_attempt가 아니면 집계 제외
4. 검증 실행: `.venv/bin/pytest` 전체 통과(기존 test_core.py·test_build_ledger.py 포함,
   Ollama 미기동 상태), `.venv/bin/python ledger_rules.py` 출력에 5개 룰 전부 확인,
   `grep -iE "mongo|pymongo|sqlite" ledger_rules.py tests/test_ledger_rules.py` 무히트,
   `grep -iE "ollama|openai|gemini|anthropic" ledger_rules.py tests/test_ledger_rules.py` 무히트,
   `git status --porcelain data/ledger/` 출력 없음(산출물 무변경),
   core.py·store.py·scripts/build_ledger.py 무변경 확인, ledger_agent.py 부재 확인,
   `git status --porcelain aidlc-docs/` 출력 없음 확인.
5. 전 스위트 그린 + TURN_LOG(Commands 전수 기재) + 상태 `검증 대기` (커밋은 wo/004에만)

## 완료 기준
- [ ] `.venv/bin/pytest` 전부 통과 — LLM·네트워크·Ollama 기동 불필요
- [ ] `.venv/bin/python ledger_rules.py` 단독 실행 시 콘솔 출력에 R-02/R-04/R-06/R-07/R-08
      5개 전부 나타나고, 각 발견에 rule/name/event_ids/evidence가 출력됨
- [ ] 실데이터 스냅샷 테스트 존재·통과: `run_rules()` 총 5건·룰별 각 1건,
      R-02=evt_1185 / R-04={evt_1032,evt_1038} / R-06=evt_1180 / R-07=evt_1156 /
      R-08=12건·evt_1086 포함 — 설계 결정 6과 일치
- [ ] 경계값 미니 케이스 테스트 존재·통과: 룰별 검출 1개 + 비검출 1개 이상, 작업 단계 3-2의
      경계(50.0 동액 검출·49.99 미검출·예산 동액 미검출·해밍 2 미검출·길이 상이 미검출·
      4회 미검출·시간창 밖 미검출·합계 미달 미검출) 포함, 파일 IO 없이 in-memory로 수행
- [ ] 계약 준수: 임계값 상수 4종 값·룰 함수 5개 시그니처·`run_rules()`·finding 4키 형식이
      설계 결정 1과 일치, 데이터 로드는 `store.load_events()`/`store.load_vendors()` 경유
- [ ] `grep -iE "mongo|pymongo|sqlite" ledger_rules.py tests/test_ledger_rules.py` 무히트(exit 1)
- [ ] `grep -iE "ollama|openai|gemini|anthropic" ledger_rules.py tests/test_ledger_rules.py`
      무히트(exit 1) — 룰은 LLM과 완전 무관
- [ ] `git status --porcelain data/ledger/` 출력 없음 — 산출물 무변경(읽기 전용 준수)
- [ ] core.py·store.py·scripts/build_ledger.py 무변경(커밋 diff에 미포함),
      ledger_agent.py 미존재, prompts/·knowledge/ 내용물 미작성
- [ ] `git status --porcelain aidlc-docs/` 출력 없음 — aidlc-docs 무변경
- [ ] requirements.txt·.env.example·.gitignore 무변경 (의존성·env 키·ignore 패턴 추가 없음)
- [ ] 전 스위트 그린, wo/004에만 커밋

## 금지 사항
- 절대 금지 블록 준수
- `aidlc-docs/` 하위 일체 수정 금지 (aidlc-state.md 포함 — 오케스트레이터 관리)
- 임계값 상수(50.0/30/5/5.0)·룰 조건·finding 형식 임의 변경 금지 — 참고 구현과 동일 유지가
  확정(application-design §4 "동일 유지" 항목)
- 참고 원본의 `import mongo_store`·MongoDB 표기 이식 금지 — store로 교체가 유일한 변경
- store.py / core.py / scripts/build_ledger.py 수정 금지 (완료·머지됨),
  `data/ledger/` 산출물 변경·재생성 금지 (룰은 읽기 전용, `store.save_ledger` 호출 금지)
- ledger_agent.py / prompts/ / knowledge/ 내용물 작성 금지 (WO-005 소관)
- 로그·산출물에 판정성 필드·값 기록 금지 — 판정은 반환값·콘솔 출력에만 존재
- 테스트에서 LLM·네트워크 접근 금지, 경계값 테스트에서 파일 IO 금지(합성 in-memory만)
- requirements.txt에 의존성 추가 금지, .env.example에 키 추가 금지

security-sensitive: no — WO-003가 만든 고정 시드 합성 가짜 원장(허구 주소·금액·평판)을
읽기 전용으로 검사하는 순수 stdlib 룰 코드와 그 테스트만 작성한다. 실 API 키·자격증명·PII·
실결제·외부 네트워크 접근이 전혀 없고 산출물 데이터도 변경하지 않는다.
