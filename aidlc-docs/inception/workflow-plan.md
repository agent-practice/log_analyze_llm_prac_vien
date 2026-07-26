# 전체 진행 계획 (AI-DLC 단계별) — log_analyze_llm_prac

적용 수준: **경량 AI-DLC** — 개인 학습용 소형 프로젝트. 단, 참고 구현과 달리 이번엔
Inception 문서 → fleet WO 실행 → 검증의 정식 사이클을 연습하는 것 자체가 목적이므로
문서·게이트는 유지하되 각 산출물 분량은 최소로 한다.

## 0. 실행 체계 (fleet 연계)

- **오케스트레이터(Claude)**: spec 저장·WO 발행·검증·머지. 코드 직접 작성 최소화.
- **hermes-log_analyze_llm_prac 세션**: WO 단위 구현 레인.
- **review-log_analyze_llm_prac 세션**: WO 완료 기준 재검증 레인(테스트 재실행, 완료 기준 항목별 확인).
- WO 브랜치 전략: WO당 `wo/NNN-<slug>` 브랜치 → review 통과 후 머지.
- WO 문서 위치: `work-orders/WO-NNN-*.md` (참고 구현의 WO-001 포맷 준용: 목표/배경/만들 것/하지 말 것/완료 기준/참고).

## 1. Inception (현 단계)

| 산출물 | 상태 |
|---|---|
| requirements.md | 본 사이클에서 작성 |
| user-stories.md | 본 사이클에서 작성 |
| application-design.md | 본 사이클에서 작성 |
| work-units.md | 본 사이클에서 작성 |
| open-questions.md | 본 사이클에서 작성 — **사용자 답변 대기** |

**게이트 G1 (사람 승인)**: open-questions의 `[Answer]:` 가 채워지면
확정 사항을 requirements/application-design에 반영(오케스트레이터 수정)하고 Construction 진입.
미답 항목은 문서에 명시된 기본안(JSONL, Ollama qwen3:14b)으로 진행하되 결정 근거를 aidlc-state에 기록.

## 2. Construction (fleet 순차 실행)

MVP 우선 순서 — 각 WO는 독립 구현·검증 가능 크기 (상세는 work-units.md):

```
WO-001 스캐폴드          (repo 구조·의존성·환경 예시·상태 문서)
  ↓
WO-002 코어 루프          (도메인 무관 심장 + 가짜 클라이언트 단위 테스트)
  ↓
WO-003 스키마+생성기+저장  (합성 원장, 시드 고정, 라벨 부재 검증, store 계층)
  ↓
WO-004 룰셋 5종           (결정적 감사 + 룰별 테스트)          ← 여기까지 LLM 불필요
  ↓
WO-005 LLM 도구+도메인     (도구 5종 + 프롬프트 + 지식 + 단건 실행)
  ↓
WO-006 3관점+통합 보고     (독립 패스 격리 + 통합 출력 = MVP 완성)
  ↓
WO-007 (옵션) 유료 API 백엔드 어댑터 / 탐지 채점 스크립트
```

WO별 사이클: 오케스트레이터 WO 발행 → hermes 구현·커밋 → review 완료기준 재검증
→ 실패 시 hermes 재작업 → 통과 시 머지 → aidlc-state 갱신.

**게이트 G2 (사람 확인, 경량)**: WO-004 완료 시점 — LLM 진입 전 중간 점검
(로그 품질·룰 검출 결과를 사용자가 눈으로 확인). WO-006 완료 시점 — MVP 데모 확인.

## 3. Build & Test (Construction 내 상시 + 최종 E2E)

- WO마다: 단위 테스트(pytest) + 해당 WO 실행 커맨드 스모크. review 레인이 재실행.
- 최종 E2E: Ollama 기동 상태에서 통합 감사 1커맨드 완주 — 룰 5종 검출 + LLM 3관점 보고 확인.
- LLM 출력은 비결정적이므로 E2E 판정 기준은 "완주 + 도구 호출 흔적 + 보고 형식" (탐지 내용은 채점 스크립트/사람 확인, 강제 아님).

## 4. Operations

- 해당 없음(로컬 학습용). 대신 학습 회고를 `docs/DEVLOG.md`(선택)에 남긴다.
- 상태 추적: `aidlc-docs/aidlc-state.md`에 단계 체크리스트 유지.

## 5. 리스크와 대응

| 리스크 | 대응 |
|---|---|
| 로컬 소형 모델(qwen3:14b)이 다단계 수치추론에서 탈선 (참고 구현 실측 3/8) | 관점별 독립 패스 + 집중 지시 + count_by로 계산 위임 구조를 처음부터 채택. 그래도 부족하면 open-questions Q2(모델 선택)로 사용자 결정 |
| LLM 패스 비결정성으로 review 레인 검증이 흔들림 | 완료 기준을 "결정적 부분(도구·룰·형식)은 테스트, LLM 부분은 완주·격리·형식"으로 분리 |
| WO 간 인터페이스 어긋남 (병렬/순차 인계 시) | application-design.md의 모듈 계약(함수 시그니처·데이터 형태)을 WO 문서에 복사해 고정 |
| 스토리지 결정 지연 | store 모듈로 격리 — 기본안(JSONL)으로 진행해도 교체 비용이 파일 1개에 국한 |
