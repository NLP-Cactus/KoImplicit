# batch2_v1 (조정·동결, 2026-12-07)

`batch2_v0` 후보 100개를 모델 검수 결과로 조정해 동결한 버전. **사람 검수가 아니다.** 모든 라벨에 `validation_metadata.human_verified=false`, `review_method=model_judges`, `review_models`를 기록했다.

## 조정 규칙

- 검수자: `sonnet`(claude-sonnet-5-5, `claude -p`), `gpt`(gpt-6.1-sol, `codex exec`). 시트는 `batch2_v0/model_review/`의 복사본이며 `annotations/{controlled,naturalistic}/sheet_{condition}_{judge}.csv`로 이름만 바꿨다.
- 두 검수자의 Full 판정이 같은 인물·unambiguous → accepted (`annotate adjudicate` 기본 규칙). 85개 모두 작성자 gold와 일치했다(`author_values_overridden`이 있는 accepted 표본 없음).
- 두 검수자 모두 확정 불가 → rejected (A4-distractor, D1~D5-ambiguous 6개).
- 검수자 불일치 9개는 사람 조정자 없이 **전부 제외**했다(`annotations/adjudication.csv`, adjudicator=`rule:judge_disagreement`). 정답을 고르지 않았다. D `third_in_3p` 4개는 변형 재설계 대상이다.

| 상태 | 수 |
|---|---|
| accepted | 85 (통제 65, naturalistic 20) |
| rejected | 15 (모호 6, 불일치 9) |
| context_need | discourse_dependent 70, locally_recoverable 7, conflict 8 |

## 재현

```text
python -m koimplicit annotate adjudicate --dataset datasets/batch2_v0 \
  --sheets datasets/batch2_v1/annotations/controlled/sheet_*.csv datasets/batch2_v1/annotations/naturalistic/sheet_*.csv \
  --decisions datasets/batch2_v1/annotations/adjudication.csv --out datasets/batch2_v1/labels.jsonl
```

그 뒤 각 라벨의 `validation_metadata`에 `human_verified=false`, `review_method`, `review_models`를 추가했다(CLI 옵션 없음, 수동 후처리). `dialogues.jsonl`은 `batch2_v0`과 같다.

## 평가 시 주의

- 검수 모델(sonnet, gpt-6.1-sol)과 겹치는 평가 모델 결과는 참고로만 보고한다.
- 작성 모델(Claude Fable 5.1, 통제 80)과 평가 모델이 같은 Claude 계열이다.
- 구독 CLI 결과는 개발 점검용이며 API 결과가 아니다.
