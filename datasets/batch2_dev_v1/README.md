# Batch 2 개발셋 v1

2026-10-30 사용자 요청으로 고정한 개발용 버전이다. 99개 대화 중 단일 정답이 있는 94개를 선택형 예비 평가에 사용하고, 모호성 대조군 5개는 보존하되 해당 정확도 분모에서 제외한다. 공식 평가셋이나 미공개 평가 자료가 아니다.

- 원문 유지 88개, `batch2_redesign_v1`의 재설계 6개, `batch2_polish_v1`의 수정 5개를 합쳤다.
- 사용자가 제외하기로 결정한 D3-third_in_3p는 포함하지 않는다. D3-ambiguous는 별개의 대조군으로 남긴다.
- 이전 전체 재검수의 실행 스냅샷에서 `version`만 `batch2_dev_v1`으로 변경했다. 대화, 정답, 검수 상태 및 생성 출처는 유지했다.
- 상태는 candidate 93개, adjudicated 6개다. 모델 검수를 사람 검수나 accepted 상태로 바꾸지 않았다.
- A4-distractor와 B2-third_distractor는 팀의 기존 유지 결정을 따른다. C4-shift_same의 모델 간 불일치도 정답 변경 사유로 삼지 않았다.
- D4 재설계로 비교 문장이 달라진 옛 `D4:vocative~ambiguous` 연결은 이전 실행 스냅샷에서 해제된 상태다. 대조군 문장 자체는 보존했다.

## 계보와 시나리오

[freeze_manifest.json](freeze_manifest.json)에 문항별 원래 버전, 원본 및 동결 파일의 해시, 검수 결과 위치를 기록했다. 시나리오는 문항의 원래 버전에 대응하는 파일을 따른다.

- 원문: [batch2.jsonl](../scenarios/batch2.jsonl)
- 재설계: [batch2_redesign_v1.jsonl](../scenarios/batch2_redesign_v1.jsonl)
- 문장 다듬기: [batch2_polish_v1.jsonl](../scenarios/batch2_polish_v1.jsonl)

새 대화를 작성한 버전이 아니며, 같은 시나리오의 이전 버전과 독립 표본으로 합치지 않는다.

## 검증과 평가 계획

strict 검사 오류 0, 기존 anchor 미확정 경고 5개다. 경고 대상은 B1-speaker, B2-speaker, B3-speaker, B3-addressee, B4-speaker이며, 전환 값을 임의로 False로 바꾸지 않았다.

pair는 59개다. 자동 구조 검사상 단일 변수 51개 중 단일 정답을 가진 양쪽 문항으로 평가 가능한 것은 47개다. 복합 pair 8개는 별도로 기록하고, 대조군을 포함한 4개는 선택형 pair 정확도에서 제외한다. 사람의 pair 판정이 없으므로 단일 변수 판정도 구조 검사 결과로만 사용한다.

평가 계획은 모델 호출 전에 [plan.json](../../results/runs/20261030_163015_batch2_dev_benchmark/plan.json)에 기록했다. 동일한 `mcq_v1` 템플릿으로 `target_only_mcq`와 `full_mcq`를 실행하고, 세 가지 단순 기준선과 비교한다. 후보는 E1, E2 등의 중립 ID이며 후보 순서 seed는 20261030이다. 후보 순서 교차 평가나 별도의 QA 실험은 이번 범위에 포함하지 않았다.

분석은 역할, 발화자 전환, 참조 대상 전환, 방해 인물 유무별로 나누며, 신뢰구간은 scenario 단위 cluster bootstrap 2,000회로 계산한다. 사람의 Local/Full 판정에서 나온 `context_need`가 없으므로 모델의 자기 판단으로 대신 채우지 않는다. 평가 모델이 이전 작성과 검수에 사용된 모델과 겹치고, 개발 중 모델 결과를 참고했으므로 최종 일반화 성능을 주장하지 않는다.

```sh
python -m koimplicit validate --dataset datasets/batch2_dev_v1 --strict
python -m koimplicit payload --dataset datasets/batch2_dev_v1 --out data/processed/batch2_dev_v1 --seed 20261030 --include-unreviewed
python results/runs/20261030_163015_batch2_dev_benchmark/run_benchmark.py --allow-unreviewed
```

실험 결과를 본 뒤 이 버전의 문장, 정답, 후보 또는 제외 기준을 바꾸지 않는다. 이후 수정이 필요하면 별도 버전을 만든다.
