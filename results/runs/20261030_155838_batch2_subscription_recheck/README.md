# Batch 2 전체 구독 CLI 재검수

2026-10-30 사용자 요청으로 전체 문항을 재검수했다. 기존 제외 결정인 D3-third_in_3p를 뺀 99개가 대상이다. 원문 88개, 재설계 6개, 이번 문장 다듬기 5개를 사용했다. 정답이 있는 문항은 94개이고 모호성 대조군은 5개다.

## 실행과 결과

- GPT-6.1 Sol (`gpt-6.1-sol`, Codex CLI, reasoning low)과 Claude Sonnet 5.5 (`claude-sonnet-5-5`, Claude Code, effort medium)를 사용했다.
- Local 198회가 모두 끝난 뒤 Full 198회를 실행했다. 총 396개 응답을 받았으며 각 요청은 새 CLI 세션이었다. 정답, anchor, family, sample_id 및 작성 의도는 모델에 보내지 않았다.
- Full에서 두 모델 모두 작성자 정답과 일치한 문항은 91/94다. 각 모델별 일치는 GPT 92/94, Sonnet 92/94다.
- 수정한 11개는 두 모델 모두 정답 일치, 자연스러움 5/5다.
- 대조군 5개는 두 모델 모두 단일 인물로 확정하지 않았다.
- A4-distractor는 두 모델 모두 유보, B2-third_distractor는 GPT 유보와 Sonnet 정답 일치로 이전과 같았다. 기존 팀의 원문 유지 결정을 바꾸지 않았다.
- C4-shift_same에서 Sonnet이 제3자인 누나를 참여자인 지유로 해석했다. 이전에는 두 모델 모두 정답인 제3자 누나로 판단했다. 이번 결과만으로 정답을 변경하지 않았다.
- D3-ambiguous는 의도된 모호성을 두 모델 모두 인식했다. Sonnet의 자연스러움 3점은 참고 표시이며, 근거가 모호성에 집중되어 있어 곧바로 문장 결함으로 판단하지 않는다. 제외한 D3-third_in_3p와 다른 문항이다.

## 실행 중 복구

Claude 실행 파일 `/opt/homebrew/bin/claude`가 일시적으로 없어져 모델에 도달하기 전 28건이 실패했다. 경로가 복구된 뒤 같은 설정으로 해당 28건만 재실행해 모두 응답을 받았다. 전체 실행 시도는 424건, 실제 모델 응답은 396건이다. CLI 버전은 Claude Code 2.1.314, Codex CLI 0.166.0이다. 최초 통계 `execution_summary.json`에는 당시 실패 28건이 남아 있고, 복구는 `launch_failure_retry.json`과 최종 보고서에 반영했다.

Sonnet 응답 5건(Local 3, Full 2)은 최초 JSON 뒤에 명시적 정정과 최종 JSON을 덧붙여 기존 파서가 읽지 못했다. 정답과 대조하지 않고 명시적 최종 정정 블록을 추출했다. 1건은 notes의 잘못된 따옴표 이스케이프 때문에 확정된 필드만 추출했다. 원문 응답, 복구 전 CSV, 최초 파싱 결과를 보존했으며 `format_recovery.json`에 규칙과 변경을 기록했다. 재질의로 정답을 유도하지 않았다.

## 데이터와 한계

`dataset/`은 실행 시점의 스냅샷이다. D4-vocative 재설계로 연결이 끊긴 옛 `D4:vocative~ambiguous` pair만 스냅샷에서 해제했다. 문장, 정답, 검수 상태는 바꾸지 않았다. 모든 원본 데이터 해시는 `manifest.json`에 기록했고 결과 생성 후에도 일치함을 확인했다.

strict 검사 오류 0, 경고 5다. 경고는 B1-speaker, B2-speaker, B3-speaker, B3-addressee, B4-speaker의 기존 anchor 미확정이다. pair는 59개 중 구조상 단일 변수 51개, 복합 8개이며 사람의 pair 검증으로 해석하지 않는다. 별도 점검용 payload는 94개, 누수 오류 0이다.

구독 로그인으로 실제 모델을 호출한 개발 단계 재검수이며 mock이나 공식 benchmark가 아니다. 사람의 독립 검수 또는 전원 일치로 기록하지 않았다. 평가 모델이 이전 작성 및 검수 모델과 겹친다는 한계가 있다. 비율은 이 표본의 기술 통계이며 독립 표본 가정이나 신뢰구간을 제시하지 않았다. 이전과의 차이에는 문장 수정뿐 아니라 재실행 변동도 포함된다.

Codex 비대화형 실행이 저장된 인증을 재사용한다는 점은 [OpenAI Docs](https://learn.chatgpt.com/docs/non-interactive-mode)에서도 확인했다. 이 실행에서는 실제 로그인 상태를 별도로 확인하고 API 키 환경 변수를 자식 프로세스에 전달하지 않았다. 모델 입력 외의 프로젝트 문서를 읽지 않도록 임시 작업 폴더에서 실행했다. Codex 자체 에이전트 지침은 남는 한계가 있다.

## 산출물

- [전체 결과 HTML](../../analysis/batch2_subscription_recheck.html): 검색, 필터, CSV/JSON 다운로드, 인쇄
- [전체 결과 JSON](../../analysis/batch2_subscription_recheck.json)
- [전체 결과 CSV](../../analysis/batch2_subscription_recheck.csv)
- `sheets/`: 최종 Local / Full 시트와 review_id 매핑
- `shards/*.calls.jsonl`: 실제 요청, 응답, CLI 버전 및 호출 오류
- `shards/*.responses.jsonl`: 원문 응답과 최초 파싱 결과
- `run_review.py`, `retry_launch_failures.py`, `recover_format.py`, `summarize.py`: 실행 및 집계 절차

모델 결과를 본 뒤 원본 정답, 후보 또는 제외 기준을 변경하지 않았다.
