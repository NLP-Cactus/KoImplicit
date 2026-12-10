# Batch 2 문장 다듬기 v1

2026-10-30 사용자 요청으로, 나머지 88개 검토에서 수정 대상으로 분류한 5개 문항을 다듬었다. 연결된 비교를 점검하기 위해 원문을 유지한 4개 문항을 함께 담았다. 전체 Batch 2의 대체본이 아니라 수정분과 비교 문항을 모은 버전이다.

| 수정 문항 | 반영한 내용 |
|---|---|
| D2-vocative | “내 차는 비어 있어.”를 “내 차 가져갈 수 있어.”로 변경 |
| D2-adjacency | vocative와 같은 앞 문맥을 유지하며 차량 제공 의사를 명시 |
| C5-keep_other | “그럼 언제 다시 해?”를 “그럼 언제 다시 온대?”로 변경해 학생의 복귀 시기를 질문 |
| N08-base | 성호의 연속 발화를 한 턴으로 합치고 주말에 도울 계획으로 자연스럽게 연결 |
| N20-base | 종민의 연속 발화를 한 턴으로 합치고 회사 추천, 적응 소식, 종민의 반응을 정리 |

비교용 원문 4개는 C5-keep_same, C5-shift_other, C5-shift_same, D2-ambiguous다. D2-ambiguous는 정답을 하나로 지정하지 않는 대조군이다. D2 세 문항에는 문맥 속 차량 제공 의사를 나타내는 `availability_offer_in_context` 단서를 기록했다.

## 설계 기록

- 시나리오를 [batch2_polish_v1.jsonl](../scenarios/batch2_polish_v1.jsonl)에 먼저 저장한 뒤 새 대화를 작성했다.
- 5개 모두 정답 인물은 유지했다. 원본 `batch2_v0`의 대화와 라벨은 수정하지 않았다.
- N08은 목표 발화가 5번에서 4번으로 바뀐다. anchor는 기존 4번의 형(T1)에서 3번 질문의 성호(P2)로 바뀌며, `speaker_changed`는 False에서 True, `referent_changed`는 True에서 False로 바뀐다. 목표 발화 내부에서 형과 성호가 바뀌는 것을 턴 사이 전환으로 세지 않는다.
- N20은 목표 발화가 5번에서 4번, anchor 발화가 4번에서 3번으로 바뀐다. 마지막 절의 경험자는 종민(P2)으로 같고, 라벨에서 계산한 `referent_changed=False`도 같다. 원래 시나리오의 `previous_referent_id=T1`, `referent_shift=True`를 각각 P2, False로 바로잡았다.
- sample_id와 scenario_id는 계보를 유지한다. 이전 문항과 새 문항을 독립 표본으로 합치지 않는다. 원본 대비 수정은 minimal pair라고 주장하지 않는다.
- [revision_manifest.json](revision_manifest.json)에 원문 해시, 수정 전후 대화, 파생 변수 및 시나리오의 변경을 기록했다.

## 출처와 검수 상태

수정한 5개는 `creation_method=llm_authored`, `provider=codex_session`이다. 정확한 실행 모델 ID가 세션에 노출되지 않아 `model=unknown`과 설명을 기록했으며, 이전 생성 출처는 `source_generation_metadata`에 보존했다. 외부 API 호출과 모델 평가는 실행하지 않았다.

이 버전의 9개는 `annotation_status=candidate`다. 새 문장을 사람의 전원 일치로 처리하지 않았다. 앞서 별도로 구두 합의한 `batch2_redesign_v1`의 6개 기록과 원래 검수 응답은 유지한다. 이번 수정 전후 비교는 [HTML](../../results/analysis/batch2_polish_review.html)에 있으며 정답과 작성 의도가 공개되어 있다.

## 검증

- strict 검사: 9개, 오류 0, 경고 0. 후보 상태에 따른 review flag 9개는 남는다.
- pair 구조 검사: 6개 모두 통과, `unclaimed_differences` 없음. 이는 자동 구조 검사 결과이며 사람의 의미상 pair 판정은 아니다.
- 비공식 점검용 payload: 8개, 누수 오류 0. 모호성 대조군 1개는 제외했다. 기본 payload 생성은 후보를 포함하지 않는다.
- 기존 단위 테스트 92개 통과.
- 원본 해시 일치, 비교용 4개 대화의 원문 일치, 수정 5개의 정답 유지, N08과 N20의 턴 병합, D2 두 문항의 앞 문맥 일치를 별도로 확인했다.

```sh
python -m koimplicit validate --dataset datasets/batch2_polish_v1 --scenarios datasets/scenarios/batch2_polish_v1.jsonl --strict
python -m koimplicit pairs --dataset datasets/batch2_polish_v1
python -m koimplicit payload --dataset datasets/batch2_polish_v1 --out data/processed/batch2_polish_v1_check --include-unreviewed
```
