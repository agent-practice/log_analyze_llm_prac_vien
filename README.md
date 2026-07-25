# 결제 원장 감사 에이전트

합성 결제 데이터를 사용해 감사 에이전트의 구조와 분석 과정을 학습하는 프로젝트입니다.

## 셋업

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

`.env.example`을 참고해 로컬 Ollama 연결 환경을 설정합니다.

## 실행 예정 커맨드

다음 커맨드는 후속 작업 단위에서 구현될 예정입니다.

```sh
# 합성 원장 생성 (예정)
.venv/bin/python scripts/build_ledger.py

# 결정적 룰 감사 (예정)
.venv/bin/python ledger_rules.py

# 원장 감사 에이전트 실행 (예정)
.venv/bin/python ledger_agent.py
```

## 디렉터리 구조

```text
prompts/       프롬프트 파일
knowledge/     감사 지식 파일
scripts/       생성·보조 스크립트
data/ledger/   합성 원장 산출물
docs/          스키마와 프로젝트 문서
tests/         자동화 테스트
work-orders/   작업 지시서
aidlc-docs/    오케스트레이터 관리 영역
```

`aidlc-docs/`는 오케스트레이터가 관리하는 영역입니다.
