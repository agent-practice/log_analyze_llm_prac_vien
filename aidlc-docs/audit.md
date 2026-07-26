# Audit Log — log_analyze_llm_prac

기록: 중요한 사용자 입력, 승인/반려, 근거가 남는 결정.

## 2026-07-25

- 사용자 요청: "agent-101 폴더에서 로그 분석 하는 에이전트 파트 찾아와봐" → 로컬 `/Users/vien/projects/agent-101`에 해당 파트 없음, GitHub `agent-practice/vien_agent_prac`에서 발견(결제 원장 이상행위 감사 에이전트).
- 사용자 요청: "해당 감사 & 애매패턴 잡기 llm 을 여기서 ai-dlc & fleet으로 구현하고 싶어. 룰셋과 이상행위는 같어" → AI-DLC Inception 착수 결정. 룰 5종(R-02/04/06/07/08) + LLM 3관점(temporal_pattern/reputation_trend/novel_residual) 동일 유지가 제약(C-1, C-2)으로 확정.
- Inception 문서 6종 작성·저장 완료. **게이트 G1 승인 대기 중** — `aidlc-docs/inception/open-questions.md` Q1~Q5 답변 필요.
- 사용자가 AskUserQuestion으로 Q1~Q4 전부 기본안 선택(JSONL / 로컬 Ollama qwen3:14b / 로그 커밋 / WO-007 범위 제외). Q5는 미질의, 기본안 자동 확정. **게이트 G1 통과** — Construction 진입.
- Fable이 open-questions.md·work-units.md 갱신판과 WO-001(스캐폴드) 명령서를 작성, 오케스트레이터가 무수정 저장. Construction 착수.
- fleet 레인 기동(hermes-log_analyze_llm_prac, review-log_analyze_llm_prac) + 워크트리(`../log_analyze_llm_prac-hermes`, wo/001). WO-001 hermes 구현(커밋 2089fae) → 오케스트레이터 완료기준 재실측 통과 → review(codex sol) APPROVE(블로킹 없음) → main fast-forward 머지. 보안스캔은 security-sensitive:no + 소규모(파일수<300) 조건으로 스킵.
- WO-002(코어 루프) 동일 사이클: hermes 구현(0743b49, 4 tests) → 재실측 통과 → review APPROVE → main fast-forward 머지.
- WO-003(스키마+생성기+저장계층) 동일 사이클: hermes 구현(84f228b, 이벤트 275건·9 tests) → 재실측 통과(재현성 diff 0) → review APPROVE(2회 독립 실행 해시 일치, 은닉 이상 8종 raw 근거 직접 재계산 확인) → main fast-forward 머지. 다음은 WO-004(룰셋) — G2 게이트(LLM 진입 전 사용자 확인) 대상.
- WO-004(룰셋 5종): hermes 구현(a84b920) → 재실측(15 tests, 실데이터 검출 5건 전부 스펙 기대값과 정확 일치) → review BLOCK(docstring의 "코드=정형위협/LLM=평소대비추세미지" 역할분담 취지가 이식 과정에서 누락 — 설계 결정 2 위반) → hermes 재작업(c7c23fa, docstring만 수정) → review 재확인 APPROVE → main fast-forward 머지. **게이트 G2 도달 — WO-005(LLM) 진행은 사용자 승인 대기.**
- 사용자가 AskUserQuestion으로 WO-005 진행 승인("진행"). 게이트 G2 통과.
- WO-005(LLM 감사도구) 도중 tmux 서버가 재시작(추정: 슬립/크래시)되며 hermes/review 세션 소실 — 단, hermes 워크트리에 구현물(ledger_agent.py 등 4파일)은 미커밋 상태로 보존돼 있었음. 레인 재기동 후 hermes에게 기존 미커밋 작업 검토·마무리(Ollama 스모크 포함) 지시 → 커밋(67d7606, 21 tests, qwen3:14b 스모크 완주). review 1차 BLOCK(필터·histogram 테스트가 실질 회귀를 못 잡음 — 결과 비어있지 않음만 확인) → hermes 재작업(1b87832, 테스트 강화) → review 뮤테이션 테스트(필터 무시/histogram 섹션 제거 변이 주입)로 실제 검증력 확인 후 최종 APPROVE → main fast-forward 머지.
- WO-006(3관점+통합보고, MVP 마지막 WO): hermes 구현(40884c5, 25 tests) — 기존 도구/TOOL_IMPLS/TOOL_DECLARATIONS/run_once/run_repl 무변경(추가 전용 확인), LENS_QUERIES 3종·AUDIT_PASS_PROMPT 참고원본과 문구 동일 이식. review가 강제예외 뮤테이션으로 패스 격리 실측, 룰셋이 항상 LLM보다 먼저 실행됨을 실측 확인 후 APPROVE → main fast-forward 머지. Ollama qwen3:14b 무인자 실행(`python ledger_agent.py`) 완주 — 룰 5건 + 3관점(temporal/reputation/novel) + 통합보고 + 학습용 면책 문구. **MVP(WO-001~006) 완성. WO-007(옵션 백엔드 어댑터+채점 스크립트)은 Q4 확정대로 범위 제외 — 추가 WO 없음.**
- WO 번호 체계 정비: 사용자 지시로 문서·파일명 전체를 WO-100~106 → WO-001~007로 소급 변경. **git 커밋 메시지·과거 브랜치명(wo/100~105)에는 옛 번호가 남아 있음** — 대응: 100→001, 101→002, 102→003, 103→004, 104→005, 105→006, 106→007. 원인(Fable 초안의 무근거 1xx 선택이 무수정 저장 규칙을 타고 굳음)은 템플릿 README·fleet 스킬에 001 규칙 신설로 재발 차단.
