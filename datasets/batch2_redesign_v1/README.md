# Batch 2 재설계 초안 v1

2026-10-30 사용자 요청에 따라 문제 문항 5개를 새로 작성했다. D4의 호격 유무 비교를 유지하기 위해 `D4-vocative`를 같은 문맥으로 함께 고쳐 총 6개다. **6개 모두 전원 일치(구두 합의)로 adjudicated 상태를 기록했다.** 팀원끼리 구두로 합의했다는 사용자의 보고를 근거로 한다. 별도의 독립 Local → Full 응답이나 통계적 일치도 수치는 생성하지 않았다. 이 폴더는 전체 Batch 2의 대체본이나 공식 평가셋이 아니다.

| 문항 | 변경 목적 |
|---|---|
| D1-third_in_3p | 민석이 먼저 진우의 병원 방문을 질문하고 채린이 답하도록 변경 |
| D2-third_in_3p | 세훈이 동하의 과거 도착 시간을 묻고 유리가 답하도록 변경 |
| D4-adjacency | 태오가 아빠를 깨울지 직접 묻고 그에 대한 지시를 받도록 변경 |
| D4-third_in_3p | 지원이 먼저 태오의 아침 자습을 질문하고 아빠가 답하도록 변경 |
| D5-third_in_3p | 미래가 먼저 정훈의 반차를 질문하고 선우가 답하도록 변경 |
| D4-vocative | D4-adjacency와 같은 앞 문맥에 목표 발화 호격만 추가한 비교 기준 |

## 범위와 이력

- 시나리오를 `../scenarios/batch2_redesign_v1.jsonl`에 먼저 작성한 뒤 대화를 작성했다.
- 원래 `batch2_v0`의 대화와 라벨, 최초 사람 검수 응답은 수정하지 않았다.
- 사용자는 D3-third_in_3p 제외, A4-distractor와 B2-third_distractor 원문 유지를 결정했다. 이 세 문항은 재설계 폴더에 복사하지 않았다. 유지 결정은 원래 라벨이 자동으로 accepted가 됐다는 뜻이 아니다.
- sample_id, scenario_id, family_id는 원래 문항의 계보를 유지한다. 이전 문항과 새 문항을 독립 표본처럼 함께 평가하지 않는다.
- 작성 방식은 llm_authored, provider는 codex_session이다. 이 세션의 정확한 실행 모델 ID가 노출되지 않아 model=unknown 및 model_id_note를 기록했다. 원래 생성 출처는 source_generation_metadata에 보존했다. 외부 API 호출은 하지 않았다.
- 원본에서 새 문장으로 바꾸면서 문맥, 턴 수, 서술어, anchor 등이 함께 달라졌다. `revision_manifest.json`에 차이를 기록했으며 원본과 새 문장을 minimal pair로 취급하지 않는다.
- 새 문장에서는 질문과 답, 응답 표현, 추론 어미 같은 단서를 강화했다. 사용자가 팀의 자연스러움 합의를 보고했으며 더 어려운 추론 과제가 됐다고 주장하지 않는다.

## 검증 결과

- strict 자동 검증: 6개, 오류 0, 경고 2. 이 소규모 초안에는 정답 역할 speaker와 referent shift의 두 조건이 모두 포함되지 않아 생기는 분포 경고다.
- D4-vocative / D4-adjacency: pair 1개, 구조 검사상 단일 변수 1개, unclaimed_differences 없음. 사람의 pair 판정 전이므로 minimal pair로 확정하지 않는다.
- 비공식 점검용 payload 6개: 누수 오류 0. data/processed/batch2_redesign_v1_check에 생성했다. 공식 평가를 실행하지 않았다.
- 기존 단위 테스트 92개 통과. 자동 검증은 의미 해석이나 자연스러움을 보장하지 않는다.

```sh
python -m koimplicit validate --dataset datasets/batch2_redesign_v1 --scenarios datasets/scenarios/batch2_redesign_v1.jsonl --strict
python -m koimplicit pairs --dataset datasets/batch2_redesign_v1
python -m koimplicit payload --dataset datasets/batch2_redesign_v1 --out data/processed/batch2_redesign_v1_check --include-unreviewed
```

구두 합의 보고는 annotations/controlled/batch2_focus11/redesign_verbal_consensus_20261030.json에 원문과 함께 보관한다. 이전 사용자 확인 기록도 보존한다. 참석자별 표나 일치율, 별도 pair 판정 결과를 만들어 넣지 않는다. adjudicated는 공식 평가용 accepted와 구분한다. 기존 문항의 검수 결과를 새 문장에 재사용하지 않는다. 작성자 라벨을 공개한 비교 HTML은 results/analysis/batch2_redesign_review.html에 있다.
