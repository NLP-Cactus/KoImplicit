# 주석 작업 공간 (Git 제외)

`controlled/<dataset>/`에 `koimplicit annotate`의 파일을 둔다.

| 파일 | 만드는 단계 | 내용 |
|---|---|---|
| `id_map.json` | `annotate sheets` | review_id → sample_id 대응표. 검수자에게 주지 않는다 |
| `sheet_local_<검수자>.csv` | `annotate sheets --condition local` | 목표 발화와 후보만. Full 정답을 보기 전에 먼저 판정한다 |
| `sheet_full_<검수자>.csv` | `annotate sheets --condition full` | 전체 문맥. 열: naturalness_1to5, referent_id, addressee_id(3인 대화만), context_sufficient(yes/no), ambiguity(unambiguous/ambiguous/uncertain), notes. 역할·anchor는 묻지 않는다 |
| `agreement.json` | `annotate agreement` | 조건별·필드별 percent agreement, Cohen's κ(정의 불가면 None), 결측 수, 자연스러움 차이, 불일치 목록 |
| `pair_sheet.csv` | `annotate pair-sheet` | 독립 판정 뒤 두 버전을 나란히 보고 pair_valid, only_claimed_changed, gold_change_as_intended 판정 |
| `adjudication.csv` | 조정자가 작성 | sample_id, adjudicator, decision(accept/reject), final_referent_id, final_ambiguity, final_addressee_id, reason |
| `labels_adjudicated.jsonl` | `annotate adjudicate` | 최종 라벨. 최초 판정은 `validation_metadata.annotator_votes`에, 작성자 값 변경은 `author_values_overridden`에, Local 기반 분류는 `context_need`에 기록 |

채택된 라벨은 새 버전 폴더(`datasets/pilot_v1/labels.jsonl`)로 복사해 `dialogues.jsonl`과 함께 동결한다. 검수자는 판정 전에 `labels.jsonl`, `review.md`, `pairs.json`을 보지 않는다. 청자 판정 규칙은 `docs/데이터셋_구축방법.md` 2절을 따른다. anchor는 작성자 선언 변수라 검수하지 않는다.

독립 창작 데이터셋의 검수 원본(시트·id_map·adjudication)은 동결할 때 `datasets/<version>/annotations/`로 복사해 추적한다(Pilot v1: 임동건·정택준). 이 폴더는 작업 중인 사본이다.

## Batch 2 개인 HTML 검수

팀원에게는 `docs/batch2_annotation.html` 파일만 전달한다. 회의 자료의 문제 문항 10개와 비교용 1개를 대상으로 Local 11개를 제출한 뒤 Full 11개를 판정한다. 전체 100개 검수나 pair 검수를 대신하지 않는다. `docs/batch2_team_review.html`은 작성자 라벨이 공개되는 회의 자료이므로 독립 판정 전에 함께 전달하지 않는다.

각 검수자는 고유한 이름 또는 별명과 사전 노출 여부를 입력하고, 완료 화면에서 결과 JSON을 내려받아 공유한다. CSV 분석을 할 경우 Local CSV와 Full CSV도 함께 받는다. JSON에는 사전 노출 여부, 문항 순서, 단계별 제출 시각과 답변 원문이 보존된다. CSV에서는 미확정 청자를 빈 값으로 내보내며, 스프레드시트 수식으로 해석될 수 있는 자유 입력에는 작은따옴표를 붙인다. 원문은 JSON을 기준으로 확인한다.

결과는 `annotations/controlled/batch2_focus11/` 같은 Git 제외 경로에 보관한다. **분석용 `id_map.json`은 `datasets/batch2_v0/model_review/controlled_id_map.json`을 복사한다.** 다른 버전의 ID 대응표와 섞지 않는다. HTML에는 sample_id나 대응표가 들어 있지 않다. CSV 파일명은 `sheet_local_<이름>_<세션>.csv`, `sheet_full_<이름>_<세션>.csv`이며 기존 `koimplicit annotate agreement --sheets ... --out ...`에서 읽을 수 있다.

자동 저장은 같은 브라우저와 파일 위치에서 사용한다. JSON으로 중간 저장하고 다른 기기에서 불러올 수도 있다. Local 제출 뒤에는 UI에서 해당 답변을 수정하거나 이전 Local 파일로 되돌릴 수 없다. 단일 오프라인 파일의 단계 잠금은 보안 장치가 아니므로 원본 수정이나 소스 열람을 방지하지는 않는다. 전체 대화와 작성자 라벨을 미리 본 기록은 독립 블라인드 검수와 구분하고, 결과를 곧바로 gold나 accepted로 변환하지 않는다.
