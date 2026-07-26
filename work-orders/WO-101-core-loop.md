# WO-101: 도메인 무관 코어 루프 — core.py + tests/test_core.py
상태: 대기
작성: Fable / 실행: hermes
워크트리 게이트: `wo/101` 브랜치 (README 규칙)

## 목표
에이전트의 심장 — LLM 호출→도구 실행→이력 추가→반복 루프 — 를 도메인 무관 모듈
`core.py`로 구현하고, LLM 없이 가짜 클라이언트로 검증하는 `tests/test_core.py`를 작성한다.
범위·완료 기준의 원본은 `aidlc-docs/inception/work-units.md`의 WO-101 섹션이고, 모듈 계약의
원본은 `aidlc-docs/inception/application-design.md` §3 "core.py (WO-101)"이다. 설계는 이미
확정 — 이 WO는 그 계약을 코드로 옮기는 작업이며, 새 설계 판단을 하지 않는다.

## 설계 결정 (변경 금지)
1. **공개 계약 고정** — 아래 시그니처·상수를 그대로 구현한다. 이름·기본값·반환형 변경 금지:
   - `agent_loop(client, contents, *, system_prompt, tool_declarations, tool_impls, model=None, backend="ollama", verbose=True) -> str`
   - `execute_tool(name, args, tool_impls) -> dict` — 성공 `{"result": ...}` /
     실패 `{"error": "Type: msg"}`. 예외를 밖으로 던지지 않는다 — 에러를 결과로 돌려줘야
     모델이 보고 스스로 다른 방법을 시도한다.
   - `make_client(backend="ollama")`
   - `MAX_TURNS = 15`
   - `_safe_path(path) -> Path` — 프로젝트 루트 밖 접근 거부(path traversal 방지),
     위반 시 `ValueError`
2. **ollama 백엔드만 실구현 (Q2·Q4 확정)** — `backend` 파라미터 자리는 계약대로 남기되,
   다른 백엔드 분기 코드는 한 줄도 작성 금지. 참고 원본
   `/Users/vien/projects/agent-101/core.py`에는 `_gemini_loop` / `GEMINI_MODEL` /
   `GEMINI_API_KEY` / `google.genai` 등 유료 API 코드(WO-106 범위)가 섞여 있다 —
   WO-106은 범위 제외 확정(open-questions Q4)이므로 그 부분은 가져오지 말 것.
3. **도메인 무관** — core.py에 원장/감사/벤더 등 도메인 참조가 전무해야 한다.
   `grep -i "ledger\|audit\|vendor" core.py` 무히트가 완료 기준이다. 도구·프롬프트는
   이후 WO-104가 주입한다("같은 심장, 다른 도메인").
4. **루프 동작 계약** (참고 구현과 동일 유지):
   - `contents`(대화 이력)를 제자리 변형한다 — 호출자가 이어받아 멀티턴 가능.
     system 메시지는 contents에 넣지 않고 내부 messages 앞에만 붙인다.
   - 도구 요청 없음 = 최종 답 → 그 텍스트 반환(빈 응답이면 대체 문구).
   - 도구 요청 있음 = 전부 실행, 각 결과를 `role="tool"` 항목으로 이력에 추가 후 다음 턴.
   - MAX_TURNS 도달 시 예외가 아니라 "최대 턴 도달·작업 미완" 안내 문자열을 반환한다.
   - `verbose=True`면 도구 호출(턴 번호·도구명·인자)과 결과 미리보기(길면 절단)를
     콘솔에 출력한다.
5. **환경 변수** — `OLLAMA_HOST`(기본 http://localhost:11434), `OLLAMA_MODEL`(기본 qwen3:14b)을
   python-dotenv로 로드. `.env.example`의 2키 외 새 env 키 추가 금지.
6. **이 WO는 core.py + tests/test_core.py 2파일만** — store.py / ledger_rules.py /
   ledger_agent.py / scripts/build_ledger.py는 각각 WO-102/103/104/105 소관이며 아직 없다.
   생성·작성 금지.
7. **테스트는 LLM·네트워크 완전 불필요** — 가짜 클라이언트(스크립트된 응답 시퀀스)로만
   검증한다. Ollama 미기동 환경에서도 전부 통과해야 한다.

## 컨텍스트 (필독 파일)
- `aidlc-docs/inception/work-units.md` — WO-101 범위·완료 기준 원본
- `aidlc-docs/inception/application-design.md` — §3 core.py 모듈 계약, §6 에러 처리·안전
- `aidlc-docs/inception/open-questions.md` — Q2(Ollama qwen3:14b 고정)·Q4(WO-106 제외) 확정값
- `/Users/vien/projects/agent-101/core.py` — 참고 원본. ollama 경로만 이식할 것.
  `_gemini_loop`과 gemini 관련 상수·분기(WO-106 범위)는 이식 금지
- `.env.example`, `requirements.txt` — 이미 확정된 env 키 2종·의존성 4종 (추가 금지)
- `.agent/work-orders/README.md` — 절대 금지 블록 + 게이트 규칙

## 작업 단계
1. `core.py` 작성: 모듈 docstring(도메인 무관 심장 — 손·성격은 도메인이 주입), dotenv 로드,
   상수(`OLLAMA_MODEL`/`OLLAMA_HOST` env 로드, `MAX_TURNS = 15`, 루트 Path) →
   `_safe_path` → `make_client` → `execute_tool` → `agent_loop` 순으로 구현.
   참고 원본의 ollama 루프 골격(모델 호출 → tool_calls 유무 판정 → 실행 → role="tool"
   이력 추가 → 반복)과 학습용 주석 취지를 유지하되 gemini 관련 코드는 제외한다.
2. `tests/test_core.py` 작성: ollama 응답 형태(`response.message.content`,
   `response.message.tool_calls`, `tc.function.name`, `tc.function.arguments`)만 흉내 내는
   가짜 클라이언트 스텁(스크립트된 응답 시퀀스, 호출 횟수 기록)을 만들고 시나리오 4종 검증:
   1) 정상 경로 — 1턴에 도구 요청 → 등록된 가짜 도구 실행 → contents에
      assistant(tool_calls 포함)·`role="tool"` 항목이 추가됨 확인 → 2턴 최종 답 반환.
   2) 실패 비치명 — 미등록 도구 호출과 예외를 던지는 도구 호출 각각에서 이력의 tool 항목에
      `{"error": ...}`가 남고 루프가 계속되어 최종 답이 반환됨. (`execute_tool` 단위 검증 병행)
   3) 상한 — 도구만 계속 요청하는 가짜 클라이언트에서 MAX_TURNS 도달 안내 문자열이 반환되고,
      클라이언트 호출 횟수가 정확히 MAX_TURNS임.
   4) 경로 방어 — `_safe_path("../x")`가 ValueError를 던지고(pytest.raises), 정상 상대
      경로는 프로젝트 루트 하위 Path를 반환함.
3. 검증 실행: `.venv/bin/pytest` 전부 통과(Ollama 미기동 상태에서),
   `grep -i "ledger\|audit\|vendor" core.py` 무히트,
   `grep -iE "gemini|genai|openai|anthropic|api_key" core.py` 무히트,
   store.py·ledger_rules.py·ledger_agent.py·scripts/build_ledger.py 부재 확인,
   `git status --porcelain aidlc-docs/` 출력 없음 확인.
4. 전 스위트 그린 + TURN_LOG(Commands 전수 기재) + 상태 `검증 대기` (커밋은 wo/101에만)

## 완료 기준
- [ ] `.venv/bin/pytest tests/test_core.py` 전부 통과 — LLM·네트워크·Ollama 기동 불필요
- [ ] 시나리오 1 테스트 존재·통과: 도구 요청→실행→`role="tool"` 이력 추가→최종 답 반환
- [ ] 시나리오 2 테스트 존재·통과: 미등록 도구·예외 도구 각각 `{"error": ...}`가 이력에
      남고 루프 계속 (성공 포맷 `{"result": ...}` / 실패 포맷 `{"error": "Type: msg"}` 확인 포함)
- [ ] 시나리오 3 테스트 존재·통과: 도구만 계속 요청 시 MAX_TURNS 도달 안내 문자열 반환,
      클라이언트 호출 횟수 == MAX_TURNS(15)
- [ ] 시나리오 4 테스트 존재·통과: `_safe_path("../x")` 거부(ValueError)
- [ ] `grep -i "ledger\|audit\|vendor" core.py` 무히트(exit 1) — 도메인 무관 확인
- [ ] `grep -iE "gemini|genai|openai|anthropic|api_key" core.py` 무히트(exit 1) —
      타 백엔드 분기 부재 확인 (backend 파라미터 자리만 존재)
- [ ] 계약 준수: agent_loop/execute_tool/make_client 시그니처·`MAX_TURNS = 15`·`_safe_path`가
      설계 결정 1의 명세와 일치
- [ ] 로직 파일 부재 유지: store.py, ledger_rules.py, ledger_agent.py,
      scripts/build_ledger.py 전부 미존재
- [ ] `git status --porcelain aidlc-docs/` 출력 없음 — aidlc-docs 무변경
- [ ] requirements.txt·.env.example 무변경 (의존성·env 키 추가 없음)
- [ ] 전 스위트 그린, wo/101에만 커밋

## 금지 사항
- 절대 금지 블록 준수
- `aidlc-docs/` 하위 일체 수정 금지 (aidlc-state.md 포함 — 오케스트레이터 관리)
- gemini/유료 API 등 타 백엔드 분기 코드 작성·이식 금지 — 참고 원본의 `_gemini_loop`,
  `GEMINI_MODEL`, `GEMINI_API_KEY`, `google.genai` 관련 코드 일체 (WO-106 범위 제외 확정, Q4)
- core.py에 도메인 코드(원장/감사/벤더/스키마 지식) 혼입 금지
- store.py / ledger_rules.py / ledger_agent.py / scripts/build_ledger.py 생성·작성 금지
  (각각 WO-102/103/104/105 소관)
- 명세 외 공개 함수 추가 금지 (참고 원본의 `extract_tool_calls` 등 계약 밖 함수 포함 —
  필요해지면 해당 WO에서 다룬다)
- 시그니처·상수(MAX_TURNS=15 등)·성공/실패 dict 포맷 임의 변경 금지
- 테스트에서 실 Ollama 호출·네트워크 접근 금지 (가짜 클라이언트만)
- requirements.txt에 의존성 추가 금지, .env.example에 키 추가 금지

security-sensitive: no — 도메인 무관 루프와 가짜 클라이언트 테스트만 작성하며 실 API 키·
자격증명·PII·실데이터·외부 네트워크 노출이 전혀 없다. `_safe_path`는 방어 유틸이고 로컬
합성 경로로만 테스트한다.
