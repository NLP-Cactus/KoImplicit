# KoImplicit

한국어 다중턴 대화에서 화자·청자·담화 대상 전환에 따른 LLM의 생략 주어 추적 능력을 평가하는 연구 저장소다.

팀 검토 자료: [국문 최종보고서 Word](docs/KoImplicit_최종보고서_국문.docx), [보고서 HTML](docs/KoImplicit_최종보고서_국문.html), [발표 초안](docs/최종발표_초안.md), [실험 결과와 파일 안내](results/runs/20261209_balanced420_cli/README.md). 보고서는 한국어 검수본이며 영어 제출본 번역은 검토 후 진행한다.

**데이터 원칙(2026-10-10 확정)**: 국립국어원 말뭉치를 사용하지 않는다. 모든 평가 대화는 독립 설계한 시나리오로 새로 작성하고, 생성 출처·검수 이력을 기록한다. 절차는 [docs/데이터셋_구축방법.md](docs/데이터셋_구축방법.md)를 따른다.

현재 상태(2026-10-30): **[Batch 2 개발셋 99개](datasets/batch2_dev_v1/README.md)**를 고정하고, 단일 정답이 있는 94개로 구독 CLI 선택형 예비 실험을 완료했다. GPT-6.1 Sol은 목표 발화만 51/94 → 전체 문맥 94/94, Claude Sonnet 5.5는 52/94 → 90/94였다. [실험 기록](results/runs/20261030_163015_batch2_dev_benchmark/README.md)과 [결과 HTML](results/analysis/batch2_dev_benchmark.html)에 조건별 결과와 한계를 정리했다. 개발 단계 결과이며, 기존 검수 상태(candidate 93개, adjudicated 6개)를 유지한다. 아래 실행 예시는 초기 Pilot 경로를 사용한다.

후속 비교로 Haiku 5.5도 같은 조건에서 실행했다. 목표 발화만 30/94 → 전체 문맥 63/94였으며, [세 모델 비교 HTML](results/analysis/batch2_model_comparison.html)과 [후속 실행 기록](results/runs/20261030_164728_batch2_haiku_followup/README.md)에 역할별 오류와 형식 오류를 구분해 정리했다.

신규 [600개 후보](datasets/expansion600_v1/README.md)도 기존 99개와 분리해 생성하고 두 모델의 Local/Full 검수 2,400건을 완료했다. 문항 검수 통과는 500개, 비교 쌍 설계까지 추가 확인 표시가 없는 문항은 404개이며, 나머지 196개는 [확인 목록 HTML](results/analysis/expansion600_review.html)에 정리했다. 30개는 의도적 모호성 대조군으로 정답을 비워 두었다. 전부 candidate 상태이고 본 평가는 아직 실행하지 않았다.

2026-10-31에는 [600개 교정본 v2](datasets/expansion600_v2/README.md)를 만들었다. 179개의 문장을 수정하고, 비교 문항을 포함한 339개를 두 모델로 다시 검수했다. 나머지 261개는 원문과 기존 판정을 유지했다. 확인 대상은 196개에서 81개(문장·해석 71개, 비교 쌍 설계만 10개)로 줄었다. [수정 전후 및 재검수 HTML](results/analysis/expansion600_v2_review.html)에서 남은 항목과 수정 근거를 확인하고 결과를 내려받을 수 있다. 원본과 정답은 보존했으며, 모든 문항은 여전히 후보 상태다. 재검수의 배치 크기와 답 형식 검사도 바뀌었으므로 판정 변화 전체를 문장 수정 효과로 해석하지 않는다.

2026-12-09에는 사람 후속 검수 81개를 접수한 뒤 확인 대상 42개를 제외하고, [유형별 균형 후보 420개](datasets/expansion420_balanced_v1/README.md)를 선정했다. A/B/C/D/N 각 84개이며 세부 조건도 균등하게 맞췄다. 단일 정답 후보 129개는 예비로, 모호성 대조군 9개는 별도로 보존했다. 선정 목록과 문장·정답은 고정했지만, 검수 상태는 candidate이고 모델 평가는 아직 실행하지 않았다.

## 설치와 검증

2026-12-10에는 420개 후보로 [네 모델 CLI 탐색 실험](results/runs/20261209_balanced420_cli/README.md)을 완료했다. 전체 문맥 선택형 정확도는 GPT-6 Luna 404/420, GPT-6.2 Sol 420/420, Claude Haiku 5.5 232/420, Claude Sonnet 5.5 402/420이다. 세 조건 총 5,040개 결과를 저장했으며 무응답은 없다. 검수 상태는 candidate로 유지했고, 상세 응답은 Git 제외 경로에 보관한다.

Python 3.10 이상, 의존성은 `pydantic`뿐이다. 실제 API provider는 표준 라이브러리 `urllib`로 호출한다.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e .
.venv\Scripts\python -m koimplicit status
.venv\Scripts\python -m unittest discover -s tests
```

## 파이프라인 실행 순서

```powershell
# 1. 시나리오 명세 확인
python -m koimplicit scenarios --file datasets/scenarios/pilot_v0.jsonl --list

# 2. (선택) 시나리오로 대화 초안 생성. API 키 없이 mock으로 형식 검증 가능
python -m koimplicit generate --scenarios datasets/scenarios/pilot_v0.jsonl --model mock --out data/generated/mock_test

# 3. 자동 검증과 변형 pair 대조 (오류·문제가 있으면 종료 코드 1)
python -m koimplicit validate --dataset datasets/pilot_v0 --scenarios datasets/scenarios/pilot_v0.jsonl --out datasets/pilot_v0/validation_report.json --strict
python -m koimplicit pairs --dataset datasets/pilot_v0 --out datasets/pilot_v0/pairs.json

# 4. 사람이 읽는 Pilot Review 문서
python -m koimplicit review-doc --dataset datasets/pilot_v0 --scenarios datasets/scenarios/pilot_v0.jsonl --out datasets/pilot_v0/review.md

# 5. 사람 검수 (검수 파일은 Git 제외). sample_id는 시트에 나오지 않고 id_map.json에만 있다
python -m koimplicit annotate sheets --dataset datasets/pilot_v0 --annotators 검수자1,검수자2 --condition local --out annotations/controlled/pilot_v0   # Local 먼저
python -m koimplicit annotate sheets --dataset datasets/pilot_v0 --annotators 검수자1,검수자2 --condition full  --out annotations/controlled/pilot_v0
python -m koimplicit annotate agreement --sheets annotations/controlled/pilot_v0/sheet_full_검수자1.csv annotations/controlled/pilot_v0/sheet_full_검수자2.csv annotations/controlled/pilot_v0/sheet_local_검수자1.csv annotations/controlled/pilot_v0/sheet_local_검수자2.csv --out annotations/controlled/pilot_v0/agreement.json
python -m koimplicit annotate pair-sheet --dataset datasets/pilot_v0 --out annotations/controlled/pilot_v0/pair_sheet.csv
python -m koimplicit annotate adjudicate --dataset datasets/pilot_v0 --sheets annotations/controlled/pilot_v0/sheet_full_검수자1.csv annotations/controlled/pilot_v0/sheet_full_검수자2.csv annotations/controlled/pilot_v0/sheet_local_검수자1.csv annotations/controlled/pilot_v0/sheet_local_검수자2.csv --decisions annotations/controlled/pilot_v0/adjudication.csv --out annotations/controlled/pilot_v0/labels_adjudicated.jsonl

# 6. 조정 라벨을 새 버전으로 동결한 뒤 공식 payload 생성 (accepted만 포함, 누수 검사 자동 실행)
mkdir datasets\pilot_v1; copy datasets\pilot_v0\dialogues.jsonl datasets\pilot_v1\; copy annotations\controlled\pilot_v0\labels_adjudicated.jsonl datasets\pilot_v1\labels.jsonl
python -m koimplicit validate --dataset datasets/pilot_v1 --strict
python -m koimplicit payload --dataset datasets/pilot_v1 --out data/processed/pilot_v1

#    검수 전 점검용 payload (결과는 공식 평가가 아니다)
python -m koimplicit payload --dataset datasets/pilot_v0 --out data/processed/pilot_v0 --include-unreviewed

# 7. 벤치마크 (mock / anthropic / openai). 조건: full_mcq, target_only_mcq, full_qa. 검수 전 표본은 --allow-unreviewed가 있어야 실행된다
python -m koimplicit benchmark --items data/processed/pilot_v0/items.jsonl --gold data/processed/pilot_v0/gold.jsonl --model mock --conditions full_mcq,target_only_mcq --run-dir results/runs/20261010_mock_pilot_v0 --allow-unreviewed
python -m koimplicit benchmark --items data/processed/pilot_v0/items.jsonl --gold data/processed/pilot_v0/gold.jsonl --model mock --conditions full_qa --prompt prompts/qa_v1.json --run-dir results/runs/20261010_mock_pilot_v0_qa --allow-unreviewed

# 8. 휴리스틱 기준선과 지표 재계산(+ scenario 단위 cluster bootstrap)
python -m koimplicit baselines --items data/processed/pilot_v0/items.jsonl --gold data/processed/pilot_v0/gold.jsonl --out results/analysis/pilot_v0_baselines
python -m koimplicit metrics --normalized results/runs/20261010_mock_pilot_v0/normalized.jsonl --gold data/processed/pilot_v0/gold.jsonl --n-boot 2000 --out results/analysis/pilot_v0_mock_metrics.json
```

구독 CLI로도 돌릴 수 있다(`--model claude_code_cli`, `--model codex_cli`). 각각 `claude -p`와 `codex exec`를 subprocess로 부르며 로그인만 되어 있으면 된다. 에이전트용 시스템 프롬프트가 붙고 디코딩 설정 통제가 약하며 CLI가 자동 갱신되므로 **개발·pilot 점검용**이다. 정식 수치는 API provider로 낸다.

실제 모델을 쓰려면 `configs/models.json`의 모델 라벨을 고르고 환경 변수를 설정한다. 코드는 `.env`를 읽지 않으므로 셸에서 직접 설정한다(`$env:ANTHROPIC_API_KEY="..."`). `openai_candidate`의 `model_id`는 팀이 정한 뒤 채운다. 같은 `--run-dir`는 같은 모델·프롬프트·입력일 때만 재사용되며 캐시로 재개된다.

## 폴더 구조

```text
KoImplicit/
├── datasets/                      # 독립 창작 데이터(Git 추적)
│   ├── scenarios/pilot_v0.jsonl   # 시나리오 명세(조건·의도·변형 선언)
│   └── pilot_v0/                  # dialogues.jsonl(모델 노출 가능) + labels.jsonl(정답·메타, 비노출)
│       ├── review.md / pairs.json / validation_report.json
├── src/koimplicit/
│   ├── schema.py                  # Pydantic 스키마, 파생 변수(역할·shift·거리·distractor)
│   ├── scenarios.py / generate.py / variations.py
│   ├── validate.py / annotation.py / payload.py
│   ├── runner.py / normalize.py / metrics.py / bootstrap.py / baselines.py / benchmark.py
│   └── providers/                 # dry, mock, anthropic, openai_chat
├── prompts/                       # mcq_v1, qa_v1, generate_v1
├── configs/                       # study.json(범위·변수·경로), models.json(모델별 설정·단가)
├── docs/                          # 데이터셋_구축방법.md(현행), 설계 이력
├── data/processed/                # payload 출력(Git 제외)
├── annotations/controlled/        # 검수 시트·조정(Git 제외)
└── results/                       # runs(실행 기록), analysis(Git 제외)
```

## 핵심 규칙

- 역할(speaker / addressee / third_party)은 항상 **목표 발화의 화자 기준**으로 계산한다. 3인 대화의 청자는 호격·2인칭 표현 또는 인접쌍+내용으로 확정하고, 못 하면 비운다.
- `speaker_changed`와 `referent_changed`는 별개 변수다. anchor(이전 참조 대상)는 작성자가 시나리오에서 선언하며(경험자·대주어 포함 규칙), 없으면 `None`이지 `False`가 아니다. 검수자는 인물·청자·확정 여부·충분성·자연스러움만 판정한다.
- 정답이 불명확하면 `gold_referent_id`를 비운다(S03-novocative가 그 예다).
- `dialogues.jsonl`과 `items.jsonl`에는 정답·anchor·distractor·작성 근거가 없다. 후보는 중립 ID(E1..)로 노출되고 `payload`가 실제 파일로 누수를 검사한다.
- `annotation_status=accepted`가 아닌 표본은 공식 평가셋에 들어가지 않는다. `--allow-unreviewed` 실행은 결과에 `contains_unreviewed`로 표시된다.
- 같은 시나리오의 변형은 독립 표본이 아니다. bootstrap과 pair 지표는 `scenario_id`를 cluster로 쓴다. `pairs`의 단일 변수 판정은 자동 구조 검사이며 사람의 pair 판정이 끝나야 minimal pair로 보고한다.

## 설계 문서

- 현행: [docs/데이터셋_구축방법.md](docs/데이터셋_구축방법.md), [AGENTS.md](AGENTS.md)
- 이력: [최종설계안.md](최종설계안.md) v2.0(연구 질문·지표 정의는 유지, 말뭉치 확보 절차는 폐기), [독립검증_2026-10.md](독립검증_2026-10.md), `docs/`의 이전 가이드
