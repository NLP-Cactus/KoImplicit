# Haiku 후속 비교

2026-10-30 사용자가 Haiku 또는 Luna 비교를 제안해, 기존 구독 CLI 설정이 있는 Haiku 5.5를 추가했다. Luna는 이 실행에 포함하지 않았다. 기존 GPT/Sonnet 결과를 본 뒤 선택한 탐색적 후속 실험이다.

## 결과

| 모델 | 목표 발화만 | 전체 문맥 | 문맥 이득 |
|---|---:|---:|---:|
| GPT-6.1 Sol | 51/94 (54.3%) | 94/94 (100%) | +45.7%p |
| Claude Sonnet 5.5 | 52/94 (55.3%) | 90/94 (95.7%) | +40.4%p |
| Claude Haiku 5.5 | 30/94 (31.9%) | 63/94 (67.0%) | +35.1%p |

Haiku의 문맥 이득에 대한 scenario cluster bootstrap 95% 구간은 +20.2 ~ +47.8%p다. Full에서 Haiku − GPT 차이는 −33.0%p(구간 −43.6 ~ −22.8), Haiku − Sonnet은 −28.7%p(−39.5 ~ −18.9)다. seed 20261030, 재표집 2,000회로 같은 문항의 결과를 짝지어 계산했다. 후속 탐색 비교이며, 모델별 effort 설정과 제품이 달라 모델 크기만의 인과 효과로 해석하지 않는다.

Haiku는 Full의 화자 문항 13/15, 청자 문항 6/23, 제3자 문항 44/56을 맞혔다. 청자 대신 화자를 고른 사례는 12개다. 앞선 두 모델이 모두 맞혔지만 Haiku만 틀린 Full 문항은 28개다.

자동 구조 조건을 통과한 47쌍에서 Haiku가 양쪽 모두 맞힌 것은 28쌍, 정답→오답은 9쌍, 오답→정답은 7쌍이다. 방해 인물 조작 14쌍에서는 양쪽 정답 8쌍, 정답→오답 3쌍, 오답→정답 2쌍이었다. 정답 인물 전환 8쌍에서는 양쪽 정답 5쌍이었다. 사람의 pair 판정은 없으므로 이 결과를 검증된 최소대립쌍 성능으로 보고하지 않는다.

## 형식 오류와 채점

기존 파서를 그대로 사용했다. Haiku의 invalid는 target-only 1개, Full 3개다. Full의 N15, N18, N19는 정답 이름을 반환했으나 요구된 중립 ID를 쓰지 않았다. 미리 정한 규칙에 따라 기본 점수에는 오답으로 포함했다. 결과를 본 뒤 형식만 점검한 참고 계산에서 이 3개를 정답으로 인정하더라도 Full은 66/94(70.2%)다. target-only N16은 반환한 이름도 정답과 달랐다. 기본 점수, 정답, 문장 및 파싱 규칙은 수정하지 않았다.

## 동일 조건과 실행 복구

- 데이터, 정답, 후보 순서, seed, mcq_v1 프롬프트는 기존 실험과 동일하며 해시로 확인했다. 99개 개발셋 중 단일 정답 94개만 평가했다.
- 모델 ID `claude-haiku-5-5`, effort low, Claude Code 2.1.314. GPT는 reasoning low, Sonnet은 effort medium인 기존 결과를 재사용했다.
- API 키 없이 구독 로그인으로 실행했다. 모든 target-only 작업 후 Full을 실행했고, 매 요청은 새 CLI 세션이었다. `--allow-unreviewed`로만 실행했다.
- 평가 항목 188개에 대해 실제 모델 응답 164개, 동일 요청 재사용 24개다.
- 최초 실행에서 실행 경로 미존재 1회와 실행 파일 형식 오류 5회가 발생했다. 모두 모델 답변 이전의 프로세스 시작 실패였다.
- 파일 형식 오류 5건은 CLI가 정상화된 뒤 동일 입력으로 재개했다. 기존 성공 응답은 캐시로 보존했고 내용에 따른 재시도는 하지 않았다. 최종 missing은 0이다.
- `first_pass/`에 최초 기록을 보존했다. 최종 재개 기록의 cache hit 183개는 이전 성공 응답 복원도 포함하며, 최초부터 중복 프롬프트로 재사용된 24개와 구분한다. `calls.jsonl`은 누적 기록이다.

[Anthropic의 Haiku 안내](https://www.anthropic.com/claude/haiku)에서 Haiku 5.5의 Claude Code 제공과 모델 ID를 확인했다. 실제 사용 가능 여부는 구독 로그인과 응답 메타데이터로 별도 확인했다.

## 파일

- [세 모델 비교 HTML](../../analysis/batch2_model_comparison.html): 표, 역할별 결과, 문항별 답, 검색과 다운로드
- [비교 JSON](../../analysis/batch2_model_comparison.json), [비교 CSV](../../analysis/batch2_model_comparison.csv)
- [Haiku 단독 JSON](../../analysis/batch2_haiku_followup.json)
- `plan.json`: 후속 실행 전 계획과 원본 해시
- `recovery.json`, `first_pass/`: 전송 실패 복구 이력
- `haiku/*/calls.jsonl`: 요청과 응답, CLI 버전, 실패 이력
- `prepare.py`, `run_benchmark.py`, `analyze.py`, `compare.py`: 재현 절차

기존 연구의 생성·검수 모델 편향, 미완료 사람 검수, 개발 자료에 대한 반복 평가, 후보 순서 고정이라는 한계는 남는다. 문항이나 정답을 변경하지 않았으며 독립 본평가 결과로 사용하지 않는다.
