# Audit Log — log_analyze_llm_prac

기록: 중요한 사용자 입력, 승인/반려, 근거가 남는 결정.

## 2026-07-25

- 사용자 요청: "agent-101 폴더에서 로그 분석 하는 에이전트 파트 찾아와봐" → 로컬 `/Users/vien/projects/agent-101`에 해당 파트 없음, GitHub `agent-practice/vien_agent_prac`에서 발견(결제 원장 이상행위 감사 에이전트).
- 사용자 요청: "해당 감사 & 애매패턴 잡기 llm 을 여기서 ai-dlc & fleet으로 구현하고 싶어. 룰셋과 이상행위는 같어" → AI-DLC Inception 착수 결정. 룰 5종(R-02/04/06/07/08) + LLM 3관점(temporal_pattern/reputation_trend/novel_residual) 동일 유지가 제약(C-1, C-2)으로 확정.
- Inception 문서 6종 작성·저장 완료. **게이트 G1 승인 대기 중** — `aidlc-docs/inception/open-questions.md` Q1~Q5 답변 필요.
- 사용자가 AskUserQuestion으로 Q1~Q4 전부 기본안 선택(JSONL / 로컬 Ollama qwen3:14b / 로그 커밋 / WO-106 범위 제외). Q5는 미질의, 기본안 자동 확정. **게이트 G1 통과** — Construction 진입.
- Fable이 open-questions.md·work-units.md 갱신판과 WO-100(스캐폴드) 명령서를 작성, 오케스트레이터가 무수정 저장. Construction 착수.
- fleet 레인 기동(hermes-log_analyze_llm_prac, review-log_analyze_llm_prac) + 워크트리(`../log_analyze_llm_prac-hermes`, wo/100). WO-100 hermes 구현(커밋 2089fae) → 오케스트레이터 완료기준 재실측 통과 → review(codex sol) APPROVE(블로킹 없음) → main fast-forward 머지. 보안스캔은 security-sensitive:no + 소규모(파일수<300) 조건으로 스킵.
- WO-101(코어 루프) 동일 사이클: hermes 구현(0743b49, 4 tests) → 재실측 통과 → review APPROVE → main fast-forward 머지.
- WO-102(스키마+생성기+저장계층) 동일 사이클: hermes 구현(84f228b, 이벤트 275건·9 tests) → 재실측 통과(재현성 diff 0) → review APPROVE(2회 독립 실행 해시 일치, 은닉 이상 8종 raw 근거 직접 재계산 확인) → main fast-forward 머지. 다음은 WO-103(룰셋) — G2 게이트(LLM 진입 전 사용자 확인) 대상.
- WO-103(룰셋 5종): hermes 구현(a84b920) → 재실측(15 tests, 실데이터 검출 5건 전부 스펙 기대값과 정확 일치) → review BLOCK(docstring의 "코드=정형위협/LLM=평소대비추세미지" 역할분담 취지가 이식 과정에서 누락 — 설계 결정 2 위반) → hermes 재작업(c7c23fa, docstring만 수정) → review 재확인 APPROVE → main fast-forward 머지. **게이트 G2 도달 — WO-104(LLM) 진행은 사용자 승인 대기.**
