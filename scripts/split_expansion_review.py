"""Build three offline review packets from the frozen 81-item follow-up list."""
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import random
import re
import zipfile

from koimplicit.annotation import SHEET_FIELDS, review_id_map, sheet_row
from koimplicit.schema import load_dataset

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'annotations/expansion600_v2_team3'
SOURCE = ROOT / 'datasets/expansion600_v2'
REPORT = ROOT / 'results/analysis/expansion600_v2_review.json'
SEED = 20261207


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')


def allocate(rows, pairs):
    groups = defaultdict(list)
    for row in rows:
        groups[row['scenario_id']].append(row['sample_id'])
    pair_counts = Counter(p['scenario_id'] for p in pairs)
    lanes = [[], [], []]
    sizes = [0, 0, 0]
    workloads = [0, 0, 0]
    rng = random.Random(SEED)
    order = list(groups)
    rng.shuffle(order)
    order.sort(key=lambda sid: (-pair_counts[sid], -len(groups[sid])))
    for sid in order:
        available = [i for i in range(3) if sizes[i] + len(groups[sid]) <= 27]
        assert available, 'Scenario-preserving allocation needs adjustment'
        index = min(available, key=lambda i: (workloads[i], sizes[i], len(lanes[i]), i)
                    if pair_counts[sid] else (sizes[i], len(lanes[i]), i))
        lanes[index].append(sid)
        sizes[index] += len(groups[sid])
        workloads[index] += pair_counts[sid]
    assert sizes == [27, 27, 27] and workloads == [2, 2, 2]
    return [[sample_id for sid in lane for sample_id in groups[sid]] for lane in lanes]


PAIR_PANEL = '''<section id="pair-panel" class="panel" hidden>
<h2>마지막 단계: 비교 쌍 확인</h2>
<p>개별 문항 답변은 잠겼습니다. 아래 두 대화를 비교하고, 설명된 변화 외에 해석에 영향을 주는 변화가 있는지 적어 주세요. 앞에서 고른 답변은 다시 바꾸지 않습니다.</p>
<form id="pair-form"><div id="pair-items"></div><button class="primary" type="submit">비교 쌍 제출하고 검수 마치기</button></form>
<p id="pair-status" role="status"></p></section>'''

PAIR_SCRIPT = r'''
const PAIRS = new Map(DATA.pairs.map(p=>[p.pair_id,p]));
const PAIR_FIELDS = ['pair_valid','only_claimed_changed','referent_changed','notes'];
function pairProblem(answer){
 if(!answer || ['pair_valid','only_claimed_changed','referent_changed'].some(k=>!['yes','no','uncertain'].includes(answer[k])))return '비교 쌍의 세 항목을 모두 선택해 주세요.';
 if(typeof answer.notes!=='string' || !answer.notes.trim())return '비교 판단의 근거를 적어 주세요.';
 return '';
}
function pairsDone(value=state){return !!value?.pair_completed_at && DATA.pairs.every(p=>!pairProblem(value.pair_answers[p.pair_id]));}
const originalValidState=validState;
validState=function(value){
 originalValidState(value);
 if(!value.pair_answers || typeof value.pair_answers!=='object' || Array.isArray(value.pair_answers))throw Error('비교 쌍 답변 형식이 올바르지 않습니다.');
 for(const [id,a] of Object.entries(value.pair_answers)){
  if(!PAIRS.has(id) || !a || PAIR_FIELDS.some(k=>typeof a[k]!=='string') || a.notes.length>1500 || ['pair_valid','only_claimed_changed','referent_changed'].some(k=>!['','yes','no','uncertain'].includes(a[k])) || typeof a.recorded_at!=='string' || !Number.isFinite(Date.parse(a.recorded_at)))throw Error('비교 쌍 답변 범위가 올바르지 않습니다.');
 }
 if(value.stage!=='done' && (Object.keys(value.pair_answers).length || value.pair_completed_at))throw Error('개별 문항 제출 전에 비교 쌍을 판정할 수 없습니다.');
 if(value.pair_completed_at && (!Number.isFinite(Date.parse(value.pair_completed_at)) || !pairsDone(value)))throw Error('비교 쌍 제출 기록이 올바르지 않습니다.');
 return value;
};
const originalConflict=lockForConflict;
lockForConflict=function(){originalConflict();document.querySelectorAll('#pair-form select,#pair-form textarea,#pair-form button').forEach(el=>el.disabled=true);};
const originalRender=render;
render=function(){
 originalRender();
 $('pair-panel').hidden=state?.stage!=='done';
 $('download-final').disabled=!pairsDone();
 if(state?.stage!=='done')return;
 const complete=pairsDone();
 $('done').querySelector('h2').textContent=complete?'검수를 마쳤습니다.':'개별 문항 검수 완료 — 아래 비교 쌍 2개가 남았습니다.';
 $('pair-status').textContent=complete?'비교 쌍 답변도 제출했습니다. 결과 JSON을 내려받아 공유해 주세요.':'비교 쌍까지 제출해야 최종 결과 JSON을 내려받을 수 있습니다.';
 $('pair-items').replaceChildren();
 for(const pair of DATA.pairs){
  const section=document.createElement('section');section.className='panel';
  const title=document.createElement('h3');title.textContent='비교 '+pair.pair_id;section.append(title);
  const claim=document.createElement('p');claim.textContent='확인할 변화: '+pair.claimed_changes;section.append(claim);
  for(const [label,id] of [['대화 A',pair.review_a],['대화 B',pair.review_b]]){
   const h=document.createElement('strong');h.textContent=label+' · '+id;section.append(h);
   const text=document.createElement('div');text.className='dialogue';text.textContent=ITEMS.get(id).full.dialogue;section.append(text);
  }
  const answer=state.pair_answers[pair.pair_id]||{};
  for(const [field,label] of [['pair_valid','이 두 대화가 설명된 변화를 비교하기에 적절한가요?'],['only_claimed_changed','설명된 변화 외에는 해석에 영향을 주는 차이가 없나요?'],['referent_changed','두 대화에서 생략된 주어가 가리키는 인물이 달라지나요?'],['notes','판단 근거 또는 수정 의견']]){
   const key=pair.pair_id+'-'+field,lab=document.createElement('label');lab.htmlFor=key;lab.textContent=label;section.append(lab);
   const input=document.createElement(field==='notes'?'textarea':'select');input.id=key;input.dataset.pair=pair.pair_id;input.dataset.field=field;input.required=true;
   if(field==='notes')input.maxLength=1500;
   else input.append(...[['','선택해 주세요'],['yes','예'],['no','아니요'],['uncertain','판단하기 어려움']].map(([v,t])=>new Option(t,v)));
   input.value=answer[field]||'';input.disabled=complete||conflicted;section.append(input);
  }
  $('pair-items').append(section);
 }
 $('pair-form').querySelector('button').disabled=complete||conflicted;
};
$('pair-form').addEventListener('input',()=>{
 if(conflicted || state?.stage!=='done' || pairsDone())return;
 for(const pair of DATA.pairs){const a={recorded_at:now()};for(const field of PAIR_FIELDS)a[field]=$(pair.pair_id+'-'+field).value;state.pair_answers[pair.pair_id]=a;}
 persist();error('');
});
$('pair-form').addEventListener('submit',event=>{
 event.preventDefault();if(conflicted || state?.stage!=='done' || pairsDone())return;
 $('pair-form').dispatchEvent(new Event('input'));
 if(conflicted)return;
 for(const pair of DATA.pairs){const problem=pairProblem(state.pair_answers[pair.pair_id]);if(problem){error(problem);return;}}
 if(!window.confirm('비교 쌍 답변을 제출할까요? 제출 후에는 수정할 수 없습니다.'))return;
 state.pair_completed_at=now();persist();render();error('');$('done').querySelector('h2').focus();
});
'''


def make_page(template, data, label):
    payload = json.dumps(data, ensure_ascii=False).replace('<', '\\u003c')
    page = re.sub(r'(<script id="review-data" type="application/json">).*?(</script>)',
                  lambda m: m[1] + payload + m[2], template, count=1, flags=re.S)
    page = page.replace('11개', '27개').replace('max="11"', 'max="27"')
    page = page.replace('<title>KoImplicit | 개인 검수</title>', f'<title>KoImplicit | 검수자 {label} · 27개</title>')
    page = page.replace('대화를 읽고, 해석을 남겨 주세요.', f'검수자 {label} · 담당 문항 27개')
    page = page.replace('Local 27개 → Full 27개 /', 'Local 27개 → Full 27개 → 비교 쌍 2개 /')
    page = page.replace('문항 간 비교와 최종 조정은 별도로 진행합니다.', '이 배분은 문항당 한 명의 1차 확인입니다. 비교 쌍 확인은 아래에서 진행하고, 최종 조정은 결과를 모은 뒤 진행합니다.')
    page = page.replace('<span id="step-done">3. 결과 공유</span>', '<span id="step-done">3. 비교 쌍·결과 공유</span>')
    page = page.replace('<p id="save-status"', PAIR_PANEL + '\n<p id="save-status"', 1)
    page = page.replace('answers:{local:{},full:{}},local_submitted_at:', 'answers:{local:{},full:{}},pair_answers:{},pair_completed_at:null,local_submitted_at:', 1)
    page = page.replace("JSON.stringify(state,null,2)+'\\n'", "JSON.stringify({...state,review_complete:state.stage==='done'&&pairsDone(),review_scope:'single_reviewer_followup',full_completed_at:state.completed_at,review_completed_at:state.pair_completed_at},null,2)+'\\n'", 1)
    page = page.replace("state.stage==='done'?'complete':'draft'", "state.stage==='done'&&pairsDone()?'complete':'draft'", 1)
    marker = '  if(state && !window.confirm(\'현재 답변 대신'
    guard = "  if(state && imported.session_id===state.session_id && state.pair_completed_at && (imported.pair_completed_at!==state.pair_completed_at || JSON.stringify(imported.pair_answers)!==JSON.stringify(state.pair_answers)))throw Error('제출한 비교 쌍 답변을 이전 상태로 되돌릴 수 없습니다.');\n"
    assert marker in page
    page = page.replace(marker, guard + marker, 1)
    marker = 'try{lastSaved=localStorage.getItem(KEY);'
    assert marker in page
    return page.replace(marker, PAIR_SCRIPT + '\n' + marker, 1)


def main():
    assert not OUT.exists(), f'Refusing to overwrite existing review packets: {OUT}'
    report = json.loads(REPORT.read_text())
    rows = [r for r in report['items'] if not r['review_pass']]
    samples = {s.sample_id: s for s in load_dataset(SOURCE)}
    pairs = [p for p in json.loads((SOURCE / 'pairs.json').read_text())['pairs'] if not p['is_single_variable_pair']]
    assert len(rows) == 81 and len(pairs) == 6
    lanes = allocate(rows, pairs)
    mapping = review_id_map([samples[r['sample_id']] for r in rows], SEED)
    reverse = {sid: rid for rid, sid in mapping.items()}
    template = (ROOT / 'docs/batch2_annotation.html').read_text()
    protected = {str(p.relative_to(ROOT)): digest(p) for p in [REPORT, SOURCE/'dialogues.jsonl', SOURCE/'labels.jsonl', SOURCE/'pairs.json']}
    manifest = {'dataset_version':'expansion600_v2', 'seed':SEED, 'source_sha256':protected,
                'scope':'81 flagged items; one reviewer per item, not three independent votes or automatic acceptance',
                'item_count':81, 'scenario_count':54, 'pair_count':6, 'assignments':[]}
    entity_maps = {}
    OUT.mkdir(parents=True)
    for index, ids in enumerate(lanes):
        label = 'ABC'[index]
        items = []
        for sid in sorted(ids):
            sample = samples[sid];rid = reverse[sid]
            people = list(sample.record.participants)
            random.Random(f'{SEED}:{rid}').shuffle(people)
            entities = {p.entity_id:f'E{i}' for i,p in enumerate(people,1)}
            entity_maps[rid] = {v:k for k,v in entities.items()}
            item = {'review_id':rid, 'candidates':[{'id':entities[p.entity_id],'name':p.name} for p in people],
                    'addressee_candidates':[entities[p.entity_id] for p in people if p.in_dialogue and p.entity_id!=sample.record.speaker_id]}
            for phase in ['local','full']:
                row = sheet_row(sample,0,rid,phase)
                row['candidates'] = '; '.join(f'{entities[p.entity_id]}={p.name}' for p in people)
                item[phase] = row
            items.append(item)
        packet_pairs = []
        private_pairs = {}
        for number,pair in enumerate(pairs,1):
            if pair['a'] not in ids:continue
            assert pair['b'] in ids
            pid = f'Q{number:03d}'
            packet_pairs.append({'pair_id':pid,'review_a':reverse[pair['a']],'review_b':reverse[pair['b']],
                                 'claimed_changes': ' / '.join({'referent_shift':'생략된 주어가 가리키는 인물', 'speaker_role':'목표 발화의 화자와 지시 인물의 관계'}[v] for v in pair['claimed_manipulations'])})
            private_pairs[pid] = pair['pair_id']
        data = {'format':'koimplicit-human-followup-v2','form_id':f'expansion600-v2-team3-{label}',
                'dataset_version':'expansion600_v2','sheet_fields':SHEET_FIELDS,'items':items,'pairs':packet_pairs}
        data['data_hash'] = hashlib.sha256(json.dumps(data,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
        page = make_page(template,data,label)
        assert len(items)==27 and len(packet_pairs)==2
        for sid in samples:assert sid not in page, f'Leaked sample ID: {sid}'
        for key in ['gold_referent_id','author_rationale','anchor_referent_id','validation_metadata','scenario_id','variant']:
            assert key not in page, f'Leaked private field: {key}'
        filename = f'reviewer_{label}.html'
        (OUT/filename).write_text(page)
        manifest['assignments'].append({'reviewer':label,'file':filename,'item_count':27,
                                       'scenario_count':len({samples[s].record.scenario_id for s in ids}),
                                       'sample_ids':sorted(ids),'review_ids':sorted(reverse[s] for s in ids),
                                       'pair_map':private_pairs,'data_hash':data['data_hash'],'html_sha256':digest(OUT/filename)})
    assert len({s for lane in lanes for s in lane})==81
    write_json(OUT/'id_map.json',mapping)
    write_json(OUT/'entity_id_map.json',entity_maps)
    write_json(OUT/'assignment_manifest.json',manifest)
    links=''.join(f'<li><a href="reviewer_{x}.html">검수자 {x}: 27개 + 비교 쌍 2개</a></li>' for x in 'ABC')
    (OUT/'index.html').write_text('<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>KoImplicit 3인 검수 배분</title><style>body{font:18px/1.8 system-ui;max-width:780px;margin:40px auto;padding:20px}li{margin:18px 0}</style><h1>81개 문항 · 세 명이 27개씩</h1><p>각자 A·B·C 중 하나를 맡고 해당 HTML 파일만 전달받으세요. 각 파일은 인터넷 없이 열 수 있습니다.</p><ol>'+links+'</ol><p>순서: 이름 입력 → Local 27개 → Full 27개 → 비교 쌍 2개 → 최종 JSON 다운로드. 내려받은 JSON을 담당자에게 공유하세요.</p><p>문항당 한 명이 확인하는 1차 검수입니다. 서로 답을 상의하기 전에 각자 제출하고, 불확실한 항목은 이후 함께 조정합니다. 이미 대화나 모델 의견을 봤다면 시작 화면에 표시하세요.</p></html>')
    (OUT/'README.md').write_text('# 81개 후속 검수 배분\n\nA/B/C 각 27개, 비교 쌍 각 2개. 같은 시나리오는 한 명에게 배정했다. 개인별 HTML은 기존 검수 화면의 Local→Full 잠금, 자동 저장, JSON 이어하기와 CSV 내보내기를 재사용한다. 모든 개별 판정 뒤 비교 쌍을 판정하며, 최종 JSON의 `review_complete=true`를 확인한다.\n\n`team_review.zip`에는 개인별 HTML과 안내 화면만 있다. `id_map.json`, `entity_id_map.json`, `assignment_manifest.json`은 담당자용 대응표이므로 검수자에게 전달하지 않는다. CSV의 중립 인물 ID는 분석 전 entity_id_map으로 원래 ID에 대응시켜야 한다. JSON에는 노출 여부와 시간, 개인별 판단을 보존한다.\n\n이 배분은 문항당 한 명의 후속 확인이다. 세 명의 독립 일치도나 전체 600개의 사람 검수 완료로 처리하지 않는다. 결과를 받은 뒤 별도로 조정하며, 이 생성 작업은 문장·정답·검수 상태를 변경하지 않았다.\n')
    with zipfile.ZipFile(OUT/'team_review.zip','w',zipfile.ZIP_DEFLATED) as z:
        for name in ['index.html','reviewer_A.html','reviewer_B.html','reviewer_C.html']:z.write(OUT/name,name)
    for path,sha in protected.items():assert digest(ROOT/path)==sha
    print(json.dumps({a['reviewer']:{'items':a['item_count'],'scenarios':a['scenario_count'],'pairs':len(a['pair_map'])} for a in manifest['assignments']},ensure_ascii=False,indent=2))


if __name__ == '__main__':
    main()
