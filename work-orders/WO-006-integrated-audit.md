# WO-006: 3관점 독립 패스 + 통합 감사 보고 (MVP 완성) — ledger_agent.py + prompts/audit_pass.md + tests/test_ledger_agent_run_audit.py
상태: 대기
작성: Fable / 실행: hermes
워크트리 게이트: `wo/006` 브랜치 (README 규칙)

## 목표
룰셋 5종 결과(1부)와 LLM 3관점 독립 패스 결과(2부)를 하나의 통합 감사 보고로 묶는
`run_audit()`을 완성해, `.venv/bin/python ledger_agent.py` 무인자 1커맨드로 전체 감사가
완주되게 한다. `ledger_agent.py`(추가만) + `prompts/audit_pass.md`(신규) +
`tests/test_ledger_agent_run_audit.py`(신규) — 이 3파일(경로)이 전부다. 범위·완료 기준의
원본은 `aidlc-docs/inception/work-units.md`의 WO-006 섹션이고, 모듈 계약의 원본은
`aidlc-docs/inception/application-design.md` §3 "ledger_agent.py (WO-005/105)"의 WO-006 몫
(`LENS_QUERIES`/`run_audit`)이다. 설계는 이미 확정 — 이 WO는 참고 원본
`/Users/vien/projects/agent-101/ledger_agent.py`의 해당 부분을 이식하는 작업이며,
새 설계 판단을 하지 않는다.

**이 WO 완료가 MVP 완성이자 두 번째 G2 유사 체크포인트(사용자 데모 확인)다** —
WO-007은 범위 제외 확정(Q4)이므로 이 WO가 MVP 마지막 WO다. 완료 후 오케스트레이터가
`.venv/bin/python ledger_agent.py` 실행 결과(1부 룰 5건 + 2부 3관점 + 통합 보고)를
사용자에게 직접 보여주고 확인받는 것으로 MVP를 종료한다.

## 설계 결정 (변경 금지)
1. **공개 계약 고정** — `ledger_agent.py`에 아래를 **추가**한다. 이름·키·문구·반환형 변경 금지:
   - `LENS_QUERIES: dict[str, str]` — 키 3개, 이 순서 그대로: `temporal_pattern` /
     `reputation_trend` / `novel_residual` (순서는 dict 삽입 순서 = 패스 실행 순서).
     값은 참고 원본의 관점별 집중 지시문(한국어)을 **문구 동일하게 이식**한다 — 새로 창작
     금지, 수정 금지. 원본 그대로 이식하면 룰 중복 회피 지시가 이미 포함돼 있다
     (temporal_pattern: "분할 송금(같은 주소 소액 다수)은 룰셋이 이미 잡으니 여기선 무시.",
     novel_residual: "룰셋이 잡는 유형(미인가송금·중복청구·예산초과·유사주소·분할송금)은
     이미 처리됐다고 보고" + "없으면 '발견 0건'으로 정직히 끝내라.") — 이 문구들이
     빠지면 안 되고, reputation_trend에 없는 문구를 새로 넣어도 안 된다.
     LENS_QUERIES 위의 설계 주석 블록("계획은 코드가 들고, LLM은 한 번에 한 관점만" 취지
     5줄)도 학습 레포 취지상 함께 이식 권장
   - `AUDIT_PASS_PROMPT: str` — 배치 관점 패스 전용 경량 시스템 프롬프트. 참고 원본의
     문자열 상수 내용을 **`prompts/audit_pass.md` 파일로 옮기고**(설계 결정 3),
     ledger_agent.py에서는 파일 로드로 정의한다(설계 결정 4). 내용(질문 금지·근거 필수·
     0건 정직 보고·"발견: N건" 출력 형식)은 참고 원본과 동일 유지
   - `_principle_detail(principle_id: str) -> str` — `knowledge/audit_principles.yaml`을
     `_safe_path` 경유로 읽어 해당 id 원칙을 `yaml.safe_dump(..., allow_unicode=True,
     sort_keys=False).strip()`으로 반환, 미존재 id면 `""` — 참고 원본과 동일.
     (`get_audit_principles`와 별개로 존재 — 이건 LENS_QUERIES 프롬프트에 원칙 상세를
     직접 주입하는 용도. "조회시키면 id를 틀리는 턴 낭비" 실측이 근거)
   - `run_audit() -> None` — 하이브리드 감사 메인. 참고 원본 구조 그대로:
     1) `import ledger_rules`(함수 내 import, 원본 동일) → `ledger_rules.run_rules()` 호출,
        `"🧾 1부 · 룰셋 감사 (결정적) — 발견 N건"` 헤더(= 구분선 포함 원본 형식) 출력 후
        rule 순 정렬로 `[rule] name — evidence` 한 줄씩 출력
     2) `client = make_client("ollama")` **하나**를 만들고 `LENS_QUERIES.items()`를 순회,
        패스마다 `"📌 LLM 패스 i/3 · {lens}"` 헤더 출력, 프롬프트는
        `f"감사 관점(이것만 본다):\n{_principle_detail(lens)}\n\n지시:\n{query}"`,
        `contents`는 패스마다 새 리스트, `agent_loop(client, contents,
        system_prompt=AUDIT_PASS_PROMPT, tool_declarations=TOOL_DECLARATIONS,
        tool_impls=TOOL_IMPLS, backend="ollama")` 호출
     3) **패스별 try/except 격리** — 한 관점이 예외를 던져도 나머지 패스·룰 결과는 산다.
        실패 시 해당 관점 결과를
        `f"⚠️ 패스 실패({type(e).__name__}): {e} — 이 관점만 건너뜀, 재실행 권장"`으로 대체.
        패스마다 `"▶ {lens} 결과:"`로 결과 즉시 출력하고 `reports` 리스트에 (lens, answer) 축적
     4) 마지막에 `"🔎 통합 감사 보고"` 헤더로 룰셋 요약(`[rule] name (event_ids 앞 3개)`) +
        `"🧠 LLM 판단형 3관점:"` 아래 `### {lens}` 별 결과 전부 출력. **맨 끝에 학습용
        면책 문구 1줄 추가**(참고 원본에는 없음 — work-units WO-006 범위가 요구):
        `⚠️ 본 보고는 합성 로그 기반 학습용 분석이며 실제 사고 판정이 아니다.`
   - `__main__` 무인자 분기 교체 — 기존 "전체 감사는 WO-006에서 구현 예정 — 지금은 --repl
     또는 질의 인자를 쓰세요" 안내 문구를 **제거**하고 `run_audit()` 호출로 교체.
     `--repl` 분기·질의 인자 분기·시작 배너(`OLLAMA_MODEL` 표기)는 그대로 유지
2. **참고 원본 이식 + 교체 2가지** — `/Users/vien/projects/agent-101/ledger_agent.py`의
   LENS_QUERIES(286~303행)·AUDIT_PASS_PROMPT(307~323행)·_principle_detail(326~331행)·
   run_audit(334~374행)·`__main__` 무인자 분기(410~412행)만 이식한다. 바꾸는 것은:
   (a) **백엔드 고정** — 원본의 `BACKEND` 변수 자리를 전부 `"ollama"` 리터럴로
   (`make_client("ollama")`, `agent_loop(..., backend="ollama")`). `BACKEND`/`GEMINI_MODEL`/
   `MODEL_HINT`/`LEDGER_BACKEND` 관련 분기·변수 일체 이식 금지(Q2·Q4 확정),
   (b) **AUDIT_PASS_PROMPT 상수 → 파일 로드** — 문자열 리터럴 대신 `prompts/audit_pass.md`
   로드(application-design §4 차이점 표 6행에서 확정된 설계 결정, 로직 차이 없음).
   그 외(통합 보고 끝 면책 문구 1줄 추가) 외에는 헤더·이모지·f-string 형식까지 원본 유지
3. **prompts/audit_pass.md 신규** — `prompts/ledger_analyst.md`와 같은 관례: 1행은 마크다운
   헤더(`# 배치 관점 패스 시스템 프롬프트`), 2행부터 본문. 본문은 참고 원본
   AUDIT_PASS_PROMPT 문자열 내용과 동일("너는 자동 배치 감사 파이프라인의 한 단계다. …
   최종 출력 형식(이것만 출력):\n발견: N건\n1. [무엇] 누가·언제(event_id) — 근거 수치\n2. ...").
   절대 금지 2항(질문·조건 요청·다음 단계 제안 금지 / 구조 설명·통계 요약·방향 나열 금지),
   원칙 3항(도구 확인 사실만·count_by 집계·발견마다 event_id/시각/수치 근거·
   "발견: 0건 (이상 없음)" 정직 종료), 출력 형식을 임의 수정 금지
4. **로더 일반화** — 기존 `_load_prompt()`(인자 없음, ledger_analyst.md 하드코딩)를
   경로 인자를 받도록 일반화한다: `_load_prompt(rel_path: str) -> str` (1행 헤더 제외 후
   strip — 로직 동일). 호출부 2곳: `SYSTEM_PROMPT = _load_prompt("prompts/ledger_analyst.md")`
   (값 불변), `AUDIT_PASS_PROMPT = _load_prompt("prompts/audit_pass.md")`.
   기존 테스트는 `_load_prompt`/`SYSTEM_PROMPT`를 참조하지 않음을 확인했으므로 안전한 변경
5. **기존 코드 동결 — 추가만** — 도구 5종(ledger_overview/query_events/count_by/
   get_vendor_registry/get_audit_principles)·`_row`·`MAX_ROWS`·`TOOL_IMPLS`·
   `TOOL_DECLARATIONS`·`run_once`·`run_repl`은 한 글자도 수정 금지. 허용되는 기존 라인
   변경은 정확히 3곳: `_load_prompt` 시그니처(설계 결정 4), `__main__` 무인자 분기
   (설계 결정 1), 모듈 docstring에 무인자 전체 감사 실행 예시 1줄 추가(선택)
6. **pytest는 LLM·네트워크 완전 불필요** — 새 테스트는 전부 가짜 client로 돌고 Ollama
   미기동 환경(CI)에서 통과해야 한다. FakeClient는 `tests/test_core.py` 패턴
   (`chat(*, model, messages, tools)` 시그니처, `SimpleNamespace(message=...)` 응답,
   `calls` 기록)을 따르되, 스크립트 항목이 Exception 인스턴스면 반환 대신 raise하도록
   확장한다(격리 검증용). 주입은 `monkeypatch.setattr(ledger_agent, "make_client", ...)` —
   run_audit이 모듈 네임스페이스의 `make_client`를 부르므로 이걸로 충분하고, 진짜
   `core.agent_loop`가 FakeClient와 함께 실제로 돈다. Ollama 스모크는 pytest에 넣지 말고
   hermes가 수동 실행으로 확인한다
7. **실데이터 기준값 (검증에 사용 가능)** — `run_rules()`는 실데이터에서 정확히 5건 검출
   (R-02/R-04/R-06/R-07/R-08 각 1건, WO-004에서 확정·스냅샷 고정됨). 패스 순서는
   temporal_pattern → reputation_trend → novel_residual. 도구 요청 없는 FakeClient 응답이면
   패스당 chat 호출 1회이므로, 응답 스크립트 [텍스트, 예외, 텍스트]로 두 번째 패스
   (reputation_trend)만 정확히 실패시킬 수 있다

## 컨텍스트 (필독 파일)
- `aidlc-docs/inception/work-units.md` — WO-006 범위·완료 기준 원본 (WO-007 제외 확정 포함)
- `aidlc-docs/inception/application-design.md` — §3 ledger_agent.py 계약(LENS_QUERIES/run_audit),
  §4 차이점 표 2행(Ollama 고정)·6행(audit_pass.md 파일 분리)·"동일 유지" 항목(관점별 독립
  패스 격리), §5 데이터 흐름, §6 에러 처리(패스 레벨 격리)
- `/Users/vien/projects/agent-101/ledger_agent.py` 281~413행 — 참고 원본. LENS_QUERIES/
  AUDIT_PASS_PROMPT/_principle_detail/run_audit/`__main__` 무인자 분기만 이식.
  `BACKEND`·`GEMINI_MODEL`·`MODEL_HINT` 이식 금지
- `ledger_agent.py` — 여기에 추가한다. 기존 도구 5종·TOOL_IMPLS·TOOL_DECLARATIONS·
  run_once·run_repl 수정 금지(설계 결정 5). `_load_prompt`·`__main__`만 허용된 변경
- `ledger_rules.py` — `run_rules() -> list[dict]` (finding: rule/name/event_ids/evidence)
  계약. 수정 금지, 호출만
- `core.py` — `agent_loop`/`make_client`/`_safe_path`/`OLLAMA_MODEL` 계약. 수정 금지, 사용만
- `knowledge/audit_principles.yaml` — 관점 3종 id(temporal_pattern/reputation_trend/
  novel_residual). `_principle_detail`이 읽는다. 수정 금지
- `prompts/ledger_analyst.md` — 1행 헤더 관례의 기준 (audit_pass.md가 같은 관례를 따름)
- `tests/test_core.py` — FakeClient/response/tool_call 헬퍼 패턴 (새 테스트가 준용)
- `.agent/work-orders/README.md` — 절대 금지 블록 + 게이트 규칙

## 작업 단계
1. `prompts/audit_pass.md` 작성 — 1행 헤더 + 참고 원본 AUDIT_PASS_PROMPT 본문 동일 이식
   (설계 결정 3).
2. `ledger_agent.py` 수정·추가 — `_load_prompt` 일반화(설계 결정 4) → TOOL_DECLARATIONS
   아래에 LENS_QUERIES(설계 주석 포함)·AUDIT_PASS_PROMPT 로드·`_principle_detail`·
   `run_audit()` 추가(설계 결정 1·2) → `__main__` 무인자 분기를 `run_audit()`으로 교체.
   모듈 docstring에 무인자 실행 예시 1줄 추가(선택).
3. 손실행 확인(LLM 무관): `.venv/bin/python -c "import ledger_agent; print(ledger_agent.AUDIT_PASS_PROMPT[:40]); print(list(ledger_agent.LENS_QUERIES)); print(ledger_agent._principle_detail('temporal_pattern')[:60])"`
   — 로드·키 순서·원칙 상세 반환 확인.
4. `tests/test_ledger_agent_run_audit.py` 작성 — `sys.path` 삽입은 test_core.py와 동일.
   FakeClient(예외 스크립트 지원)·response 헬퍼 준용. 검증 4그룹:
   1) **격리(핵심)** — `monkeypatch.setattr(ledger_agent, "make_client", ...)`로
      응답 스크립트 [정상 텍스트, RuntimeError, 정상 텍스트]인 FakeClient 주입 후
      `run_audit()` 실행(capsys로 출력 캡처): (a) 예외로 죽지 않고 완주, (b) 출력에 1부
      룰셋 결과(R-02/R-04/R-06/R-07/R-08 전부)와 temporal_pattern·novel_residual의 정상
      응답 텍스트 포함, (c) reputation_trend 결과가 "⚠️ 패스 실패(RuntimeError"와
      "이 관점만 건너뜀, 재실행 권장" 문구로 대체됨, (d) "통합 감사 보고" 헤더와
      면책 문구("합성 로그 기반 학습용 분석") 포함.
   2) **순서** — 호출 순서 기록 리스트를 두고 `monkeypatch.setattr(ledger_rules,
      "run_rules", 기록wrapper)`(실결과 반환 유지) + FakeClient.chat에서 기록:
      "rules"가 첫 "llm"보다 먼저다(룰셋이 항상 1부).
   3) **프롬프트 계약** — 전 패스 정상 완주 시나리오에서: (a) FakeClient.calls가 3회,
      각 호출의 `messages[0] == {"role": "system", "content": ledger_agent.AUDIT_PASS_PROMPT}`
      (3패스 동일 시스템 프롬프트), (b) i번째 호출의 user 메시지에 해당 lens의
      LENS_QUERIES 지시문과 "감사 관점(이것만 본다)" 및 해당 원칙 id 포함(원칙 상세 주입),
      (c) `list(LENS_QUERIES) == ["temporal_pattern", "reputation_trend", "novel_residual"]`
      — 키 집합·순서 정확.
   4) **audit_pass.md 내용** — 파일 1행이 "# "로 시작(헤더 관례), 본문(=AUDIT_PASS_PROMPT)에
      핵심 문구 포함: "질문·조건 요청"(질문 금지), "event_id"(근거 필수),
      "발견: 0건 (이상 없음)"(0건 정직 보고), "발견: N건"(출력 형식). 그리고
      `AUDIT_PASS_PROMPT`가 "#"으로 시작하지 않음(헤더 제외 로드 확인).
5. 검증 실행: `.venv/bin/pytest` 전체 통과(기존 4개 테스트 파일 포함, Ollama 미기동 상태),
   `grep -iE "gemini|genai|openai|anthropic|api_key|LEDGER_BACKEND" ledger_agent.py` 무히트,
   `grep -E "MODEL_HINT|^BACKEND" ledger_agent.py` 무히트,
   `grep -n "WO-006에서 구현 예정" ledger_agent.py` 무히트(안내 문구 제거 확인),
   `git diff wo/006 대비 ledger_agent.py`에서 도구 5종·_row·MAX_ROWS·TOOL_IMPLS·
   TOOL_DECLARATIONS·run_once·run_repl 본문 무변경 확인(허용 변경 3곳만),
   `git status --porcelain data/ledger/ aidlc-docs/` 출력 없음,
   core.py·store.py·ledger_rules.py·scripts/build_ledger.py·prompts/ledger_analyst.md·
   knowledge/audit_principles.yaml·tests/test_ledger_tools.py 무변경 확인.
6. **Ollama 스모크(수동, pytest 밖)**: Ollama 기동 상태에서 `.venv/bin/python ledger_agent.py`
   (무인자) 실행 — 1부 룰셋 5건 → 📌 LLM 패스 1/3~3/3(각 패스에서 🔧 도구 호출 로그 확인) →
   통합 감사 보고(룰 요약 + 3관점 + 면책 문구)까지 에러 없이 완주하는지 확인.
   temporal/reputation 패스 출력이 event_id·수치 근거 형식을 따르는지, novel_residual이
   무발견 시 "발견: 0건"으로 끝나는지 관찰 기록(탐지 성공 자체는 로컬 모델 비결정성상
   강제하지 않음 — review 레인은 도구 호출 로그로 탐사 과정을 확인).
   `--repl`·단건 질의 경로가 기존대로 동작하는지 1회씩 확인. TURN_LOG에 커맨드·관찰 기재.
7. 전 스위트 그린 + TURN_LOG(Commands 전수 기재) + 상태 `검증 대기` (커밋은 wo/006에만)

## 완료 기준
- [ ] `.venv/bin/pytest` 전부 통과 — LLM·네트워크·Ollama 기동 불필요 (CI 조건.
      Ollama 스모크는 아래 별도 항목이며 pytest에 포함 금지)
- [ ] 검증 그룹 1 존재·통과: 한 패스 강제 예외 시 완주 + 룰 5종·나머지 2관점 결과 보존 +
      실패 관점만 "⚠️ 패스 실패(…) — 이 관점만 건너뜀, 재실행 권장" 대체 + 면책 문구 출력
- [ ] 검증 그룹 2 존재·통과: run_rules 실행이 첫 agent_loop(chat) 호출보다 항상 먼저
- [ ] 검증 그룹 3 존재·통과: 3패스 전부 system_prompt == AUDIT_PASS_PROMPT 동일,
      패스별 user 프롬프트에 원칙 상세+지시문 주입, LENS_QUERIES 키 == 정확히
      {temporal_pattern, reputation_trend, novel_residual} (순서 포함)
- [ ] 검증 그룹 4 존재·통과: audit_pass.md 1행 헤더 관례 + 질문 금지·event_id 근거·
      "발견: 0건 (이상 없음)"·"발견: N건" 핵심 문구 포함 + 헤더 제외 로드
- [ ] 계약 준수: LENS_QUERIES 3종 지시문·AUDIT_PASS_PROMPT 본문이 참고 원본과 문구 동일
      (룰 중복 회피 지시 포함, 창작·수정 없음), `_principle_detail` 동작 동일(미존재 id → ""),
      run_audit 출력 헤더·형식("1부 · 룰셋 감사"/"📌 LLM 패스 i/3"/"통합 감사 보고")이
      설계 결정 1과 일치, client는 패스 간 재사용 1개, contents는 패스마다 독립
- [ ] `__main__` 무인자 실행이 `run_audit()` 호출로 교체되고 "WO-006에서 구현 예정" 문구
      제거(`grep` 무히트), `--repl`·질의 인자 분기 무변경
- [ ] 기존 코드 동결 준수: 도구 5종·`_row`·MAX_ROWS·TOOL_IMPLS·TOOL_DECLARATIONS·
      run_once·run_repl diff 없음 — 허용 변경은 `_load_prompt` 일반화·`__main__` 무인자
      분기·docstring 1줄뿐. `tests/test_ledger_tools.py` 포함 기존 테스트 전부 그린 유지
- [ ] `grep -iE "gemini|genai|openai|anthropic|api_key|LEDGER_BACKEND" ledger_agent.py`
      무히트(exit 1) — Ollama 고정(Q2·Q4), `MODEL_HINT`·`BACKEND` 변수 이식 없음
- [ ] **Ollama 스모크(수동)**: `.venv/bin/python ledger_agent.py` 무인자 1커맨드로
      1부(룰 5건) + 2부(3관점, 도구 호출 로그 확인) + 통합 요약 + 면책 문구까지 완주.
      TURN_LOG에 기록 (내용 품질·탐지 성공은 판정하지 않되 근거 형식·0건 처리 관찰 기재)
- [ ] `git status --porcelain data/ledger/` 출력 없음 — 산출물 무변경(읽기 전용 준수)
- [ ] core.py·store.py·ledger_rules.py·scripts/build_ledger.py·prompts/ledger_analyst.md·
      knowledge/audit_principles.yaml·tests/test_ledger_tools.py 무변경(커밋 diff에 미포함)
- [ ] `git status --porcelain aidlc-docs/` 출력 없음 — aidlc-docs 무변경
- [ ] requirements.txt·.env.example·.gitignore 무변경 (의존성·env 키·ignore 패턴 추가 없음)
- [ ] 전 스위트 그린, wo/006에만 커밋

## 금지 사항
- 절대 금지 블록 준수
- `aidlc-docs/` 하위 일체 수정 금지 (aidlc-state.md 포함 — 오케스트레이터 관리)
- 기존 도구 5종·`_row`·MAX_ROWS·TOOL_IMPLS·TOOL_DECLARATIONS·run_once·run_repl 수정 금지 —
  이 WO는 추가 전용(허용 변경 3곳: `_load_prompt` 일반화, `__main__` 무인자 분기, docstring)
- LENS_QUERIES 지시문·AUDIT_PASS_PROMPT 본문 창작·수정 금지 — 참고 원본 문구 동일 이식.
  reputation_trend에 원본에 없는 문구 추가 금지
- 참고 원본의 `BACKEND`·`GEMINI_MODEL`·`MODEL_HINT`·`LEDGER_BACKEND` 등 백엔드 분기·유료 API
  코드 이식 금지 (Q2·Q4 확정 — `make_client("ollama")`·`backend="ollama"` 리터럴 고정)
- core.py / store.py / ledger_rules.py / scripts/build_ledger.py /
  prompts/ledger_analyst.md / knowledge/audit_principles.yaml / tests/test_ledger_tools.py
  수정 금지 (전부 완료·머지됨), `data/ledger/` 산출물 변경·재생성 금지,
  `store.save_ledger` 호출 금지 (감사는 읽기 전용)
- run_audit에서 관점 패스 실패를 전체 실패로 전파 금지 — try/except 격리는 계약이다.
  반대로 except를 룰셋 실행(1부)까지 감싸는 것도 금지(룰 실패는 그대로 죽어야 버그가 보임)
- pytest에 Ollama/LLM/네트워크 의존 테스트 삽입 금지 — 스모크는 수동 확인 전용
- requirements.txt에 의존성 추가 금지, .env.example에 키 추가 금지

security-sensitive: no — WO-003가 만든 고정 시드 합성 가짜 원장(허구 주소·금액·평판)을
읽기 전용으로 감사하는 순회 로직·한국어 프롬프트 텍스트·가짜 client 기반 테스트만 작성한다.
실 API 키·자격증명·PII·실결제가 전혀 없고, LLM 호출도 로컬 Ollama뿐이라 외부 네트워크
전송이 없으며, 산출물 데이터도 변경하지 않는다.
