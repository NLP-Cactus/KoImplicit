# 81개 후속 검수 배분

A/B/C 각 27개, 비교 쌍 각 2개. 같은 시나리오는 한 명에게 배정했다. 개인별 HTML은 기존 검수 화면의 Local→Full 잠금, 자동 저장, JSON 이어하기와 CSV 내보내기를 재사용한다. 모든 개별 판정 뒤 비교 쌍을 판정하며, 최종 JSON의 `review_complete=true`를 확인한다.

`team_review.zip`에는 개인별 HTML과 안내 화면만 있다. `id_map.json`, `entity_id_map.json`, `assignment_manifest.json`은 담당자용 대응표이므로 검수자에게 전달하지 않는다. CSV의 중립 인물 ID는 분석 전 entity_id_map으로 원래 ID에 대응시켜야 한다. JSON에는 노출 여부와 시간, 개인별 판단을 보존한다.

이 배분은 문항당 한 명의 후속 확인이다. 세 명의 독립 일치도나 전체 600개의 사람 검수 완료로 처리하지 않는다. 결과를 받은 뒤 별도로 조정하며, 이 생성 작업은 문장·정답·검수 상태를 변경하지 않았다.
