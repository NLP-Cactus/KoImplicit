"""Write the scenario plan before dialogue generation. Never overwrite a plan."""
import datetime as dt
import hashlib
import json
from pathlib import Path

from koimplicit.scenarios import Scenario, save_scenarios

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'datasets/expansion600_v1'
TOPICS = {
 'A': '''도예 수업에서 처음 물레를 배우는 동료|자전거 수리 강습에 등록한 친구|동네 라디오에 사연을 보낸 이웃|야간 제빵반 실습을 마친 지인|수영장에서 자유형을 익히는 친구|사진 동호회 암실 작업을 배운 회원|반려식물 분갈이를 맡은 이웃|헌혈 예약 시간을 옮긴 동료|지역 축제 자원봉사 안내를 맡은 친구|목공 수업에서 책장을 완성한 지인|택배 보관소에서 물건을 찾아간 동료|새벽 시장에서 꽃을 사온 이웃|지역 합창단 독창 오디션을 본 친구|드론 조종 수업 첫 실습을 한 지인|산책 모임 경로를 답사한 회원|버스 종점에서 우산을 찾아온 동료|중고 악기를 직접 확인한 친구|학교 방송실 음향 연습을 한 지인|공유 주방에서 잼을 만든 이웃|서예 전시 작품을 제출한 회원|주말 농장에서 감자를 캔 친구|다이빙 체험을 예약한 동료|외국어 교환 모임 진행을 맡은 지인|천문 동아리 관측 장소를 찾은 회원|바느질 수업에서 가방을 만든 친구|독립 서점에서 낭독을 한 이웃|동물 보호소 산책 봉사를 한 지인|탁구 대회 예선에 나간 동료|지역 지도 제작에 참여한 친구|문화센터 난타 공연을 마친 회원'''.split('|'),
 'B': '''이사 상자에 물건 종류를 적는 상황|캠핑장에서 텐트 줄을 고치는 상황|공동 구매 물건을 나눠 담는 상황|동아리 포스터를 붙이는 상황|스터디룸 열쇠를 반납하는 상황|결혼식 축의금 봉투를 챙기는 상황|운동회 물통을 채우는 상황|사무실 화분에 물을 주는 상황|분식집에서 주문을 확인하는 상황|기차 여행 좌석을 바꾸는 상황|공연 뒤 무대 소품을 정리하는 상황|학교 실험 도구를 세척하는 상황|동네 장터에서 거스름돈을 세는 상황|박물관 모임 표를 찾는 상황|공방에서 앞치마를 세탁하는 상황|풋살 모임 조끼를 가져오는 상황|회의실 창문을 닫는 상황|합주실 마이크를 연결하는 상황|수확한 귤을 상자에 담는 상황|독서 모임 질문지를 출력하는 상황|버스 여행 간식을 나눠 주는 상황|작은 전시회 안내판을 세우는 상황|공원 청소 집게를 빌리는 상황|카페 마감 때 의자를 올리는 상황|학회 발표 순서를 확인하는 상황|공동 육아방 책을 소독하는 상황|영상 촬영 삼각대를 펼치는 상황|수산 시장에서 얼음을 구하는 상황|동창회 사진을 보내는 상황|체육관에서 배드민턴 네트를 걷는 상황'''.split('|'),
 'C': '''복지관에서 우쿨렐레 발표를 준비하는 지인|기능 시험 재응시 날짜를 잡은 친구|첫 개인전을 준비하는 동료|산악 구조 교육을 마친 지인|새 가게의 간판을 고르는 친구|주민 연극에서 첫 주연을 맡은 지인|장거리 달리기 완주를 준비하는 회원|제과 기능사 실기 연습을 하는 친구|청소년 멘토링을 시작한 동료|낚시 배 출항을 기다리는 지인|국악 경연 본선을 준비하는 친구|디자인 공모전에 작품을 내는 동료|점자 교재 제작 봉사를 하는 지인|수공예 판매 부스를 꾸미는 친구|새 팀에서 첫 발표를 맡은 동료|주말 텃밭에 모종을 심는 지인|장학금 면접을 기다리는 친구|신임 강사의 첫 강의를 준비하는 동료|동네 수리 봉사에 참여한 지인|연극 의상을 맞추러 가는 친구|나무 관리 자격 연수를 받는 동료|동요 작곡 대회에 나간 지인|보트 면허 실습에 참여한 친구|해설사 교육을 수료한 동료|사진집 원고를 마감하는 지인|수제 비누 체험을 진행하는 친구|목각 전시 출품을 준비하는 동료|도서관 이야기 교실을 맡은 지인|장거리 자전거 대회에 도전한 친구|소규모 영화제 상영을 준비한 동료'''.split('|'),
 'D': '''친구 셋이 볼링장 신발을 고르는 대화|동료 셋이 창고 상자를 옮기는 대화|형제자매 셋이 명절 음식을 나누는 대화|친구 셋이 버스 정류장에서 기다리는 대화|연극 회원 셋이 대본을 맞추는 대화|밴드 회원 셋이 합주 순서를 정하는 대화|동료 셋이 점심 식당을 찾는 대화|친구 셋이 카약 체험을 준비하는 대화|학생 셋이 실습 재료를 챙기는 대화|이웃 셋이 장터 천막을 세우는 대화|동료 셋이 우편물을 분류하는 대화|친구 셋이 등산화 끈을 고치는 대화|독서 회원 셋이 모임 자리를 정리하는 대화|친구 셋이 기차 안 짐칸을 쓰는 대화|자매와 사촌이 생일상을 차리는 대화|동료 셋이 카메라 렌즈를 점검하는 대화|친구 셋이 빙상장 입장을 준비하는 대화|합창 회원 셋이 연습실을 찾는 대화|이웃 셋이 공동 화단을 가꾸는 대화|친구 셋이 여행용 가방을 재는 대화|동료 셋이 행사 이름표를 나누는 대화|친구 셋이 추리 게임 설명을 듣는 대화|학생 셋이 조별 실험을 끝내는 대화|친구 셋이 놀이공원 지도를 보는 대화|동료 셋이 회식 뒤 택시를 잡는 대화|친구 셋이 야외 영화 좌석을 잡는 대화|가족 셋이 대청소를 시작하는 대화|봉사자 셋이 도시락 배달을 준비하는 대화|친구 셋이 방탈출 예약을 확인하는 대화|동료 셋이 체육대회 계주를 준비하는 대화'''.split('|'),
 'N': '''지하철에서 두고 내린 목도리|도서관 예약 도서의 수령|엘리베이터 앞 분실 장갑|자취방 방충망 수선|세탁소에 맡긴 커튼|편의점 택배의 포장|동네 빵집의 마지막 식빵|공원에서 빌린 돗자리|새 집의 인터넷 설치|재활용장에 내놓은 선풍기|온라인 수업 접속 오류|학교 매점의 품절 간식|점심 도시락의 뒤바뀐 뚜껑|학기말 사물함 정리|연구실 프린터의 용지 걸림|도서관 좌석 연장|체육 수업 준비물|졸업 앨범 사진 선택|합숙 때 빌린 충전기|조별 과제 참고 자료 찾기|팀 공유 달력의 일정 수정|회의 중 끊긴 화면 공유|출장에서 가져온 기념품|퇴근길 동료의 안경 수리|새 직원에게 알려 준 지름길|복사실의 남은 용지|사무실 냉장고 정리|외근 때 빌린 명찰|회의 자료의 잘못된 날짜|택시에서 되찾은 노트북 가방|요리 수업의 계량 실패|뜨개 모임의 바늘 교환|댄스 수업 자리 이동|요가원 체험 수업 예약|영화관 잃어버린 표|오케스트라 연습 악보 찾기|스케이트 수업 첫 넘어짐|당구 모임 시간 변경|도보 여행 지름길 확인|꽃꽂이 작품 포장|부모님 선물의 사이즈 교환|조카의 생일 카드|사촌에게 빌려 준 캐리어|가족 모임 음식 배달|동생의 시험 끝난 날|할머니 댁 장보기 목록|부부의 식탁 조립|형의 안 쓰는 책장|자녀의 미술 준비물|가족사진 촬영 의상|강릉 여행의 비 예보|제주 숙소의 늦은 입실|야영장 취사장 위치|해변의 대여 파라솔|휴게소에서 바꾼 운전자|여행지 버스의 막차|계곡에서 젖은 신발|철도역 보관함 번호|산장에서 남은 식재료|관광지 해설 시간|아파트 소방 훈련 안내|동네 작은 도서관 봉사|마을 축제 재사용 컵|골목 벽화 준비 작업|장난감 나눔 행사|옆집의 잘못 배달된 우편|주민센터 강좌 대기 명단|골목 청소 빗자루|공동 텃밭 물뿌리개|동네 잔치 떡 포장|반려견 미용 예약|고양이 급식기 설정|수조 청소용 호스|새 화분의 받침 접시|입양 상담 방문 시간|동물 병원에서 빌린 이동장|유기견 산책 시간|반려동물 사진 촬영|강아지 훈련 간식|이웃 고양이 임시 돌봄|연극표 예매 취소분|서점 사인회 대기 줄|야구장 응원 도구|농구 경기 뒤풀이|전시 도록 공동 주문|음악회 드레스 코드|벚꽃 사진의 흔들림|다큐멘터리 상영 뒤 대화|벼룩시장의 오래된 음반|공예 박람회 배송 신청|중고 거래 약속 장소|대여 자전거 반납 위치|체크카드 분실물 수령|재래시장 떡집 심부름|수선한 바지 찾는 날|구두 밑창 교체|휴대폰 액정 보호 필름|장보기 카트 반환|택배 기사에게 전달한 메모|우체국 등기 발송|수영장 사물함 열쇠|실내 암벽장 안전 교육|테니스 라켓 줄 교체|마라톤 물품 보관|헬스장 수건의 혼동|배구 모임 공기 주입|줄넘기 수업 음악 선택|오리엔티어링 지도 해독|양궁 체험 손 보호대|펜싱 동아리 장비 정리|공유 작업실 예약 겹침|팟캐스트 녹음 파일 이름|영상 편집 자막 오타|온라인 판매 사진 재촬영|동인지 인쇄본 확인|교환 일기의 다음 차례|퍼즐 모임의 빠진 조각|보드게임 규칙 설명|취미 번역 모임의 마감|손편지에 빠뜨린 우표'''.split('|'),
}
NAMES = '지안 도윤 서아 하준 나린 시우 소민 재윤 예나 태민 수아 은호 다온 유찬 채아 준서 혜원 선우 아린 주원 유진 건우 다희 민재 소율 현우 지유 승민 이현 하린'.split()
RULES = [
 '독립 창작. 기존 문항이나 실제 말뭉치를 복사하지 않는다. 이름만 바꾼 복제를 하지 않는다.',
 '2~6턴, 각 턴 한두 문장. 마지막 턴에 목표 서술어가 정확히 한 번 등장하고 그 주어가 생략되어야 한다.',
 '주절 또는 표시한 절에 나/너/쟤/이름을 적어 놓고 생략이라고 하지 않는다. 대상은 단수 인물이다.',
 '친한 사이의 자연스러운 구어체. 같은 사람이 연달아 말하는 형식적 턴 분할을 피한다.',
 '대화 속 질문과 답, 요청과 반응이 실제로 이어져야 한다. 문장에 쟤를 억지로 지운 느낌을 피한다.',
 '단순히 다른 이름이 등장해 헷갈리는 것과 두 해석이 동등하게 가능한 모호함을 구분한다.',
 '3인 대화의 청자는 호격/2인칭 또는 직전 질문·제안에 대한 내용상 응답으로 식별한다. 알 수 없으면 null.',
 'anchor는 목표 이전 발화를 역순으로 검사한 마지막 절의 단수 인간 주어(경험자·대주어 포함). 마지막 이름이 아니다. 비인간·복수는 건너뛰되 단수 인물이 불명확하면 null로 멈춘다.',
 '어미·높임·어휘는 허용되는 언어 단서다. 단서를 숨기기 위해 어색한 말을 만들지 말고 linguistic_cues에 기록한다.',
]
VARIANTS = {
 'A': [('base','T1',None,[]), ('distractor','T1','base',['distractor']), ('shift','T2','base',['referent_shift']), ('shift_distractor','T2','shift',['distractor'])],
 'B': [('speaker','P2',None,[]), ('addressee','P1','speaker',['speaker_role']), ('third','T1','addressee',['referent_shift']), ('third_distractor','T1','third',['distractor'])],
 'C': [('keep_other','T1',None,[]), ('keep_same','T1','keep_other',['anchor_speaker']), ('shift_other','T1','keep_other',['anchor_entity']), ('shift_same','T1','shift_other',['anchor_speaker'])],
 'D': [('vocative','P1',None,[]), ('adjacency','P1','vocative',['linguistic_cue']), ('third_in_3p','P3',None,[]), ('ambiguous',None,None,[])],
}
DESCRIPTIONS = {
 'A': '동일한 목표 발화로 화제 T1/T2를 전환한다. distractor는 정답보다 나중에 다른 제3자 이름을 비주어·조력자로 언급하되 주된 화제가 유지된다. base/distractor는 T1, shift/shift_distractor는 T2. 모든 변형의 목표 화자 P2, 청자 P1. 목표 발화 네 개를 동일하게 유지한다.',
 'B': 'speaker는 P2 자신의 행동, addressee는 상대 P1의 행동, third/third_distractor는 대화 밖 T1의 행동을 자연스럽게 지칭한다. 목표 화자 P2, 청자 P1. 서술어와 가능하면 목표 발화 동일. third_distractor에서 T2가 비주어·조력자로 뒤에 언급되어도 화제는 T1이다.',
 'C': '네 변형 모두 목표 화자 P2, 청자 P1, 정답 T1, 목표 발화 동일. keep는 anchor T1, shift는 anchor T2. other는 anchor 발화자 P1, same은 anchor 발화자 P2. 각 변형에 그 anchor가 성립하도록 설계한다. 목표 직전 발화를 억지로 사람 주어 없는 말로 만들지 말고 자연스러운 사물·일정 질문을 활용할 수 있다. 인간 경험자가 있으면 그것도 anchor이므로 주의한다. 목표 서술어의 행위는 앞서 T1만 하는 것으로 자연스럽게 설정한다.',
 'D': '모든 변형에서 세 사람이 실제로 말하고 목표 화자는 P2다. vocative/adjacency는 정답·청자 P1. 두 변형의 앞 문맥은 동일하며 목표 발화의 호격 유무만 다르다. 호격 없는 adjacency에서도 P1의 질문/제안에 대한 답 내용으로 청자가 명확해야 한다. third_in_3p는 청자 P1에게 P3의 행동을 이야기하며 주어 생략이 자연스럽다. ambiguous는 별도 대화: 목표에서 P1/P3 중 누구인지 동등하게 가능하며 gold와 addressee는 null, 자연스러운 말 자체를 부자연스럽게 만들지 않는다.',
}

def main():
    path = ROOT / 'datasets/scenarios/expansion600_v1.jsonl'
    assert not path.exists(), 'Plan already exists; do not overwrite.'
    scenarios, assignments = [], {}
    for group, topics in TOPICS.items():
        assert len(topics) == (120 if group == 'N' else 30), (group, len(topics))
        for i, topic in enumerate(topics):
            number = len(scenarios)
            names = [NAMES[(number * 7 + j * 3) % len(NAMES)] for j in range(4)]
            ids = ['P1','P2','P3'] if group == 'D' else ['P1','P2','T1','T2']
            participants = [dict(entity_id=p, name=n, in_dialogue=p.startswith('P')) for p,n in zip(ids,names)]
            role = ['speaker','addressee','third_party'][i % 3] if group == 'N' else None
            gold = {'speaker':'P2','addressee':'P1','third_party':'T1'}.get(role)
            variants = VARIANTS.get(group, [('base',gold,None,[])])
            descriptions = DESCRIPTIONS.get(group, f'정답 역할 {role}, 정답 인물 {gold}, 목표 화자 P2와 청자 P1. 생활 속 작은 불편·확인·제안을 중심으로 자연스러운 대화를 쓴다. T1/T2는 필요한 경우에만 언급. 통제 문항의 틀을 억지로 반복하지 않는다.')
            sid = f'X{group}{i+1:03d}'
            sc = Scenario(scenario_id=sid, dataset='naturalistic' if group=='N' else 'controlled',
                title=topic, setting=f'{topic}. P1과 P2는 서로 아는 사이이며 이름을 직접 부를 수 있다.' + (' P3도 함께 있다.' if group=='D' else ' T1과 T2는 서로 아는 지인이다.'),
                participants=participants, intended_gold_id=variants[0][1],
                conditions={'target_role':role}, required_context=[descriptions], naturalness_constraints=RULES,
                variants=[dict(variant=v,expected_gold_id=g,pair_with=p,manipulated_variables=m,
                    expected_gold_change=None if p is None else g != next(x[1] for x in variants if x[0]==p),
                    description=f'{v}: {descriptions}') for v,g,p,m in variants if v!='base'],
                source_note='2026-10-30 사용자 승인 신규 600개. 독립 작성 시나리오. 실제 수집 말뭉치 아님.')
            scenarios.append(sc)
            assignments[sid] = {'group':group,'model':'gpt' if i%2==0 else 'sonnet',
                'variants':[{'variant':v,'gold':g,'pair_with':p,'manipulated_variables':m} for v,g,p,m in variants]}
    save_scenarios(scenarios,path)
    OUT.mkdir(exist_ok=True)
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    plan = {'created_at':dt.datetime.now().astimezone().isoformat(), 'n_samples':600,'n_scenarios':240,
        'controlled':480,'naturalistic':120,'intended_ambiguous_controls':30,'intended_clear':570,
        'seed':20261030,'assignments':assignments,'scenario_sha256':sha(path),
        'generation':'240 requests, each scenario generated together to preserve contrasts; alternating GPT/Sonnet within each group.',
        'review':'Two independent models; all Local before Full; batches of at most 10 unrelated scenarios. Random opaque review IDs and neutral candidate IDs, no author labels. Batch context is a limitation.',
        'selection':'No benchmark in this run. Review disagreements retained and flagged, never automatically relabeled or discarded. Model review is not human verification.',
        'status_policy':'Keep candidate status until exception adjudication and freeze. Record model-review passes separately.',
        'retry_policy':'Same input only for transport/invalid JSON or structural contract failures; retain all raw attempts. Semantic disagreements do not trigger regeneration.',
        'protected_development_sha256':{f:sha(ROOT/'datasets/batch2_dev_v1'/f) for f in ['dialogues.jsonl','labels.jsonl']}}
    (OUT/'plan.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2)+'\n')
    print(f'Frozen {len(scenarios)} scenarios / 600 planned items.')

if __name__ == '__main__':
    main()
