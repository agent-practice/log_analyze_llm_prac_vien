# 로드맵

AI-DLC Inception 산출물은 [`aidlc-docs/inception/`](../aidlc-docs/inception/), 진행 상태는
[`aidlc-docs/aidlc-state.md`](../aidlc-docs/aidlc-state.md), 결정 로그는
[`aidlc-docs/audit.md`](../aidlc-docs/audit.md)에 있다. 여기는 완료된 것/보류된 것 요약.

## 완료 (MVP, WO-100~105)

| WO | 내용 | 상태 |
|---|---|---|
| WO-100 | 프로젝트 스캐폴드(디렉터리·의존성·env·스키마 문서 이식) | ✅ 완료 |
| WO-101 | 도메인 무관 코어 루프 (`core.py`) | ✅ 완료 |
| WO-102 | 스키마 확정 + 합성 원장 생성기 + 저장 계층 (`store.py`, `scripts/build_ledger.py`) | ✅ 완료 |
| WO-103 | 룰셋 5종 결정적 감사 (`ledger_rules.py`) — **게이트 G2**(LLM 진입 전 사용자 확인) 통과 | ✅ 완료 |
| WO-104 | LLM 감사 도구 5종 + 도메인 주입 (`ledger_agent.py` 단건 실행까지) | ✅ 완료 |
| WO-105 | 3관점 독립 패스 + 통합 감사 보고 (`run_audit`) — MVP 완성 | ✅ 완료 |

각 WO는 hermes(구현) → 오케스트레이터 재검증 → codex(리뷰) → main 머지 사이클로 진행됐다.
WO-103·WO-104는 리뷰에서 1회 이상 BLOCK(스펙 이탈/테스트 부실)을 받고 재작업 후 APPROVE로
통과했다 — 상세는 `aidlc-docs/audit.md` 참고.

## 보류 / 범위 제외

| 항목 | 상태 | 사유 |
|---|---|---|
| WO-106 — 유료 API 백엔드 어댑터 + 탐지 채점 스크립트 | 범위 제외 확정 (2026-07-26) | Q2에서 로컬 Ollama qwen3:14b 고정을 택해 어댑터 전제가 사라짐. 학습 목적상 MVP로 충분하다고 판단(open-questions Q4) |

되살릴 경우 `aidlc-docs/inception/work-units.md`의 WO-106 섹션에 원 계획(백엔드 환경변수 전환,
룰/LLM 발견 대 은닉 ground truth 채점)이 보존돼 있다.
