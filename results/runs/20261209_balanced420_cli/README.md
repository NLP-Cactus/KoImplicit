# 420개 · 네 모델 구독 CLI 실험

2026-12-09 사용자가 GPT-6 Luna / GPT-6.2 Sol / Claude Haiku 5.5 / Claude Sonnet 5.5 비교 실행을 요청했다. 유형별 균형 후보 `expansion420_balanced_v1` 420개에 목표 발화만 MCQ, 전체 문맥 MCQ, 전체 문맥 QA를 각각 적용한다. 계획은 5,040개 응답이다. 실행 완료 여부는 `completion.json`, 결과 분석 완료 여부는 `analysis.json` 및 `verification.json`으로 확인한다. 완료 기록이 없으면 실행 중 또는 중단 상태다.

## 완료 결과 (2026-12-10)

한국 시각 2026-12-10 08:44:42에 수집, 08:44:59에 분석·검증을 완료했다. 모델별·조건별 420개씩 총 5,040개 결과를 확보했고, 고유 평가 키 5,040개와 원본 데이터 해시 일치를 확인했다. 양 서비스의 한도 대기 후 자동 재개가 작동했다.

| 모델 | 목표 발화만 MCQ | 전체 문맥 MCQ | 전체 문맥 QA | MCQ 문맥 이득 |
|---|---:|---:|---:|---:|
| GPT-6 Luna | 127/420 (30.2%) | 404/420 (96.2%) | 403/420 (96.0%) | +66.0 pp |
| GPT-6.2 Sol | 146/420 (34.8%) | 420/420 (100.0%) | 419/420 (99.8%) | +65.2 pp |
| Claude Haiku 5.5 | 96/420 (22.9%) | 232/420 (55.2%) | 193/420 (46.0%) | +32.4 pp |
| Claude Sonnet 5.5 | 162/420 (38.6%) | 402/420 (95.7%) | 412/420 (98.1%) | +57.1 pp |

형식 오류 26건, QA 이름 매핑 불가 6건은 오답에 포함했다. 무응답은 0건이다. 성공한 동일 payload의 캐시 재사용으로 결과 수와 실제 호출 수는 다르다. 호출 로그 4,605건 중 성공 응답 4,564건·실패 시도 41건이며, 감시 프로세스 내부의 추가 한도 대기 시도는 별도 `watch_events.jsonl`에 기록했다. 이 수치는 API 과금 내역이 아니다.

CLI 버전은 Codex 0.167.0, Claude Code 2.1.337이다. 네 모델 모두 medium 설정을 사용했다. 2026-12-10 팀 공유 요청에 따라 이 실험의 원본 응답, 캐시, 입력, 프롬프트, 상세 분석과 공유용 HTML·JSON·CSV를 Git 추적에 포함했다. 개인 검수 원문과 다른 프로젝트의 참고 보고서는 계속 제외한다. 시나리오 단위 bootstrap 신뢰구간과 유형별 결과는 `analysis.json`을 따른다.

## 발표자료 제작 시 먼저 볼 파일

| 목적 | 파일 |
|---|---|
| 결과를 한눈에 보기 | [결과 HTML](../../analysis/balanced420_cli.html) |
| 모델별 정확도, 신뢰구간, 문맥 이득, 기준선, 유형별 지표 | [analysis.json](analysis.json) |
| 문항별 정답, 모델 답변, 출력 원문, 채점 상태 | [문항별 CSV](per_sample.csv) |
| 각 모델과 조건의 결과만 확인 | `<모델>/<조건>_0/metrics.json`, `<모델>/<조건>_1/metrics.json` (각 210개씩 두 묶음) |
| 입력과 실행 설정 확인 | [plan.json](plan.json), `inputs/`, `mcq_v1.json`, `qa_v1.json` |
| 한도 재개 및 원문 응답 감사 | `watch_events.jsonl`, `<모델>/<조건>_<묶음>/calls.jsonl`, `responses.jsonl`, `cache/` |

모델 폴더 이름은 `luna`, `sol`, `haiku`, `sonnet`이다. 조건은 `target_only_mcq`, `full_mcq`, `full_qa`다. 슬라이드에는 210개짜리 한 묶음의 점수가 아닌, 두 묶음을 합친 `analysis.json`의 420개 기준 점수를 사용한다. 저장된 캐시를 삭제한 뒤 원문 답을 다시 생성하는 것은 이번 기록의 재현이 아니다.

국문 보고서의 오답 선택 역할 및 pair 기술통계는 [report_support.json](report_support.json)에 추가 집계했다. 기존 `joined.jsonl`과 `exploratory_pair_rows.jsonl`에서 유효 형식 오답의 예측 역할과 Full MCQ pair의 both_correct/harm/recovery를 세었으며, 원본 `analysis.json`과 실행 결과를 변경하거나 모델을 추가 호출하지 않았다. 이 집계는 독립 검증된 추론 원인이나 최소쌍 인과 효과를 뜻하지 않는다.

## Luna–Haiku 격차 추가 집계 (2026-12-26)

한국통신학회 논문 준비를 위해 사용자 요청으로 [gap_analysis.json](gap_analysis.json)을 추가했다. `scripts/analyze_balanced420_gap.py`가 저장된 `joined.jsonl`·`calls.jsonl`·데이터셋 `dialogues.jsonl`만 읽는다. 모델 추가 호출, 정답·프롬프트·점수 변경은 없다. 결과를 본 뒤 정한 탐색 분석이다.

| Full MCQ 항목 | Luna | Haiku |
|---|---:|---:|
| 청자 문항 정확도 | 100/105 (95.2%) | 44/105 (41.9%) |
| 유효 형식 오답 | 13 | 182 |
| 그중 현재 화자 선택 | 10 | 143 |
| 그중 목표 발화만 MCQ와 같은 답 | 8 | 132 |
| 한 모델만 정답인 문항 | 175 (Luna만) | 3 (Haiku만) |

Luna − Haiku Full MCQ 차이는 +41.0%p(시나리오 cluster bootstrap 95% 구간 +34.9 ~ +46.5)다. Luna는 Codex CLI 기록상 reasoning 토큰이 모든 호출에서 0이다. Haiku는 출력 토큰이 30을 넘은 Full MCQ 78문항에서 75개(96.2%), 나머지 342문항에서 157개(45.9%)를 맞혔다. Full QA도 63/69(91.3%), 130/351(37.0%)이다. Claude CLI는 thinking 토큰을 따로 보고하지 않으므로 긴 출력은 adaptive thinking의 대리 지표이며, 사고 여부를 모델이 정하므로 관찰 결과이지 인과 효과가 아니다. 생성 모델별 Haiku Full MCQ는 gpt-6.1-sol 123/241(51.0%), claude-sonnet-5-5 109/179(60.9%)다.

```sh
PYTHONPATH=src .venv/bin/python scripts/analyze_balanced420_gap.py
```

## 고정한 방법

- `plan.json`에 모델 ID, 설정, 입력·정답·프롬프트·실행 스크립트 해시, 채점·분석 기준을 호출 전에 저장했다.
- 네 모델 모두 각 CLI의 medium 추론 설정이다. 회사 간 같은 계산량이라는 뜻은 아니다. 실행 모델의 반환 ID를 확인하고 별칭·fallback은 사용하지 않는다. Codex는 실제 반환 모델을 독립적으로 확인할 수 없어 명시한 요청 ID를 기록한다.
- 기존 개발 문항 하나로 모델별 통신을 확인한 뒤 대상 문항을 실행한다. 이 사전 호출은 5,040개 결과에 포함하지 않으며, 그 점수로 문항·프롬프트를 고르지 않는다.
- 모든 목표 발화만 MCQ 호출 뒤 Full MCQ, 그 뒤 QA를 실행한다. 문항마다 새 CLI 세션과 비어 있는 임시 작업 디렉터리를 사용한다. 이전 답이나 정답을 모델에 전달하지 않는다.
- 입력은 모델별 두 묶음으로 나누고 최대 8개 요청을 동시에 실행한다. API 키 환경변수를 제거하고 기존 구독 CLI 로그인을 사용한다.
- `calls.jsonl`은 요청·응답 원문·실패·시각을 누적 보존한다. `cache/`의 성공한 응답으로 재개하며 내용이 틀렸거나 형식이 맞지 않는다는 이유로 재호출하지 않는다. 일시 통신 실패는 동일 입력으로 최대 두 번 재시도한다.
- 구조화 MCQ 파서와 기존 QA 이름 정규화를 사용한다. 형식 오류·무응답·매핑 불가·기권을 오답으로 포함하고 비율을 따로 보고한다. 시나리오 단위 cluster bootstrap 2,000회로 신뢰구간을 구한다.
- 208개 자동 구조상 단일 변수 쌍은 탐색 분석용이며, 복합 변형 4쌍은 단일 변수 요약에서 제외한다. 사람 검증 완료 minimal pair로 보고하지 않는다.

## 저장 위치

사용자 후속 요청으로 OpenAI·Claude 모두 구독 한도 해제 후 자동 재개를 추가했다. `scripts/watch_balanced420.py`가 현재 실행을 감시하고, 한도로 중단되면 성공 캐시를 사용해 재개한다. 재개 프로세스에서는 같은 서비스의 한도 오류에 60초 간격으로 재시도하며 요청·모델·추론 설정을 유지한다. 한도 대기·복구는 `watch_events.jsonl`에 남고, 실제 재개 실행은 `supervised_execution.log`에 기록한다. 이 감시는 해당 실험용이며 컴퓨터·감시 프로세스·네트워크·구독 로그인이 유지돼야 한다. 한도 외의 설정·분석 오류는 자동 반복하지 않고 기록 후 종료한다.

- `inputs/`, `mcq_v1.json`, `qa_v1.json`, `plan.json`: 고정한 입력과 계획
- `preflight/`: 대상과 별도인 사전 통신 확인
- `<모델>/<조건>_<묶음>/`: 요청·응답·캐시·정규화·문항별 CSV·지표·호출 원문
- `execution.log`, `<조건>_progress.json`: 실행 진행과 중단 원인
- `joined.jsonl`, `per_sample.csv`, `analysis.json`: 완료 후 분석
- `../../analysis/balanced420_cli.{html,json,csv}`: 완료 후 공유용 결과

```sh
.venv/bin/python scripts/run_balanced420.py run-and-analyze --allow-unreviewed
```

현재 420개는 candidate 상태이며 25개에 사람 한 명의 후속 확인이 있다. 본 실행은 `contains_unreviewed=true`인 구독 CLI 탐색 실험이다. 전체 사람 검증 완료·API 모델 단독 비교로 보고하지 않는다. 문항·정답·검수 상태는 평가 결과에 따라 바꾸지 않는다. 추론 설정, CLI 시스템 지시, 자동 업데이트, 검수와 평가 모델 계열 중복, 한 번의 후보 순서 및 한 번의 디코딩이라는 한계를 함께 기록한다.
