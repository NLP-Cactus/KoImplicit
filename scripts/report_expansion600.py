"""Summarize model review without relabeling or selecting by benchmark performance."""
from collections import Counter
import csv
from difflib import SequenceMatcher
import html
import json
from pathlib import Path

from koimplicit.payload import build_payload
from koimplicit.schema import load_dataset, write_jsonl
from koimplicit.validate import check_payload, validate_samples
from koimplicit.scenarios import load_scenarios
from koimplicit.variations import pair_manifest
from run_expansion600 import ROOT, OUT, RUN, SCENARIOS, freeze_runtime, save, sha


def normalize(s):
    text='\n'.join(t.speaker_id+':'+t.text for t in s.record.dialogue)
    for p in sorted(s.record.participants,key=lambda p:-len(p.name)):
        text=text.replace(p.name,p.entity_id)
    return text


def main():
    plan,configs=freeze_runtime()
    data=json.loads((RUN/'review_inputs.json').read_text())
    assert json.loads((RUN/'review_complete.json').read_text())['dialogues_sha256']==sha(OUT/'dialogues.jsonl')
    samples=load_dataset(OUT)
    assert all(s.label.annotation_status=='candidate' and not s.label.validation_metadata.get('human_verified') for s in samples), 'Preserve later human adjudication; do not overwrite it with this model-review report'
    byid={s.sample_id:s for s in samples}
    mapping=data['mapping']
    votes={s.sample_id:{} for s in samples}
    for condition in ['local','full']:
        for model in configs:
            for i in range(len(data['batches'])):
                cached=json.loads((RUN/'cache'/f'review_{condition}_{model}_{i:03d}.json').read_text())
                for j in cached['parsed']['judgments']:
                    m=mapping[j['review_id']]
                    v={**j,'referent_id':m['id_map'].get(j.get('referent_id')), 'addressee_id':m['id_map'].get(j.get('addressee_id'))}
                    key=f'{model}_{condition}'
                    assert key not in votes[m['sample_id']]
                    votes[m['sample_id']][key]=v
    assert all(len(v)==4 for v in votes.values())
    records=[]
    pair_report=pair_manifest(samples)
    pairs=pair_report['pairs'] if isinstance(pair_report,dict) else pair_report
    compound=Counter()
    for p in pairs:
        if not p['is_single_variable_pair']:
            # Exact pair classification is retained in pairs.json; this list is a separate design audit.
            if p.get('unclaimed_differences') or not p.get('structural_conditions_met'):
                compound[p['a']]+=1;compound[p['b']]+=1
    for s in samples:
        v=votes[s.sample_id];full=[v[f'{m}_full'] for m in configs]
        flags=[]
        gold=s.label.gold_referent_id
        if gold is None:
            if any(j['ambiguity']!='ambiguous' for j in full):flags.append('모호성 대조군 판정 확인')
        else:
            if any(j['ambiguity']!='unambiguous' for j in full):flags.append('명료성 판정 확인')
            if any(j['referent_id']!=gold for j in full):flags.append('작성 의도와 지시 대상 불일치')
            if any(not j['context_sufficient'] for j in full):flags.append('문맥 충분성 확인')
        if any(j['naturalness_1to5']<4 for j in full):flags.append('자연스러움 확인')
        if any(not j['omitted_subject_valid'] for j in full):flags.append('주어 생략 여부 확인')
        if any(j['addressee_id']!=s.label.addressee_id for j in full):flags.append('청자 판정 확인')
        semantic_pass=not flags
        if s.record.scenario_id.startswith('XC'):
            expected_same=s.record.variant.endswith('_same')
            expected_shift=s.record.variant.startswith('shift_')
            if s.derived.speaker_changed is None or s.derived.speaker_changed==expected_same or s.derived.referent_changed!=expected_shift:
                flags.append('C 설계 셀 확인')
        if s.record.scenario_id.startswith(('XA','XB')) and 'distractor' in s.record.variant and not s.derived.distractor_present:
            flags.append('경쟁 개체 조작 확인')
        if compound[s.sample_id]:flags.append('복합 변형: pair 설계 확인')
        name={p.entity_id:p.name for p in s.record.participants}
        records.append({'sample_id':s.sample_id,'scenario_id':s.record.scenario_id,'dataset':s.record.dataset,
            'variant':s.record.variant,'gold':gold,'gold_name':name.get(gold),'addressee_name':name.get(s.label.addressee_id),
            'role':s.derived.gold_referent_role,'flags':flags,'review_pass':not flags,'semantic_review_pass':semantic_pass,
            'dialogue':'\n'.join(name[t.speaker_id]+': '+t.text for t in s.record.dialogue),
            'target_predicate':s.record.target_predicate,'author_rationale':s.label.author_rationale,
            'anchor_reason':s.label.validation_metadata['anchor_reason'],'votes':v,'names':name,
            'generation_model':s.record.generation_metadata.model})
        s.label.validation_metadata.update({'human_verified':False,'review_completed':True,
            'review_method':'two subscription models, blind unrelated-item batches, Local before Full',
            'review_models':{k:v['model_id'] for k,v in configs.items()},'model_review_votes':v,
            'model_review_pass':semantic_pass,'all_checks_pass':not flags,'followup_flags':flags,'review_run':str(RUN.relative_to(ROOT)),
            'model_context_need': 'local_resolvable' if all(v[f'{m}_local']['referent_id']==gold and v[f'{m}_local']['ambiguity']=='unambiguous' for m in configs) else 'not_unanimously_local_resolvable',
            'gold_unchanged_after_review':True})
        # No accepted status: semantic/design exceptions still need adjudication; no human consensus invented.
    write_jsonl((s.label.model_dump(mode='json') for s in samples),OUT/'labels.jsonl')
    texts={s.sample_id:normalize(s) for s in samples}
    exact=[];near=[]
    prior=load_dataset(ROOT/'datasets/batch2_dev_v1')
    compare=samples+prior
    normalized={s.sample_id:normalize(s) for s in compare}
    # Cross-scenario checks only; within-scenario overlap is the experimental manipulation.
    for i,a in enumerate(samples):
        for b in compare[i+1:]:
            if a.record.scenario_id==b.record.scenario_id:continue
            x,y=normalized[a.sample_id],normalized[b.sample_id]
            if x==y:exact.append([a.sample_id,b.sample_id])
            elif abs(len(x)-len(y))<max(len(x),len(y))*.15:
                score=SequenceMatcher(None,x,y).ratio()
                if score>=.88:near.append({'a':a.sample_id,'b':b.sample_id,'similarity':round(score,3)})
    assert not exact,exact
    save(OUT/'duplication_audit.json',{'method':'speaker IDs + name-normalized dialogue; cross-scenario only; SequenceMatcher >= 0.88; not a semantic originality proof','exact':exact,'near':near,'development_samples_compared':99})
    similar_ids={pair[k] for pair in near for k in ['a','b']}
    for r in records:
        if r['sample_id'] in similar_ids:
            r['flags'].append('다른 시나리오와 문장 유사도 확인')
            r['review_pass']=False
            byid[r['sample_id']].label.validation_metadata.update({'all_checks_pass':False,'followup_flags':r['flags']})
    if similar_ids:
        write_jsonl((s.label.model_dump(mode='json') for s in samples),OUT/'labels.jsonl')
    validation=validate_samples(samples,load_scenarios(SCENARIOS),ROOT/'prompts/mcq_v1.json')
    save(OUT/'validation_report.json',validation);save(OUT/'pairs.json',pair_report)
    items,gold,skipped=build_payload(samples,seed=plan['seed'],include_unreviewed=True)
    leak=check_payload(items,gold,configs['gpt'],ROOT/'prompts/mcq_v1.json',ROOT/'prompts/qa_v1.json')
    assert not leak,leak
    assert len(items)==570 and len(skipped)==30
    assert validation['n_errors']==0
    write_jsonl(items,ROOT/'data/processed/expansion600_v1/items.jsonl');write_jsonl(gold,ROOT/'data/processed/expansion600_v1/gold.jsonl')
    write_jsonl(({'sample_id':s.sample_id,'votes':votes[s.sample_id]} for s in samples),RUN/'review_votes.jsonl')
    attempts=[(p.stem,json.loads(line)) for p in (RUN/'attempts').glob('*.jsonl') for line in p.read_text().splitlines()]
    call_counts={stage:{'attempts':sum(key.startswith(stage+'_') for key,a in attempts),
        'model_responses':sum(key.startswith(stage+'_') and 'response' in a for key,a in attempts),
        'failed_attempts':sum(key.startswith(stage+'_') and 'error' in a for key,a in attempts)} for stage in ['generate','review']}
    summary={'n_samples':600,'n_scenarios':240,'n_controlled':480,'n_naturalistic':120,'n_intentional_ambiguous':30,
        'model_review_pass':sum(r['semantic_review_pass'] for r in records),'all_checks_pass':sum(r['review_pass'] for r in records),'followup_count':sum(not r['review_pass'] for r in records),
        'semantic_review_pass':sum(r['semantic_review_pass'] for r in records),
        'flag_counts':dict(Counter(f for r in records for f in r['flags'])),
        'generation_models':dict(Counter(r['generation_model'] for r in records)),
        'roles':dict(Counter(r['role'] or 'ambiguous' for r in records)),
        'n_model_judgments':2400,'n_review_batches':len(data['batches'])*4,'human_verified':False,'official_benchmark_run':False,
        'calls_excluding_preflight':call_counts,
        'validation_errors':validation['n_errors'],'validation_warnings':validation['n_warnings'],'payload_leak_issues':len(leak),
        'cross_scenario_exact_duplicates':len(exact),'cross_scenario_near_duplicate_pairs':len(near),
        'dataset_hashes':{n:sha(OUT/n) for n in ['dialogues.jsonl','labels.jsonl']},
        'notes':['All 600 retained; author gold unchanged. Candidate status remains.','Review models overlap generation models; agreement is not independent human validation.','All Local complete before Full; unrelated items batched by 10, same scenario variants never in the same request.','570 is intended clear count, not an accepted/evaluable count. Ambiguous controls excluded from forced-choice payload.','Pairs are structural diagnostics, not human-certified minimal pairs.','No benchmark performance was used for selection.']}
    save(OUT/'review_summary.json',summary)
    report={'summary':summary,'items':records}
    dest=ROOT/'results/analysis/expansion600_review'
    save(dest.with_suffix('.json'),report)
    with dest.with_suffix('.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=['sample_id','scenario_id','role','gold_name','review_pass','flags','dialogue'])
        writer.writeheader();writer.writerows({k:('; '.join(r[k]) if k=='flags' else r[k]) for k in writer.fieldnames} for r in records)
    render(dest.with_suffix('.html'),report)
    print(json.dumps(summary,ensure_ascii=False,indent=2))


def render(path,report):
    payload=json.dumps(report,ensure_ascii=False).replace('<','\\u003c')
    template=r'''<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>KoImplicit 신규 600개 검수</title>
<style>body{font:16px/1.65 system-ui,sans-serif;max-width:1120px;margin:auto;padding:24px;color:#172b38;background:#f4f6f8}h1{font-size:28px}header,article{background:white;border:1px solid #dce2e6;border-radius:12px;padding:22px;margin:18px 0}button,input,select{font:inherit;padding:8px;margin:4px;max-width:100%;box-sizing:border-box}button{cursor:pointer}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit;background:#f2f6fa;padding:14px}.flag{color:#943a1a}summary{cursor:pointer}small{color:#576979}#count{font-weight:bold}table{border-collapse:collapse;width:100%}td,th{border:1px solid #ddd;padding:8px;text-align:left;overflow-wrap:anywhere}.table{overflow:auto}</style>
<header><h1>신규 600개 문항 검수 결과</h1><p id="intro"></p><p>모든 문항은 후보 상태입니다. 모델 판정은 사람 검수나 팀 합의가 아닙니다. 불일치 문항도 삭제하거나 정답을 바꾸지 않았습니다. 기존 99개와 별도이며, 본 평가를 실행하지 않았습니다.</p><p>의도적 모호성 대조군 30개는 정답이 비어 있습니다. 작성자 정보가 보이는 이 페이지는 조정용이며, 독립 블라인드 검수 화면이 아닙니다.</p>
<select id="filter" aria-label="문항 필터"><option value="flag">확인 필요한 문항</option><option value="all">전체 600개</option><option value="pass">모델 검수와 설계 점검 통과</option><option value="ambiguous">모호성 대조군</option></select><input id="q" placeholder="ID / 문장 검색" aria-label="검색"><button id="download">전체 결과 JSON 저장</button><button id="csv">현재 목록 CSV 저장</button><p id="count"></p></header><main id="items"></main>
<script id="data" type="application/json">__DATA__</script><script>
const data=JSON.parse(document.getElementById('data').textContent),$=id=>document.getElementById(id),esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
$('intro').textContent=`240개 시나리오 / 통제 480개 + 상황 대화 120개. 점검 통과 ${data.summary.all_checks_pass}개, 확인 필요 ${data.summary.followup_count}개. 두 모델 Local·Full 판정 총 2,400건.`;
let visible=[];function render(){const f=$('filter').value,q=$('q').value.toLowerCase();visible=data.items.filter(r=>(f==='all'||f==='flag'&&!r.review_pass||f==='pass'&&r.review_pass||f==='ambiguous'&&r.gold===null)&&(!q||(r.sample_id+' '+r.dialogue+' '+r.flags.join(' ')).toLowerCase().includes(q)));$('count').textContent=visible.length+'개 표시';$('items').innerHTML=visible.map(r=>`<article><h2>${esc(r.sample_id)}</h2><p class="flag">${esc(r.flags.join(' / ')||'모델 판정 및 자동 설계 점검 통과')}</p><pre>${esc(r.dialogue)}</pre><p>목표 서술어: <b>${esc(r.target_predicate)}</b> / 작성 의도: ${esc(r.gold_name||'모호함')} / 청자: ${esc(r.addressee_name||'미확정')}</p><details><summary>모델 판정과 작성 근거</summary><p>${esc(r.author_rationale)}</p><p>Anchor: ${esc(r.anchor_reason)}</p><div class="table"><table><tr><th>모델·조건</th><th>판정</th><th>자연스러움</th><th>근거</th></tr>${Object.entries(r.votes).map(([k,v])=>`<tr><td>${esc(k)}</td><td>${esc(v.ambiguity)} / ${esc(r.names[v.referent_id]||'미확정')}</td><td>${esc(v.naturalness_1to5||'—')}</td><td>${esc(v.notes)}</td></tr>`).join('')}</table></div><small>생성 모델: ${esc(r.generation_model)}</small></details></article>`).join('')}
function download(text,name,type){const u=URL.createObjectURL(new Blob([text],{type})),a=document.createElement('a');a.href=u;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(u),1000)}
$('filter').onchange=render;$('q').oninput=render;$('download').onclick=()=>download(JSON.stringify(data,null,2),'expansion600_review.json','application/json');$('csv').onclick=()=>{let cols=['sample_id','gold_name','review_pass','flags','dialogue'];let rows=[cols,...visible.map(r=>cols.map(k=>Array.isArray(r[k])?r[k].join('; '):r[k]))];download('\ufeff'+rows.map(row=>row.map(x=>'"'+String(x??'').replaceAll('"','""')+'"').join(',')).join('\r\n'),'expansion600_selected.csv','text/csv;charset=utf-8')};render();</script></html>'''
    path.write_text(template.replace('__DATA__',payload))


if __name__=='__main__':
    main()
