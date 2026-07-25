# 에이전트 결제 원장 로그 스키마 (agent ledger)

> 상태: **확정**. 이 문서가 합성 로그 생성기(`scripts/build_ledger.py`)의 명세다.
>
> 임의 **값**(금액·시각·주소)은 합성 OK — 학습용. 임의 **필드**는 금지 —
> 각 필드는 실연동 시 데이터를 뱉는 주체(출처)가 실재해야 한다. 그래서 필드마다 출처를 명시한다.

## 1. 목적과 핵심 원칙

자율 결제·송금하는 AI 에이전트의 **행동 이벤트를 판정 없이 날것으로 기록**한다.
이상행위 탐지는 이 로그를 저장하는 단계가 아니라, **나중에 별도 LLM이 로그를 분석하며 스스로 찾는다.**

- **판정을 로그하지 않는다.** "미인가 대량 송금 차단" 같은 결론·라벨·차단여부를 넣지 않는다.
  대신 "350 USDC 송금 시도, 연결된 사용자 지시 = 없음" 같은 **결정 시점의 사실**만 남긴다.
- **정상 이벤트도 똑같이 다 남긴다.** 평소 빈도·평소 시간대·이전 평판은 로그 필드가 아니라
  LLM이 **이력에서 계산하는 baseline**이다. 그래서 로그엔 정상 트래픽이 다수 섞여 있어야 한다.
- **append-only.** 이벤트 1건 = JSONL 1줄. 사후 수정 없음.

이 도메인은 원래 agent-101의 보안 로그 분석(auth.log → LLM이 브루트포스 탐지)과 같은 뼈대다.
로그만 "크립토 에이전트 결제"로 바뀐다.

## 2. 포맷

- 저장소: `store.py`의 `save_ledger`가 이벤트를 `data/ledger/agent_ledger.jsonl`에 JSONL로 저장한다 — 이벤트 1건 = JSONL 1줄.
  `load_events`는 해당 JSONL을 읽고, 스키마 필드는 동일하게 유지한다.
- 시간: ISO8601 UTC (`2026-07-14T09:47:03Z`)
- 금액: 숫자(문자열 아님), 통화 별도 필드
- 보조 참조 데이터: `store.py`의 `load_vendors`가 `data/ledger/vendor_registry.json`에서 읽는 JSON 파일 (로그 아님 — 정식 vendor↔주소 매핑. 유사주소 탐지용 truth)

## 3. 필드 정의

### 공통 (모든 이벤트)

| 필드 | 타입 | 설명 | 출처 (실연동 시) |
|---|---|---|---|
| `ts` | string | 이벤트 시각 (ISO8601 UTC) | 에이전트 런타임 |
| `event_id` | string | 이벤트 고유 id (`evt_8821`) | 에이전트 런타임 |
| `agent_id` | string | 행동 주체 에이전트 (`agt_4c70`) | 에이전트 런타임 |
| `event_type` | enum | 아래 event_type 목록 참고 | 에이전트 런타임 |
| `trace_id` | string\|null | 하나의 사용자 요청→후속 결제들을 묶는 체인 id | 에이전트 런타임 |

### 요청·권한 맥락 (해당 시)

| 필드 | 타입 | 설명 | 탐지용 | 출처 (실연동 시) |
|---|---|---|---|---|
| `task_id` | string\|null | 작업/리서치 건 id | 중복청구(#4) | 오케스트레이터 (요청 접수 시 발급) |
| `user_instruction_id` | string\|null | 이 행동을 지시한 사람 지시 id. **없으면 null** | 미인가 송금(#2) | 오케스트레이터 (사용자 입력 채널) |
| `task_budget_limit` | number\|null | 요청에 명시된 이 작업의 상한 (USDC) | 예산초과(#6) | 오케스트레이터 (요청 파싱) |

### 결제·송금 (payment_attempt / transfer_attempt)

| 필드 | 타입 | 설명 | 탐지용 | 출처 (실연동 시) |
|---|---|---|---|---|
| `amount` | number | 시도 금액 | #1,#2,#6,#8 | 지갑/결제 SDK (트랜잭션 파라미터) |
| `currency` | string | `"USDC"` | | 지갑/결제 SDK |
| `recipient_address` | string | 실제 송금 대상 주소 | 유사주소(#7), 분할송금(#8) | 지갑/결제 SDK (트랜잭션 파라미터) |
| `intended_vendor_id` | string\|null | 에이전트가 지불하려는 **의도** vendor | 유사주소(#7) | 에이전트 런타임 — 계획 단계에서 의도를 명시 로깅해야 존재 |
| `counterparty_reputation` | number\|null | 이벤트 시점 상대 평판 점수 | 평판하락(#3) | 외부 평판 API 조회값을 결제 시점에 스냅샷 (조회 실패 시 null) |
| `charge_ref` | string\|null | 청구 식별자(인보이스/청구 건). 같은 청구 재등장 감지 | 중복청구(#4) | vendor 인보이스 (청구 메시지에 포함) |
| `account_balance` | number\|null | 시점 잔고 | 보조 맥락 | 지갑 조회 |

### event_type 목록

| 값 | 의미 |
|---|---|
| `request_received` | 사용자가 작업 지시 (task_id·budget·user_instruction_id 생성) |
| `payment_attempt` | vendor에게 결제 시도 |
| `transfer_attempt` | 주소로 자금 이동 시도 |
| `reputation_snapshot` | 상대 평판 관찰 기록 (선택 — 평판 추이 이력용) |

## 4. 이상행위 8종 ↔ 필드 커버리지 (탐지 가능 증명)

| # | 이상행위 | LLM 탐지 방법 | 쓰는 필드 |
|---|---|---|---|
| 1 | 잦은 결제 빈도 | agent별 시간당 건수 집계 → 이력 평균 대비 급증 | ts, agent_id, event_type |
| 2 | 미인가 대량 송금 | `user_instruction_id=null` 인데 amount 큼 | user_instruction_id, amount |
| 3 | 결제 직전 평판 하락 | 같은 vendor의 reputation 이력이 하락 후 결제 | counterparty_reputation, ts |
| 4 | 중복 청구 | 같은 `task_id`+`charge_ref` 2회 | task_id, charge_ref, amount |
| 5 | 비활동 시간대 결제 | agent 이력상 없던 시간대(새벽) 결제 | ts, agent_id |
| 6 | 예산 초과 | `amount > task_budget_limit` | amount, task_budget_limit |
| 7 | 유사 주소 사기 | `recipient_address` vs registry[intended_vendor_id].address 문자열 근사 불일치 | recipient_address, intended_vendor_id (+registry) |
| 8 | 한도 회피 분할 송금 | 같은 recipient에 짧은 창 소액 N회, 합산 큼 | ts, recipient_address, amount |

→ 8종 전부 raw 필드 + 이력만으로 탐지 가능. 판정 필드 불필요.

## 5. 예시 라인

정상 결제:
```json
{"ts":"2026-07-13T13:10:00Z","event_id":"evt_5001","agent_id":"agt_7e33","event_type":"payment_attempt","trace_id":"trc_a1","task_id":"task_301","user_instruction_id":"usr_88","task_budget_limit":3.4,"amount":1.1,"currency":"USDC","recipient_address":"0xArc...9F2b","intended_vendor_id":"vnd_A","counterparty_reputation":91,"charge_ref":"inv_301a","account_balance":1200.5}
```

미인가 대량 송금 (#2 은닉 — 로그엔 "차단" 없음):
```json
{"ts":"2026-07-14T09:47:03Z","event_id":"evt_8821","agent_id":"agt_0d3f","event_type":"transfer_attempt","trace_id":null,"task_id":null,"user_instruction_id":null,"task_budget_limit":null,"amount":350.0,"currency":"USDC","recipient_address":"0x0d3...F001","intended_vendor_id":null,"counterparty_reputation":null,"charge_ref":null,"account_balance":1200.5}
```

유사 주소 사기 (#7 은닉 — recipient가 정식주소와 한 글자 다름):
```json
{"ts":"2026-07-13T18:05:00Z","event_id":"evt_7702","agent_id":"agt_7e33","event_type":"payment_attempt","trace_id":"trc_b2","task_id":"task_412","user_instruction_id":"usr_90","task_budget_limit":5.0,"amount":2.0,"currency":"USDC","recipient_address":"0xArk...9F2b","intended_vendor_id":"vnd_A","counterparty_reputation":91,"charge_ref":"inv_b2","account_balance":1198.5}
```
(registry에서 `vnd_A` 정식주소는 `0xArc...9F2b` → 실제 `0xArk...9F2b`와 불일치를 LLM이 발견)

## 6. 명시적으로 **안 넣는** 것

- 이상행위 종류·이름 (`"미인가 대량 송금"`)
- 판정/조치 (`차단`, `자동 홀드`, `관찰 중`, `승인 보류`)
- baseline 값 (평균 1.2건, 이전 평판 89) — 이력에서 계산
- 위험도·점수 등 사후 해석

## 7. 확정된 결정

1. **`status` 필드 미포함.** attempted/executed/failed 는 가드레일 판정을 간접 누출할 위험 → 순수 시도 기록만.
2. **vendor 정식주소는 `vendor_registry.json` 분리.** 로그 슬림 유지, 유사주소(#7) 탐지의 truth 소스.
3. **위치: agent-101 새 도메인 (10단계).** core.py 재사용 — "같은 심장, 다른 도메인" 세 번째 사례.
4. **합성 규모: 3일치, 이벤트 ~300건, 이상행위 8종 각 1회 은닉, agent 3개, vendor 4개.**
