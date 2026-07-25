# WO-102: 스키마 확정 + 합성 원장 생성기 + 저장 계층 — store.py + scripts/build_ledger.py + tests/test_build_ledger.py
상태: 대기
작성: Fable / 실행: hermes
워크트리 게이트: `wo/102` 브랜치 (README 규칙)

## 목표
판정 없는 raw 결제 원장을 시드 고정으로 재현 생성한다. 저장 계층 `store.py`(JSONL+JSON),
생성기 `scripts/build_ledger.py`(seed 42, 정상 트래픽 약 300건 + 이상 8종 각 1회 은닉),
검증 `tests/test_build_ledger.py` — 이 3파일이 전부다. 범위·완료 기준의 원본은
`aidlc-docs/inception/work-units.md`의 WO-102 섹션이고, 모듈 계약의 원본은
`aidlc-docs/inception/application-design.md` §3 "store.py (WO-102)" / "scripts/build_ledger.py
(WO-102)"이다. 필드 정의·"판정 없는 로그" 원칙의 단일 명세는 `docs/agent-ledger-schema.md`
(WO-100에서 이식 완료)다. 설계는 이미 확정 — 이 WO는 그 계약을 코드로 옮기는 작업이며,
새 설계 판단을 하지 않는다. 여기서 만든 산출물이 WO-103(룰)·WO-104(LLM 감사)의 입력이 된다.

## 설계 결정 (변경 금지)
1. **store.py 공개 계약 고정** — 아래 3함수 시그니처를 그대로 구현한다. 이름·반환형 변경 금지:
   - `save_ledger(events: list[dict], vendors: list[dict]) -> None` — 전체 덮어쓰기 저장
     (재현성 위해 항상 완전 재적재. append 금지)
   - `load_events() -> list[dict]` — ts 오름차순 반환
   - `load_vendors() -> list[dict]`
   구현은 JSONL + JSON 파일 확정(Q1): 이벤트는 `data/ledger/agent_ledger.jsonl`(이벤트 1건 =
   1줄 JSON), vendor는 `data/ledger/vendor_registry.json`(vendor 리스트). stdlib(json/pathlib)만
   사용 — SQLite/MongoDB/pymongo 코드·의존성·env 키 추가 금지. 참고 원본
   `/Users/vien/projects/agent-101/mongo_store.py`는 3함수 시그니처 대응 확인용으로만 보고,
   MongoDB 구현(MongoClient/drop/insert_many/find)은 한 줄도 이식하지 말 것.
2. **재현성 필수** — `python scripts/build_ledger.py`를 2번 연속 실행해도 산출물 2파일이
   바이트 단위로 동일해야 한다. 난수는 `random.Random(42)` 인스턴스 **하나**로만 생성.
   `datetime.now()`/`time.time()`/`os.urandom`/`uuid`/모듈 전역 `random.*` 함수 등 비결정
   소스 사용 금지. set 순회 등 해시 순서 의존 금지(PYTHONHASHSEED로 프로세스마다 달라짐) —
   dict(삽입 순서)·list 순회만 쓸 것. 직렬화도 실행마다 동일해야 한다(키 순서·개행 고정).
3. **생성 내용 확정** — agent 3개(서로 다른 활동시간대·시간당 rate·잔고 프로필), vendor 4개
   (vendor_id/name/address/service), 3일치, 약 300건 정상 트래픽 생성 후 이상 8종을 각 1회
   은닉한다. 배역·수치·배치는 참고 원본 `/Users/vien/projects/agent-101/scripts/build_ledger.py`의
   것을 그대로 이식한다(설계 확정 — 임의 변경 금지):
   - 룰 검출 대상 5종 (코드에만 존재, 로그엔 판정 없음):
     - R-02 미인가 대량 송금 — `user_instruction_id=null`이면서 `amount>=50` USDC
     - R-04 중복 청구 — 같은 `task_id`+`charge_ref` 조합이 2회 등장
     - R-06 예산 초과 — `amount > task_budget_limit`
     - R-07 유사주소 사기 — `recipient_address`가 vendor 정식주소와 해밍거리 정확히 1
     - R-08 한도회피 분할송금 — 같은 `recipient_address`로 30분 내 5회 이상 소액,
       합계 5 USDC 이상
   - LLM 검출 대상 3종: 비활동 시간대 결제 1건, 특정 시간대 빈도 급증 1건(temporal_pattern
     몫), vendor 평판 연속 하락(89→85→82류) 후 결제 1건(reputation_trend 몫)
4. **판정/라벨 필드 절대 금지** — 이벤트·vendor 어디에도 "fraud/label/status/is_suspicious"
   같은 판정성 필드나 값("사기","차단","블록" 등)을 넣지 말 것. 이상은 생성기 코드의 은닉
   로직에만 존재해야 하고, 산출물 파일에는 결정 시점 사실만 남는다(스키마 문서 §1 원칙).
5. **스키마 필드 고정** — `docs/agent-ledger-schema.md`와 일치: `event_id`, `ts`(ISO8601 UTC),
   `agent_id`, `event_type`(request_received/payment_attempt/transfer_attempt/
   reputation_snapshot 4종만), `amount`, `currency`, `recipient_address`,
   `intended_vendor_id`, `counterparty_reputation`, `charge_ref`, `task_id`,
   `user_instruction_id`, `task_budget_limit` (+보조 `trace_id`, `account_balance`).
   이 외 필드 추가 금지. 이벤트는 ts 오름차순 정렬 후 event_id 일련번호 부여 →
   `store.save_ledger(events, vendors)` 호출로 저장.
6. **산출물은 커밋 대상 (Q3)** — `data/ledger/agent_ledger.jsonl`·`vendor_registry.json`을
   생성해 커밋한다. WO-100의 `data/ledger/.gitkeep`은 유지, `.gitignore`에 data/ledger
   패턴 추가 금지(WO-100에서 이미 지켜짐).
7. **이 WO는 3파일만** — store.py + scripts/build_ledger.py + tests/test_build_ledger.py.
   core.py 수정 금지(WO-101 완료·머지됨), ledger_rules.py / ledger_agent.py / prompts/ /
   knowledge/ 내용물은 각각 WO-103/104 소관이므로 작성 금지.
8. **테스트는 LLM·네트워크 완전 불필요** — Ollama 미기동 환경에서도 전부 통과해야 한다.

## 컨텍스트 (필독 파일)
- `aidlc-docs/inception/work-units.md` — WO-102 범위·완료 기준 원본
- `aidlc-docs/inception/application-design.md` — §3 store.py/build_ledger.py 계약, §5 데이터 흐름
- `aidlc-docs/inception/open-questions.md` — Q1(JSONL+JSON 확정)·Q3(산출물 커밋 확정) 근거
- `docs/agent-ledger-schema.md` — 필드 정의·event_type 목록·"판정 없는 로그" 원칙·은닉 8종
  시나리오의 단일 명세 (WO-100에서 store.py/JSONL 기준으로 이식 완료)
- `/Users/vien/projects/agent-101/scripts/build_ledger.py` — 참고 원본. 배역(vendor 4·agent 3
  프로필)·정상 트래픽·이상 8종 배치를 이식하되, `import mongo_store`와 MongoDB 저장·출력
  문구는 이식 금지(store 호출·파일 경로 출력으로 교체)
- `/Users/vien/projects/agent-101/mongo_store.py` — 구조만 참고(3함수 시그니처 대응 확인용).
  pymongo/MongoDB 구현 이식 금지
- `.agent/work-orders/README.md` — 절대 금지 블록 + 게이트 규칙

## 작업 단계
1. `store.py` 작성: 모듈 docstring(판정 없는 raw 원장의 저장 계층 — 생성기가 쓰고 룰·감사가
   읽는다), 경로 상수(`data/ledger/agent_ledger.jsonl`, `data/ledger/vendor_registry.json`,
   프로젝트 루트 기준) → `save_ledger`(전체 덮어쓰기: 이벤트 1건당 `json.dumps` 1줄,
   vendor는 JSON 배열) → `load_events`(JSONL 파싱 후 ts 오름차순 반환) → `load_vendors`.
   stdlib만 사용, env 키 불필요.
2. `scripts/build_ledger.py` 이식: 참고 원본의 배역·정상 트래픽·이상 8종 은닉·정렬·일련번호
   로직을 그대로 옮기되 (a) `import mongo_store` → 루트 `store` import(`sys.path.insert`로
   루트 추가), (b) 저장을 `store.save_ledger(events, registry)`로, (c) 마지막 출력 문구를
   MongoDB 표기 없이 파일 경로·건수 기준으로 교체. 참고 원본은 모듈 전역 가변 상태
   (events 리스트·_seq·AGENTS 잔고 변형)를 쓰므로 주의 — 프로세스 단위 재실행 재현성이
   요구사항이며, 테스트 편의를 위해 생성을 함수 안으로 정리하는 것은 허용(수치·배치 변경은
   금지).
3. `python scripts/build_ledger.py` 실행해 산출물 2파일 생성 — 커밋에 포함한다(Q3).
4. `tests/test_build_ledger.py` 작성 — 검증 5그룹 (룰 값을 테스트에서 직접 재계산해 확인):
   1) 재현성 — subprocess로 생성기를 2회 연속 실행하고 각 실행 후 산출물 2파일 바이트를
      비교(`filecmp`/해시)해 완전 동일함 확인.
   2) 판정성 부재 — 산출물 2파일 전체 텍스트에 "fraud","label","status","suspicious",
      "사기","차단","블록" 무히트 + 전 이벤트 키 집합이 설계 결정 5의 스키마 필드 집합의
      부분집합임 확인.
   3) 스키마 — 스키마 외 필드 없음, `ts` 오름차순, `event_id` 유일, `event_type`은 4종만,
      이벤트 총량 약 300건(250~400 범위 sanity).
   4) 은닉 8종 raw 근거 존재 — `load_events()`/`load_vendors()`로 읽어:
      R-02: `user_instruction_id is None and amount >= 50`인 이벤트 ≥1건 /
      R-04: 동일 (task_id, charge_ref) 비null 조합이 2회 이상 존재 /
      R-06: `amount > task_budget_limit`(둘 다 비null)인 이벤트 ≥1건 /
      R-07: `intended_vendor_id`의 registry 정식주소와 recipient_address 해밍거리가 정확히
      1인 결제 ≥1건(해밍거리는 테스트 안에서 직접 계산) /
      R-08: 같은 recipient_address로 30분 창 내 5회 이상·합계 5.0 USDC 이상인 창 존재 /
      비활동 시간대: 어떤 agent의 결제가 해당 agent의 baseline 활동시간대 밖(새벽)에 ≥1건 /
      빈도 급증: 한 agent의 1시간 창 내 결제 5건 이상인 창 존재 /
      평판 하락: 같은 vendor의 counterparty_reputation이 연속 하락(89→85→82류)한 뒤 그
      vendor로의 결제 ≥1건.
   5) vendor — `load_vendors()` 4건, 각 항목에 vendor_id/name/address/service 키 존재.
5. 검증 실행: `.venv/bin/pytest` 전체 통과(test_core.py 포함, Ollama 미기동 상태),
   생성기 2회 연속 실행 후 `git status`에 산출물 변경 없음(diff 없음),
   `grep -iE "mongo|pymongo|sqlite" store.py scripts/build_ledger.py` 무히트,
   `grep -iE "fraud|label|status|suspicious" data/ledger/agent_ledger.jsonl
   data/ledger/vendor_registry.json` 무히트,
   ledger_rules.py·ledger_agent.py 부재 확인, core.py 무변경 확인,
   `git status --porcelain aidlc-docs/` 출력 없음 확인.
6. 전 스위트 그린 + TURN_LOG(Commands 전수 기재) + 상태 `검증 대기` (커밋은 wo/102에만)

## 완료 기준
- [ ] `.venv/bin/pytest` 전부 통과 — LLM·네트워크·Ollama 기동 불필요
- [ ] `python scripts/build_ledger.py` 2회 연속 실행 산출물이 바이트 단위 동일 —
      2회차 실행 후 `git status --porcelain data/ledger/` 출력 없음
- [ ] `data/ledger/agent_ledger.jsonl`(이벤트 1건=1줄)·`data/ledger/vendor_registry.json`
      (vendor 4건) 생성·커밋됨, `.gitkeep` 유지
- [ ] 테스트 그룹 2 존재·통과: 산출물 전체 텍스트에 판정성 단어
      (fraud/label/status/suspicious/사기/차단/블록) 무히트 + 판정성 필드 부재
- [ ] 테스트 그룹 3 존재·통과: 스키마 필드만 존재, ts 오름차순, event_id 유일,
      event_type 4종만, 총량 약 300건(250~400)
- [ ] 테스트 그룹 4 존재·통과: 은닉 8종 각각의 raw 근거를 룰 값 재계산으로 확인
      (R-02/R-04/R-06/R-07/R-08 + 비활동 시간대·빈도 급증·평판 연속 하락 후 결제)
- [ ] 테스트 그룹 5 존재·통과: `load_vendors()` 4건 + vendor_id/name/address/service 키
- [ ] 계약 준수: `save_ledger(events, vendors)`/`load_events`(ts 오름차순)/`load_vendors`
      시그니처·동작이 설계 결정 1과 일치, save는 항상 전체 덮어쓰기
- [ ] `grep -iE "mongo|pymongo|sqlite" store.py scripts/build_ledger.py` 무히트(exit 1)
- [ ] `grep -iE "datetime\.now|time\.time|urandom|uuid" scripts/build_ledger.py store.py`
      무히트(exit 1) — 비결정 소스 부재, 난수는 `random.Random(42)` 하나뿐
- [ ] core.py 무변경(커밋 diff에 미포함), ledger_rules.py·ledger_agent.py 미존재
- [ ] `git status --porcelain aidlc-docs/` 출력 없음 — aidlc-docs 무변경
- [ ] requirements.txt·.env.example·.gitignore 무변경 (의존성·env 키·ignore 패턴 추가 없음)
- [ ] 전 스위트 그린, wo/102에만 커밋

## 금지 사항
- 절대 금지 블록 준수
- `aidlc-docs/` 하위 일체 수정 금지 (aidlc-state.md 포함 — 오케스트레이터 관리)
- MongoDB/pymongo/SQLite 등 DB 코드·의존성·env 키·문서 표기 추가 금지 (Q1 확정) —
  참고 원본의 mongo_store 관련 코드 일체 이식 금지
- 판정/라벨 필드·값 삽입 금지 — "fraud/label/status/is_suspicious" 필드, "사기/차단/블록"
  류 값 등. 이상은 생성 로직에만 존재해야 한다
- 스키마 외 필드 추가 금지, 이상 8종 구성·배역·수치(50 USDC/30분/5회/5 USDC 등) 임의 변경
  금지 (참고 구현과 동일 유지가 확정)
- 비결정 소스 사용 금지 — `datetime.now()`/`time.time()`/`os.urandom`/`uuid`/전역 `random.*`
  함수/해시 순서 의존(set 순회). `random.Random(42)` 인스턴스 하나로만 생성
- core.py 수정 금지 (WO-101 완료·머지됨)
- ledger_rules.py / ledger_agent.py / prompts·knowledge 내용물 작성 금지 (각각 WO-103/104 소관)
- `.gitignore`에 data/ledger 패턴 추가 금지, `data/ledger/.gitkeep` 삭제 금지 (Q3 확정)
- requirements.txt에 의존성 추가 금지, .env.example에 키 추가 금지
- 테스트에서 LLM·네트워크 접근 금지

security-sensitive: no — 고정 시드(42)로 만든 합성 가짜 결제 데이터만 생성·저장하며 실 API
키·자격증명·PII·실결제·외부 네트워크 연동이 전혀 없다. 주소·금액·평판은 전부 허구 값이고
로컬 파일에만 기록된다.
