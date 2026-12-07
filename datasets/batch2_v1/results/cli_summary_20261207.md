# batch2_v1 결과표 (2026-12-07, 구독 CLI 실행 · 개발 점검용)

표본 85개(accepted, 통제 65 + naturalistic 20), cluster = family 40개. `claude -p`(claude-haiku-5-5, effort low, 시스템 프롬프트 대체)로 돌린 결과이며 **논문 수치가 아니다.** gold는 모델 검수로 정했다(`human_verified=false`, [../README.md](../README.md)). 비Claude 계열 모델은 실행 환경이 없어 돌리지 않았다.

- 실행: `koimplicit benchmark --items data/processed/batch2_v1/items.jsonl --gold data/processed/batch2_v1/gold.jsonl --model claude_code_cli --conditions full_mcq,target_only_mcq --run-dir results/runs/batch2_v1_claudecli_20261207`
- prompt `mcq_v1`(sha256 467e1894…), items sha256 5b0eb942…, seed 20261010.
- 첫 실행에서 full_mcq 2건(B2-addressee, C4-shift_other)이 CLI 오류(`unrecognized_model`)로 missing이 되어, 같은 run-dir로 다시 실행해 그 2건만 재요청했다(나머지는 캐시). 형식 오류는 재질문하지 않았다.
- target_only 34건은 다른 변형과 payload가 같아(목표 발화·후보 동일) 캐시 응답을 썼다. 요청 136건, 응답 행 170건.
- 표·CI는 `analyze.py`로 계산했다(family 단위 cluster bootstrap 2000회, seed 20261010). 원자료: `claudecli_per_sample.csv`, `claudecli_metrics.json`, `claudecli_analysis.json`, `claudecli_sensitivity.json`.

## 1. 전체 정확도

| 조건 | 정확도 | 95% CI | 무작위 기대 | 파싱 상태 |
|---|---|---|---|---|
| full_mcq | 0.69 (59/85) | [0.58, 0.80] | 0.29 | ok 76, invalid 9 |
| target_only_mcq | 0.28 (24/85) | [0.19, 0.39] | 0.29 | ok 84, invalid 1 |

invalid는 후보 ID 대신 이름을 답한 경우다(예: `{"entity_id": "강민"}`). 설계대로 오답으로 셌다. 민감도:

| 분석 | full_mcq | target_only_mcq |
|---|---|---|
| 두 조건 모두 ok인 공통 집합(75개) | 0.77 (58/75) [0.64, 0.89] | 0.29 (22/75) [0.20, 0.42] |
| 이름을 후보로 사후 매핑(주 결과 아님) | 0.78 (66/85), 7건 매핑 | 0.28 (24/85), 1건 매핑 |

형식 오류가 full 조건에 몰려 있어(9 vs 1) 주 결과의 문맥 이득은 보수적으로 추정된 값이다.

## 2. 문맥 이득 (full − target_only, 같은 표본 paired)

| 범위 | 차이 | 95% CI | 표본 / cluster |
|---|---|---|---|
| 전체 | +0.41 | [+0.26, +0.55] | 85 / 40 |
| discourse_dependent | +0.51 | [+0.35, +0.66] | 70 / 30 |
| locally_recoverable | −0.14 | [−0.43, 0.00] | 7 / 7 |
| conflict | 0.00 | [−0.38, +0.38] | 8 / 8 |
| 공통 ok 집합 | +0.48 | [+0.33, +0.61] | 75 / 34 |

검수 모델의 Local 판정이 확정 불가로 본 표본에서 이득이 집중된다. Pilot v1(Haiku +0.29, n=17)과 같은 방향이다. locally_recoverable·conflict는 표본이 7~8개라 해석하지 않는다.

## 3. 휴리스틱 기준선 (n=85)

| 기준선 | 정확도 |
|---|---|
| most_recent_entity | 0.35 (30/85) |
| current_addressee | 0.27 (23/85) |
| current_speaker | 0.18 (15/85) |

## 4. 셀별 정확도 (full_mcq / target_only_mcq)

| 구분 | 셀 | full | target_only |
|---|---|---|---|
| 정답 역할 | speaker | 13/15 | 15/15 |
| | addressee | 11/22 | 6/22 |
| | third_party | 35/48 | 3/48 |
| 경쟁 개체 | 없음 | 34/51 | 13/51 |
| | 있음 | 25/34 | 11/34 |
| 화자 전환 | 유지(False) | 9/11 | 1/11 |
| | 전환(True) | 46/69 | 19/69 |
| 템플릿 | A 최근성 | 12/19 | 3/19 |
| | B 역할 삼중 | 8/16 | 5/16 |
| | C anchor 2×2 | 18/20 | 0/20 |
| | D 3인 청자 | 7/10 | 4/10 |
| | N naturalistic | 14/20 | 12/20 |

지정 distractor 선택률: full 2/34 (0.06), target_only 4/34 (0.12).

## 5. 오답 유형 (full_mcq 오답 26개)

| 정답 역할 → 예측 | 수 |
|---|---|
| addressee → speaker | 7 |
| third_party → speaker | 5 |
| third_party → addressee | 4 |
| third_party → 다른 third_party | 1 |
| 형식 오류(invalid) | 9 |

형식 오류를 뺀 오답 17개 중 12개가 **현재 화자**를 골랐다. 지정 distractor를 고른 오답은 2개뿐이다. 이 표본에서는 최근 언급 개체보다 목표 발화 화자 쪽으로 쏠리는 오류가 두드러진다(해석 규칙 12.4: 이 표본·모델의 행동적 관찰이며 처리 메커니즘의 증거가 아니다).

## 6. pair 일관성 (full_mcq, 두 버전 모두 accepted인 pair만)

| pair 종류 | 기대 정답 변경 | pair 수 | 둘 다 정답 | 기준만 | 변형만 | 둘 다 오답 |
|---|---|---|---|---|---|---|
| A base~distractor | 유지 | 4 | 1 | 0 | 1 | 2 |
| A base~shift | 변경 | 5 | 2 | 0 | 2 | 1 |
| A shift~shift_distractor | 유지 | 5 | 3 | 1 | 1 | 0 |
| B speaker~addressee | 유지(인물 같고 역할만 바뀜) | 5 | 0 | 5 | 0 | 0 |
| B addressee~third | 변경 | 3 | 0 | 0 | 1 | 2 |
| B third~third_distractor | 유지 | 2 | 1 | 0 | 0 | 1 |
| C keep_other~keep_same | 유지 | 5 | 4 | 1 | 0 | 0 |
| C keep_other~shift_other | 유지 | 5 | 4 | 1 | 0 | 0 |
| C keep_same~shift_same | 유지 | 5 | 4 | 0 | 1 | 0 |
| C shift_other~shift_same | 유지 | 5 | 4 | 0 | 1 | 0 |
| D vocative~adjacency | 유지 | 4 | 3 | 0 | 1 | 0 |

- 정답 전환형(설계안 실험 A에 대응): A base~shift pair accuracy 0.40 (2/5).
- 정답 불변 distractor 삽입(실험 B에 대응): paired harm A base~distractor 0/4, shift~shift_distractor 1/5. 최근 언급 삽입으로 맞던 답이 틀린 경우는 드물다.
- B speaker~addressee 5쌍 전부 같은 인물이 화자일 때는 맞히고 청자일 때는 틀렸다. 5절의 화자 쏠림과 같은 현상이다.
- pair 수가 2~5개라 CI가 0~1 범위로 넓다. 개별 쌍 결과로만 읽는다. pair 판정은 자동 구조 검사 기준이며 사람의 pair 시트 판정은 하지 않았다.

## 해석 시 주의

- gold는 모델 2개(sonnet, gpt-6.1-sol)의 합의다. 사람 일치도가 아니다.
- 통제 80개 작성자(Claude Fable 5.1)와 평가 모델(Haiku)이 같은 계열이다.
- 구독 CLI 실행이라 에이전트 컨텍스트가 붙고(입력 약 2.8만 토큰/요청) decoding을 통제하지 못한다.
- 불일치 9개를 제외했으므로 남은 표본은 검수 모델이 쉽게 합의한 쪽으로 치우쳐 있을 수 있다.
