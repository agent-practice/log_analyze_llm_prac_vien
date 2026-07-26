# WO-100: 프로젝트 스캐폴드 — 디렉터리 골격·의존성·환경 예시·스키마 문서 이식
상태: 검증 대기
작성: Fable / 실행: hermes
워크트리 게이트: `wo/100` 브랜치 (README 규칙)

## 목표
빈 레포에 이후 WO-101~105가 올라탈 구조·의존성·환경 예시를 깐다. 결제 원장 이상행위 감사
에이전트(학습용)의 기반 작업이며, 범위·완료 기준의 원본은 `aidlc-docs/inception/work-units.md`의
WO-100 섹션이다. 스토리지·LLM 백엔드·산출물 커밋 정책은 `aidlc-docs/inception/open-questions.md`의
Q1~Q4 사용자 확정값(2026-07-26)을 그대로 따른다.

## 설계 결정 (변경 금지)
1. **스토리지는 JSONL + JSON 파일 확정 (Q1)** — SQLite/MongoDB 관련 코드·의존성·문서 표기를
   추가하지 말 것. 이식하는 스키마 문서의 저장소 절도 store.py/JSONL 기준으로 고쳐 쓴다.
2. **LLM 백엔드는 로컬 Ollama qwen3:14b만 (Q2)** — 유료 API(OpenAI/Gemini/Anthropic 등) 코드,
   의존성, env 키를 넣지 말 것. 백엔드 어댑터를 다루려던 WO-106은 범위 제외 확정(Q4).
3. **이 WO는 스캐폴드만** — core.py / store.py / ledger_rules.py / ledger_agent.py /
   scripts/build_ledger.py 등 실제 로직 코드는 한 줄도 작성 금지. 각각 WO-101/102/103/104/105 소관.
4. **룰 5종·LLM 3관점 정의는 이후 WO에서 참고 구현과 동일하게 구현된다** — 이 WO에서 임의로
   다른 임계값·룰 구조·관점 정의를 예단해 README나 문서에 쓰지 말 것. 문서에는 커맨드 이름과
   디렉터리 안내 수준만 적는다.
5. **data/ledger 산출물은 커밋 대상 (Q3)** — .gitignore에 data/ledger 관련 패턴을 넣지 말 것.
   .gitignore는 `.venv`만 제외한다.
6. **`aidlc-docs/aidlc-state.md`는 오케스트레이터가 관리 중** — 이 WO에서 생성·수정·초기화하지
   말 것 (work-units.md 원문의 "aidlc-state.md 초기화" 항목은 오케스트레이터 소관으로 이관됨).

## 컨텍스트 (필독 파일)
- `aidlc-docs/inception/work-units.md` — WO-100 범위·완료 기준 원본
- `aidlc-docs/inception/open-questions.md` — Q1~Q5 확정값 (설계 결정의 근거)
- `aidlc-docs/inception/application-design.md` — 디렉터리·모듈 구조가 왜 이 모양인지
- `/Users/vien/projects/agent-101/docs/agent-ledger-schema.md` — 이식 원본. "2. 포맷" 절에만
  MongoDB 표기(저장소·vendors 컬렉션)가 있으니 그 절만 고치고 필드 정의는 그대로 둘 것
- `.agent/work-orders/README.md` — 절대 금지 블록 + 게이트 규칙

## 작업 단계
1. 디렉터리 골격 생성: `prompts/ knowledge/ scripts/ data/ledger/ docs/ tests/ work-orders/`
   (빈 디렉터리는 `.gitkeep`으로 git에 유지)
2. `requirements.txt` 작성: ollama, python-dotenv, PyYAML, pytest — 이 4개만. 버전 핀 여부는
   자유이나 추가 패키지 금지
3. `.env.example` 작성: `OLLAMA_HOST`(예: http://localhost:11434), `OLLAMA_MODEL`(qwen3:14b) 2키만
4. `.gitignore` 작성: `.venv` 제외만. data/ledger 산출물 패턴 추가 금지 (설계 결정 5)
5. `README.md` 뼈대 작성: 프로젝트 한 줄 소개(학습용·합성 데이터 명시), 셋업(venv + pip install),
   실행 예정 커맨드 3종 — build(`scripts/build_ledger.py`) / rules(`ledger_rules.py`) /
   audit(`ledger_agent.py`) — 은 "예정"으로 표기, 디렉터리 구조 안내. aidlc-docs/는 오케스트레이터
   관리 영역이라고 명시
6. `docs/agent-ledger-schema.md` 이식: 참고 원본을 복사한 뒤 "2. 포맷" 절의 저장소 서술(MongoDB,
   mongod, 컬렉션 표기)만 store.py 3함수(save_ledger/load_events/load_vendors) + JSONL/JSON 파일
   기준으로 고쳐 쓰기. 필드 정의·탐지 시나리오·원칙 서술은 원문 그대로 유지
7. 검증 실행: venv 생성·설치 exit 0, `grep -i mongo docs/agent-ledger-schema.md` 무히트,
   `.venv/bin/pytest` 가 수집 에러 없이 종료(테스트 0건 허용)
8. 전 스위트 그린 + TURN_LOG(Commands 전수 기재) + 상태 `검증 대기` (커밋은 wo/100에만)

## 완료 기준
- [ ] `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt` exit 0
- [ ] `grep -i mongo docs/agent-ledger-schema.md` 무히트(exit 1)이고, 해당 문서 저장소 절이
      store.py/JSONL+JSON 기준으로 서술됨 (필드 정의는 원본과 동일)
- [ ] `grep -E "build_ledger|ledger_rules|ledger_agent" README.md` 3종 모두 히트 —
      실행 예정 커맨드 3종(build/rules/audit) 명시 확인
- [ ] `ls -d prompts knowledge scripts data/ledger docs tests work-orders` exit 0 — 골격 7종 존재
- [ ] `grep -F ".venv" .gitignore` 히트, `grep -i "data/ledger" .gitignore` 무히트
- [ ] `git status --porcelain aidlc-docs/` 출력 없음 — aidlc-docs 무변경 (특히 aidlc-state.md)
- [ ] 로직 파일 부재: core.py, store.py, ledger_rules.py, ledger_agent.py,
      scripts/build_ledger.py 전부 미존재
- [ ] 전 스위트 그린, wo/100에만 커밋

## 금지 사항
- 절대 금지 블록 준수
- `aidlc-docs/` 하위 일체 수정 금지 (aidlc-state.md 포함 — 오케스트레이터 관리)
- SQLite/MongoDB/유료 API 관련 코드·의존성·env 키·문서 표기 추가 금지
- 실제 로직 코드(core.py, store.py, ledger_rules.py, ledger_agent.py, build_ledger.py) 작성 금지
- 룰 임계값·관점 정의를 이 WO 문서·README에 예단 기재 금지 (이후 WO에서 참고 구현과 동일 구현)
- 이식 문서의 필드 정의·탐지 시나리오 임의 변경 금지 (저장소 절만 수정)

security-sensitive: no — 합성 가짜 결제 데이터만 다루며 실 API 키·PII·실결제 연동이 전혀 없음
