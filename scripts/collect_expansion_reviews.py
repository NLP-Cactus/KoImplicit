"""Validate submitted follow-up packets and report observations without adjudicating."""
from collections import Counter
from datetime import datetime, timezone
import hashlib
import html
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
PACKETS = ROOT / 'annotations/expansion600_v2_team3'
DEST = ROOT / 'results/analysis/expansion600_human_intake'


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def timestamp(value):
    result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    assert result.tzinfo is not None, 'Timezone missing'
    return result


def validate_submission(data, packet):
    assert data['format'] == packet['format'] and data['form_id'] == packet['form_id']
    assert data['data_hash'] == packet['data_hash'] and data['dataset_version'] == packet['dataset_version']
    assert data['stage'] == 'done' and data['review_complete'] is True
    assert data['review_scope'] == 'single_reviewer_followup' and data['independent_commitment'] is True
    assert isinstance(data['annotator'], str) and 0 < len(data['annotator'].strip()) <= 40
    assert re.fullmatch('[a-f0-9]{24}', data['session_id'])
    assert data['prior_exposure'] in ('yes', 'no', 'unsure')
    assert data['full_completed_at'] == data['completed_at']
    assert data['review_completed_at'] == data['pair_completed_at']
    keys = ['started_at', 'local_submitted_at', 'full_started_at', 'completed_at', 'pair_completed_at', 'updated_at']
    times = [timestamp(data[k]) for k in keys]
    assert times == sorted(times), 'Invalid stage order'
    items = {r['review_id']: r for r in packet['items']}
    for phase, lower, upper in [('local', times[0], times[1]), ('full', times[2], times[3])]:
        answers = data['answers'][phase]
        assert set(answers) == set(items), 'Missing or extra item'
        order = data['order'][phase]
        assert len(order) == len(items) and set(order) == set(items), 'Invalid item order'
        assert type(data['position'][phase]) is int and 0 <= data['position'][phase] < len(items)
        for rid, answer in answers.items():
            item = items[rid]
            assert answer['ambiguity'] in ('unambiguous', 'ambiguous', 'uncertain')
            if answer['ambiguity'] == 'unambiguous':
                assert answer['referent_id'] in {p['id'] for p in item['candidates']}
            else:
                assert answer['referent_id'] == ''
            assert answer['context_sufficient'] in ('yes', 'no')
            assert isinstance(answer['notes'], str) and 0 < len(answer['notes'].strip()) <= 1500
            assert lower <= timestamp(answer['recorded_at']) <= upper
            if phase == 'full':
                assert answer['naturalness_1to5'] in ('1', '2', '3', '4', '5')
                assert answer['addressee_id'] in [*item['addressee_candidates'], 'unknown']
            else:
                assert answer['naturalness_1to5'] == '' and answer['addressee_id'] == ''
    assert set(data['pair_answers']) == {p['pair_id'] for p in packet['pairs']}
    for answer in data['pair_answers'].values():
        assert all(answer[k] in ('yes', 'no', 'uncertain') for k in ['pair_valid', 'only_claimed_changed', 'referent_changed'])
        assert isinstance(answer['notes'], str) and 0 < len(answer['notes'].strip()) <= 1500
        assert times[3] <= timestamp(answer['recorded_at']) <= times[4]


def comparison_flags(answer, author):
    flags = []
    if author['gold'] is None:
        if answer['ambiguity'] != 'ambiguous': flags.append('모호성 대조군 판정 차이')
    else:
        if answer['ambiguity'] != 'unambiguous': flags.append('명료성 확인')
        if answer['referent_id'] != author['gold']: flags.append('작성 의도와 지시 대상 차이')
        if answer['context_sufficient'] != 'yes': flags.append('문맥 충분성 확인')
    if int(answer['naturalness_1to5']) < 4: flags.append('자연스러움 확인')
    if author['names'].get(answer['addressee_id']) != author['addressee_name']: flags.append('청자 판정 차이')
    return flags


def render(result):
    esc = lambda value: html.escape(str(value))
    summary = result['summary']
    cards = []
    for row in sorted(result['items'], key=lambda r: (not bool(r['flags'] or r['note_flags']), r['sample_id'])):
        full = row['answers']['full']; flags = row['flags'] + row['note_flags']
        title = ' / '.join(flags) if flags else '응답 대조상 차이 없음 — 최종 조정 전'
        cards.append(f'<article data-flag="{str(bool(flags)).lower()}"><h2>{esc(row["sample_id"])} · {esc(row["annotator"])}</h2><p class="flag">{esc(title)}</p><pre>{esc(row["dialogue"])}</pre><p>검수자 판정: {esc(full["ambiguity"])} / 주어 {esc(row["referent_name"] or "미확정")} / 청자 {esc(row["addressee_name"] or "미확정")} / 자연스러움 {full["naturalness_1to5"]}</p><blockquote>{esc(full["notes"])}</blockquote><details><summary>작성 의도와 기존 확인 사유</summary><p>작성 의도: {esc(row["author_gold_name"] or "모호함")} / 청자: {esc(row["author_addressee_name"] or "미확정")}</p><p>{esc(" / ".join(row["previous_flags"]))}</p><p>Local: {esc(row["answers"]["local"]["ambiguity"])} — {esc(row["answers"]["local"]["notes"])}</p></details></article>')
    pairs = ''.join(f'<article><h3>{esc(p["source_pair_id"])} · {esc(p["annotator"])}</h3><p>비교 적절성: {esc(p["answer"]["pair_valid"])} / 선언한 변화만 있는가: {esc(p["answer"]["only_claimed_changed"])} / 지시 인물 변화: {esc(p["answer"]["referent_changed"])}</p><blockquote>{esc(p["answer"]["notes"])}</blockquote><p>자동 구조 검사에서 선언하지 않은 차이: {esc(", ".join(p["unclaimed_differences"]))}. 사람 의견과 대조할 항목이며 자동 해제하지 않았습니다.</p></article>' for p in result['pairs'])
    return f'''<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>KoImplicit 사람 검수 접수</title><style>body{{font:16px/1.7 system-ui;max-width:1000px;margin:auto;padding:24px;background:#f5f7f6}}article,header{{background:white;padding:22px;margin:18px 0;border:1px solid #ddd;border-radius:12px}}pre{{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit}}h2{{font-size:20px}}.flag{{color:#923c20}}blockquote{{margin:16px 0;padding:12px;background:#eef5f0;white-space:pre-wrap}}button{{font:inherit;padding:10px}}[hidden]{{display:none!important}}</style><header><h1>사람 검수 접수 · {summary['received_items']}/81개</h1><p>수신: {esc(', '.join(summary['received_reviewers']))} / 미수신: {esc(', '.join(summary['missing_assignments']) or '없음')}</p><p>응답 대조상 확인 항목 {summary['field_followup_items']}개, 별도 메모 확인 {summary['additional_note_items']}개. 판정 수치가 맞아도 메모와 비교 쌍 검토 후 최종 조정합니다.</p><p>담당자용: 작성자 정보가 있습니다. 아직 제출하지 않은 검수자에게 공유하지 마세요. 문항당 한 명의 후속 확인이며 정답·채택 상태는 변경하지 않았습니다.</p><button id="toggle">전체 접수 문항 보기</button></header><main>{''.join(cards)}</main><section><h2>접수된 비교 쌍 {len(result['pairs'])}개</h2>{pairs}</section><script>let flagsOnly=true;function render(){{document.querySelectorAll('main article').forEach(x=>x.hidden=flagsOnly&&x.dataset.flag==='false');document.getElementById('toggle').textContent=flagsOnly?'전체 접수 문항 보기':'확인 항목만 보기';}}document.getElementById('toggle').onclick=()=>{{flagsOnly=!flagsOnly;render();}};render();</script></html>'''


def main():
    manifest = read(PACKETS/'assignment_manifest.json')
    for path,digest in manifest['source_sha256'].items(): assert sha(ROOT/path) == digest
    mapping = read(PACKETS/'id_map.json'); entities = read(PACKETS/'entity_id_map.json')
    old = {r['sample_id']:r for r in read(ROOT/'results/analysis/expansion600_v2_review.json')['items']}
    pair_specs = {p['pair_id']:p for p in read(ROOT/'datasets/expansion600_v2/pairs.json')['pairs']}
    assignments = {f'expansion600-v2-team3-{a["reviewer"]}':a for a in manifest['assignments']}
    submissions = []; seen = set(); people = set(); items = []; pairs = []
    for path in sorted(ROOT.glob('review_*complete.json')):
        data = read(path)
        if data.get('format') != 'koimplicit-human-followup-v2': continue
        assert data['form_id'] in assignments and data['form_id'] not in seen, 'Unknown/duplicate assignment'
        assert data['annotator'] not in people, 'Same reviewer submitted multiple assignments'
        assignment = assignments[data['form_id']]
        page = PACKETS/assignment['file']; assert sha(page) == assignment['html_sha256']
        packet = json.loads(re.search(r'<script id="review-data" type="application/json">(.*?)</script>', page.read_text(), re.S)[1])
        validate_submission(data, packet)
        seen.add(data['form_id']); people.add(data['annotator'])
        submissions.append({'file':path.name,'sha256':sha(path),'assignment':assignment['reviewer'],'annotator':data['annotator'],
                            'prior_exposure':data['prior_exposure'],'review_completed_at':data['review_completed_at'],'validation':'passed'})
        for rid in assignment['review_ids']:
            sid = mapping[rid]; author = old[sid]; answers = {}
            for phase in ['local','full']:
                source = data['answers'][phase][rid]
                answers[phase] = {**source,'referent_id':entities[rid].get(source['referent_id']), 'addressee_id':entities[rid].get(source['addressee_id'])}
            full = answers['full']; flags = comparison_flags(full, author)
            note_flags = []
            if author['gold'] is None and re.search(r'모두|둘.*에게|둘.*한테|아무나', full['notes']):
                note_flags.append('복수·불특정 대상 해석 여부: 메모 수동 확인')
            items.append({'sample_id':sid,'review_id':rid,'assignment':assignment['reviewer'],'annotator':data['annotator'],
                          'prior_exposure':data['prior_exposure'],'answers':answers,'flags':flags,'note_flags':note_flags,
                          'referent_name':author['names'].get(full['referent_id']),'addressee_name':author['names'].get(full['addressee_id']),
                          'dialogue':author['dialogue'],'author_gold_name':author['gold_name'],'author_addressee_name':author['addressee_name'],
                          'previous_flags':author['flags'],'annotation_status_changed':False})
        for pid,source_id in assignment['pair_map'].items():
            pairs.append({'pair_id':pid,'source_pair_id':source_id,'annotator':data['annotator'],
                          'answer':data['pair_answers'][pid],'unclaimed_differences':pair_specs[source_id]['unclaimed_differences']})
    assert len({r['sample_id'] for r in items}) == len(items)
    summary = {'created_at':datetime.now(timezone.utc).isoformat(),'received_reviewers':[f'{r["assignment"]}: {r["annotator"]}' for r in submissions],
               'missing_assignments':[a['reviewer'] for key,a in assignments.items() if key not in seen],
               'received_items':len(items),'pending_items':81-len(items),'received_pairs':len(pairs),'pending_pairs':6-len(pairs),
               'field_followup_items':sum(bool(r['flags']) for r in items),'field_match_items':sum(not r['flags'] for r in items),
               'additional_note_items':sum(bool(r['note_flags']) and not r['flags'] for r in items),
               'combined_followup_items':sum(bool(r['flags'] or r['note_flags']) for r in items),
               'flag_counts':dict(Counter(f for r in items for f in r['flags'])),
               'pair_followup_answers':sum(any(p['answer'][k]!='yes' for k in ['pair_valid','only_claimed_changed']) for p in pairs),
               'dataset_modified':False,'adjudication_performed':False,'scope':'single reviewer per assigned item; no inter-rater agreement estimated'}
    result = {'summary':summary,'submissions':submissions,'items':items,'pairs':pairs}
    DEST.parent.mkdir(parents=True,exist_ok=True)
    DEST.with_suffix('.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    DEST.with_suffix('.html').write_text(render(result))
    for path,digest in manifest['source_sha256'].items(): assert sha(ROOT/path) == digest
    print(json.dumps(summary,ensure_ascii=False,indent=2))


if __name__ == '__main__':
    main()
