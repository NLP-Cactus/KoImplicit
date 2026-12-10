"""Resumable subscription-only generation and blind review for the frozen 600 plan."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import random
import re
import tempfile
import threading
import time

from koimplicit.benchmark import load_model_config
from koimplicit.providers import get_adapter
from koimplicit.scenarios import load_scenarios
from koimplicit.schema import DialogueRecord, LabelRecord, Turn, derive, load_dataset, write_jsonl
from koimplicit.validate import validate_samples
from koimplicit.variations import pair_manifest

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'datasets/expansion600_v1'
RUN = ROOT / 'results/runs/20261030_expansion600'
SCENARIOS = ROOT / 'datasets/scenarios/expansion600_v1.jsonl'
LOCK = threading.Lock()
GEN_PROMPT = '''아래는 대화를 작성하기 전에 확정한 한국어 생략 주어 연구의 시나리오 명세다. 명세의 상황으로 새 대화를 작성하라.
각 variants 항목을 모두 작성하라. 2~6턴, 마지막 턴이 목표, 목표 화자는 P2. 참가자의 ID는 JSON speaker_id 등에서만 사용하고 text에는 이름만 쓴다. 실제 발화에 나/너/이름/쟤가 주어로 있으면 생략 주어가 아니다. 목표는 주어가 생략된 단수 인간 행위/상태를 나타내는 서술어다.
모든 인물 ID는 명세의 participants에 있는 것만 쓴다. 등장하지 않는 다른 사람이 정답일 수 있는 친족 호칭이나 인물은 만들지 않는다. 등장인물의 이름에 맞는 조사와 호격을 쓴다.
형식적 턴 분할, 어색한 전환, 답이 되지 않는 질문/응답, 쟤를 억지로 지운 듯한 문장을 피하라. 자연스러운 한국어를 우선한다.
A와 C는 모든 변형의 목표 발화와 target_predicate가 완전히 동일해야 한다. B는 적어도 target_predicate가 동일해야 한다. D의 vocative와 adjacency는 목표 이전 대화가 동일하고 목표에서 청자를 부르는 호격만 달라야 한다. D의 ambiguous는 두 청자 해석이 동등하게 자연스러운 별도 대화다. ambiguous에서 청자와 정답을 억지로 확정하지 않는다.
anchor는 목표 이전 발화를 거꾸로 검사한다. 그 발화의 마지막 절의 주어(인간 경험자·대주어 포함)가 단수 인물로 확정되는 첫 발화다. 비인간/복수 주어는 건너뛰고, 인간 단수인데 정체가 불확실하면 null로 멈춘다. 단순한 마지막 이름이나 첫 화제가 아니다. anchor_turn은 1부터 시작하는 발화 번호다. 첫 발화는 1이며 0은 금지한다. anchor가 없으면 anchor_turn과 anchor_referent_id 모두 null. anchor_addressee_id는 목표 발화의 청자가 아니라 anchor 발화의 청자다. 2인 대화에서 anchor 화자가 P2이면 anchor_addressee_id는 P1, 화자가 P1이면 P2다.
각 항목은 다음 키를 갖는다: variant, turns:[{speaker_id,text}], target_predicate, anchor_turn, anchor_referent_id, anchor_addressee_id, distractor_id(null 또는 최근 비주어로 언급된 경쟁 개체), linguistic_cues:[구체적 언어단서], anchor_reason(마지막 절과 인물을 설명), rationale(정답과 청자 근거).
답은 설명이나 코드펜스 없이 JSON 객체 하나: {"items":[...]}.
'''
REVIEW_RULES = '''당신은 한국어 대화의 생략 주어 검수자다. 서로 무관한 문항을 각각 독립적으로 판단하라. 다른 문항의 내용이나 답을 단서로 사용하지 않는다. 작성자 정답이나 의도는 제공되지 않는다.
[[ ]] 안의 서술어의 생략 주어를 판단한다. 주변 이름이 여러 개라는 이유만으로 모호하다고 하지 않는다. 질문에 답하는 구조와 이어지는 중심 화제가 한 인물을 뚜렷이 가리키면 unambiguous다. 조력자·비교 대상의 상태도 가능하다고 상상하는 것만으로 중심 화제가 사라지지는 않는다. 실제로 둘 이상의 인물 해석이 비슷하게 자연스럽고 문맥으로 구분되지 않으면 ambiguous다. 판단 근거가 불안정하면 uncertain이다. 모호함을 숨기려고 한 명을 찍지 않는다.
어미, 높임, 어휘 단서도 정당한 근거다. 자연스러움은 명료함과 별개다. 모호해도 자연스러운 대화일 수 있다. 문항이 분명해도 질문/답이 안 이어지거나 쟤를 억지로 뺀 듯하면 부자연스럽다.
role이나 anchor를 판정하지 말라. E로 시작하는 후보 ID만 답하며 이름으로 답하지 않는다. unambiguous이면 referent_id는 후보 하나, ambiguous/uncertain이면 null이다. 명시적 주어가 실제로 있는 등 문항 형식에 문제가 있으면 notes에 지적하고 omitted_subject_valid=false로 표시한다.
출력은 JSON 객체 하나 {"judgments":[...]}이며 코드펜스나 추가 설명은 금지한다. 모든 문항을 각각 한 번만 답한다.
'''
LOCAL_RULES = '''지금은 Local 판정이다. 목표 발화 한 줄과 후보만 있다. 앞 대화를 상상하지 말라. 발화 자체의 언어 단서로 특정될 때만 unambiguous다. 모자란 문맥은 context_sufficient=false로 기록한다.
항목 키: review_id, ambiguity(unambiguous/ambiguous/uncertain), referent_id, context_sufficient(boolean), omitted_subject_valid(boolean), notes(근거 한 문장).
'''
FULL_RULES = '''지금은 Full 판정이다. 전체 대화의 마지막 발화가 목표다. 3인 대화의 청자는 호격/2인칭 또는 인접한 질문·제안에 응답하는 내용으로만 특정하라. 단지 직전 화자라고 청자로 찍지 말라. addressee_id는 특정되는 청자 후보 ID, 불확실하면 null. 2인 대화는 상대방이다.
항목 키: review_id, ambiguity(unambiguous/ambiguous/uncertain), referent_id, addressee_id, context_sufficient(boolean), omitted_subject_valid(boolean), naturalness_1to5(정수 1~5), notes(정답·청자·자연스러움 근거 한두 문장).
'''

def save(path, obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp = path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
    tmp.replace(path)

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def now():
    return dt.datetime.now().astimezone().isoformat()

def parse(raw):
    text = raw.strip()
    if text.startswith('```'):
        text = text.split('\n',1)[1].rsplit('```',1)[0].strip()
    obj = json.loads(text)
    assert isinstance(obj,dict), 'Expected one JSON object'
    return obj

def freeze_runtime():
    plan = json.loads((OUT/'plan.json').read_text())
    assert sha(SCENARIOS)==plan['scenario_sha256']
    for name,h in plan['protected_development_sha256'].items():
        assert sha(ROOT/'datasets/batch2_dev_v1'/name)==h
    config = {k:load_model_config(ROOT/'configs/models.json',v) for k,v in {'gpt':'codex_cli','sonnet':'claude_code_cli_sonnet'}.items()}
    protocol = {'generation_prompt':GEN_PROMPT,'review_rules':REVIEW_RULES,'local_rules':LOCAL_RULES,'full_rules':FULL_RULES,'models':config,'batch_size':10,'workers':4}
    path=OUT/'protocol.json'
    if path.exists():
        assert json.loads(path.read_text())==protocol, 'Frozen protocol changed'
    else:
        save(path,protocol)
    return plan,config

def call(key, model, prompt, check, configs, adapters):
    dest = RUN/'cache'/f'{key}.json'
    request = {'model_id':configs[model]['model_id'],'system':'요청된 JSON만 답하라. 파일을 읽거나 도구를 쓰거나 명령을 실행하지 않는다.',
        'user':prompt,'decoding':configs[model]['decoding'],'condition':key.split('_')[0]}
    digest=hashlib.sha256(json.dumps(request,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    if dest.exists():
        cached=json.loads(dest.read_text())
        assert cached['request_sha256']==digest
        check(cached['parsed'])
        return cached
    base_request=dict(request)
    for attempt in range(3):
        entry={'started_at':now(),'request':request,'request_sha256':digest,'attempt':attempt+1}
        entry['attempt_request_sha256']=hashlib.sha256(json.dumps(request,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        try:
            response=adapters[model].complete(request)
            entry['response']=response
            parsed=parse(response['raw_text'])
            check(parsed)
            entry['parsed']=parsed
            entry['completed_at']=now()
            save(dest,entry)
            return entry
        except Exception as exc:
            entry['error']=f'{type(exc).__name__}: {exc}'
            if attempt==2:
                raise RuntimeError(f'{key}: {entry["error"]}') from exc
            if key.startswith('generate_') and entry.get('response'):
                request={**base_request,'user':base_request['user']+'\n앞선 초안이 구조 검사에 실패했다. 아래 오류만 고치되 명세 전체를 지키는 완전한 JSON을 다시 작성하라.\n오류: '+entry['error']+'\n초안: '+entry['response']['raw_text']}
            time.sleep(2**(attempt+1))
        finally:
            log=RUN/'attempts'/f'{key}.jsonl'
            log.parent.mkdir(parents=True,exist_ok=True)
            with log.open('a') as f:
                f.write(json.dumps(entry,ensure_ascii=False)+'\n')

def records(sc, assignment, parsed, metadata):
    specs={s['variant']:s for s in assignment['variants']}
    items=parsed['items']
    assert len(items)==len(specs) and {r['variant'] for r in items}==set(specs), 'Variant count/IDs'
    result=[]
    targets={}
    for row in items:
        spec=specs[row['variant']]
        turns=[Turn(turn_index=i+1,**t) for i,t in enumerate(row['turns'])]
        assert turns[-1].speaker_id=='P2', 'Target speaker must be P2'
        assert all(a.speaker_id!=b.speaker_id for a,b in zip(turns,turns[1:])), 'Consecutive same-speaker turns'
        if assignment['group']=='D':
            assert {t.speaker_id for t in turns}=={'P1','P2','P3'}, 'All three participants must speak'
        sid=f'{sc.scenario_id}-{row["variant"]}'
        pairs=[f'{sc.scenario_id}:{s["pair_with"]}~{s["variant"]}' for s in specs.values() if s['pair_with'] and row['variant'] in (s['pair_with'],s['variant'])]
        rec=DialogueRecord(sample_id=sid,dataset=sc.dataset,scenario_id=sc.scenario_id,family_id=sc.scenario_id,
            variant=row['variant'],pair_ids=pairs,participants=sc.participants,dialogue=turns,speaker_id='P2',
            target_turn=len(turns),target_predicate=row['target_predicate'],creation_method='llm_authored',
            generation_metadata=metadata,version='expansion600_v1')
        lab=LabelRecord(sample_id=sid,gold_referent_id=spec['gold'],
            addressee_id=None if row['variant']=='ambiguous' else 'P1',
            anchor_turn=row.get('anchor_turn'),anchor_referent_id=row.get('anchor_referent_id'),anchor_addressee_id=row.get('anchor_addressee_id'),
            distractor_id=row.get('distractor_id'),linguistic_cues=row.get('linguistic_cues',[]),
            ambiguity_status='ambiguous' if spec['gold'] is None else 'unreviewed',annotation_status='candidate',
            manipulated_variables=spec['manipulated_variables'],
            expected_gold_change=None if not spec['pair_with'] else spec['gold']!=specs[spec['pair_with']]['gold'],
            author_rationale=row['rationale'],validation_metadata={'human_verified':False,'review_completed':False,
                'gold_source':'frozen_scenario_intent','anchor_reason':row['anchor_reason'],'anchor_independently_validated':False,
                'intentional_ambiguity_control':spec['gold'] is None})
        ids={p.entity_id for p in sc.participants}
        assert lab.anchor_referent_id is None or lab.anchor_referent_id in ids, 'anchor_referent_id must be a participant ID or null'
        if lab.anchor_turn is not None:
            assert lab.anchor_turn < rec.target_turn, 'anchor_turn must be before the target turn, using 1-based turn numbers'
            assert lab.anchor_addressee_id is None or lab.anchor_addressee_id != turns[lab.anchor_turn-1].speaker_id, 'anchor_addressee_id cannot equal anchor speaker; 2-person dialogue recipient is the OTHER participant'
        assert lab.distractor_id is None or lab.distractor_id in ids and lab.distractor_id != spec['gold'], f'{row["variant"]}: distractor_id must be null or a participant OTHER THAN the gold person {spec["gold"]}'
        derived=derive(rec,lab)
        if assignment['group'] in ('A','B') and 'distractor' in row['variant']:
            assert derived.distractor_present, 'distractor variant must name the declared distractor AFTER the final explicit mention of the gold person (as helper/object, keeping the main topic)'
        if assignment['group']=='C':
            assert derived.referent_changed==row['variant'].startswith('shift_'), 'C anchor entity does not match keep(T1)/shift(T2)'
            assert derived.speaker_changed==(not row['variant'].endswith('_same')), 'C anchor speaker does not match same(P2)/other(P1)'
        result.append((rec,lab))
        targets[row['variant']]=rec
    group=assignment['group']
    if group in ('A','C'):
        assert len({r.target().text for r in targets.values()})==1, 'A/C target utterance must be identical'
    if group in ('A','B','C'):
        assert len({r.target_predicate for r in targets.values()})==1, 'Target predicate must be identical'
    if group=='D':
        a,b=targets['vocative'],targets['adjacency']
        assert a.dialogue[:-1]==b.dialogue[:-1], 'D paired preceding context must be identical'
        assert a.target_predicate==b.target_predicate
        assert a.target().text.endswith(b.target().text), 'D vocative must only prepend a vocative'
    return result

def generate_one(sc, assignment, configs, adapters):
    prompt=GEN_PROMPT+'\n'+json.dumps({'scenario':sc.model_dump(mode='json'),'variants':assignment['variants']},ensure_ascii=False)
    meta={'model':configs[assignment['model']]['model_id'],'provider':configs[assignment['model']]['provider'],'prompt_version':'expansion600_generation_v2','created':now()}
    return call('generate_'+sc.scenario_id,assignment['model'],prompt,lambda p:records(sc,assignment,p,meta),configs,adapters)

def parallel(jobs, worker):
    errors=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures={pool.submit(worker,j):j for j in jobs}
        for i,future in enumerate(as_completed(futures),1):
            try:
                future.result()
            except Exception as exc:
                errors.append(str(exc))
                print('ERROR',exc,flush=True)
            if i%5==0 or i==len(jobs):
                print(f'{now()} completed {i}/{len(jobs)}, failures {len(errors)}',flush=True)
    if errors:
        raise RuntimeError('\n'.join(errors))

def assemble(plan, configs):
    if (RUN/'review_complete.json').exists():
        completed=json.loads((RUN/'review_complete.json').read_text())
        assert completed['dialogues_sha256']==sha(OUT/'dialogues.jsonl'), 'Reviewed dialogues changed'
        print('Reviewed dataset already assembled; preserving its labels.',flush=True)
        return
    dialogues,labels=[],[]
    for sc in load_scenarios(SCENARIOS):
        path=RUN/'cache'/f'generate_{sc.scenario_id}.json'
        assert path.exists(),f'Missing {sc.scenario_id}'
        cached=json.loads(path.read_text())
        a=plan['assignments'][sc.scenario_id]
        meta={'model':configs[a['model']]['model_id'],'provider':configs[a['model']]['provider'],
            'prompt_version':'expansion600_generation_v2','created':cached['completed_at'],
            'request_sha256':cached['request_sha256'],'transport':'subscription_cli','response_model':cached['response'].get('model')}
        for rec,lab in records(sc,a,cached['parsed'],meta):
            dialogues.append(rec.model_dump(mode='json')); labels.append(lab.model_dump(mode='json'))
    assert len(dialogues)==600
    write_jsonl(dialogues,OUT/'dialogues.jsonl'); write_jsonl(labels,OUT/'labels.jsonl')
    write_jsonl(labels,RUN/'author_labels.jsonl')
    samples=load_dataset(OUT)
    validation=validate_samples(samples,load_scenarios(SCENARIOS),ROOT/'prompts/mcq_v1.json')
    save(OUT/'validation_report.json',validation); save(OUT/'pairs.json',pair_manifest(samples))
    assert validation['n_errors']==0,validation
    print(f'Assembled 600. Errors {validation["n_errors"]}, warnings {validation["n_warnings"]}',flush=True)

def review_inputs(plan):
    path=RUN/'review_inputs.json'
    if path.exists():
        data=json.loads(path.read_text())
        assert data['dialogues_sha256']==sha(OUT/'dialogues.jsonl')
        return data
    samples=load_dataset(OUT)
    rng=random.Random(plan['seed'])
    rng.shuffle(samples)
    batches=[]
    mapping={}
    for index,s in enumerate(samples,1):
        rid=f'R{index:04d}'
        people=list(s.record.participants); rng.shuffle(people)
        idmap={p.entity_id:f'E{i+1}' for i,p in enumerate(people)}
        name={p.entity_id:p.name for p in people}
        lines=[]
        for t in s.record.dialogue:
            text=t.text
            if t.turn_index==s.record.target_turn:
                b,e=s.record.target_predicate_span
                text=text[:b]+'[['+text[b:e]+']]'+text[e:]
            lines.append(name[t.speaker_id]+': '+text)
        entry={'review_id':rid,'candidates':[{'id':idmap[p.entity_id],'name':p.name} for p in people],
            'full':'\n'.join(lines),'local':lines[-1]}
        # Never place two variants of one scenario in the same review request.
        batch=next((b for b in batches if len(b)<10 and all(mapping[r['review_id']]['scenario_id']!=s.record.scenario_id for r in b)),None)
        if batch is None:
            batch=[];batches.append(batch)
        batch.append(entry)
        mapping[rid]={'sample_id':s.sample_id,'scenario_id':s.record.scenario_id,'id_map':{v:k for k,v in idmap.items()}}
    data={'dialogues_sha256':sha(OUT/'dialogues.jsonl'),'batches':batches,'mapping':mapping,'created_at':now()}
    save(path,data)
    return data

def prepare_review():
    """Canonicalize target-surface cue tags; preserve every free-form author note."""
    assert not (RUN/'review_inputs.json').exists(), 'Do not change label preparation after blind review begins'
    samples=load_dataset(OUT)
    backup=RUN/'generated_labels_before_cue_tags.jsonl'
    if not backup.exists():
        backup.write_bytes((OUT/'labels.jsonl').read_bytes())
    for s in samples:
        text=s.record.target().text
        tags=[]
        patterns={'target_hearsay_marker':r'(?:대[.!?]?$|다더|더래|다고 해)',
                  'target_evaluative_ending':r'(?:네[.!?]?$|네요[.!?]?$|구나[.!?]?$|군요[.!?]?$)',
                  'target_request_marker':r'(?:주세요|해 줘|해줘|하지 마|하지마|줄래)',
                  'target_honorific_marker':r'(?:세요|셨|셔요|십니다|시겠)',
                  'target_intention_marker':r'(?:할게|갈게|올게|볼게|줄게|둘게|쓸게)(?:요)?[.!]?$'}
        for tag,pattern in patterns.items():
            if re.search(pattern,text):tags.append(tag)
        if '?' in text:tags.append('target_question_mark')
        if any(re.match(re.escape(p.name)+r'(?:아|야|\s*씨)[,\s]',text) for p in s.record.participants):
            tags.append('target_vocative')
        if s.record.scenario_id.startswith('XC'):tags.append('designed_semantic_role_constraint')
        metadata=s.label.validation_metadata
        metadata.setdefault('author_linguistic_cue_notes',s.label.linguistic_cues)
        metadata['cue_tagging']={'version':'target_surface_v1','scope':'Conservative surface tags on target utterance only, plus declared C semantic constraint; not exhaustive semantic annotation. All context cue notes retained separately.'}
        s.label.linguistic_cues=sorted(tags)
    write_jsonl((s.label.model_dump(mode='json') for s in samples),OUT/'labels.jsonl')
    write_jsonl((s.label.model_dump(mode='json') for s in samples),RUN/'author_labels.jsonl')
    save(OUT/'pairs.json',pair_manifest(samples))
    save(RUN/'cue_preparation.json',{'completed_at':now(),'version':'target_surface_v1','before_labels_sha256':sha(backup),'after_labels_sha256':sha(OUT/'labels.jsonl'),'gold_changed':False,'dialogues_changed':False})
    print('Prepared stable cue tags; free-form notes and original labels preserved.')

def review_one(job, data, configs, adapters):
    model,condition,index=job
    batch=data['batches'][index]
    public=[{'review_id':r['review_id'],'candidates':r['candidates'],'dialogue':r[condition]} for r in batch]
    prompt=REVIEW_RULES+(LOCAL_RULES if condition=='local' else FULL_RULES)+'\n'+json.dumps(public,ensure_ascii=False)
    # Metadata remains in a private map, never in model input.
    assert not any(v['sample_id'] in prompt for v in data['mapping'].values())
    def check(obj):
        judgments=obj['judgments']
        rows={r['review_id']:r for r in batch}
        assert len(judgments)==len(rows) and {j['review_id'] for j in judgments}==set(rows), 'Missing/duplicate review IDs'
        for j in judgments:
            ids={p['id'] for p in rows[j['review_id']]['candidates']}
            assert j['ambiguity'] in ('unambiguous','ambiguous','uncertain')
            assert j.get('referent_id') in ids if j['ambiguity']=='unambiguous' else j.get('referent_id') is None
            assert type(j['context_sufficient']) is bool and type(j['omitted_subject_valid']) is bool
            assert isinstance(j['notes'],str)
            if condition=='full':
                assert type(j['naturalness_1to5']) is int and 1<=j['naturalness_1to5']<=5
                assert j.get('addressee_id') is None or j['addressee_id'] in ids
    return call(f'review_{condition}_{model}_{index:03d}',model,prompt,check,configs,adapters)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('stage',choices=['generate','assemble','prepare','review']);ap.add_argument('--limit',type=int)
    args=ap.parse_args();plan,configs=freeze_runtime()
    RUN.mkdir(parents=True,exist_ok=True)
    if args.stage=='assemble':
        assemble(plan,configs);return
    if args.stage=='prepare':
        prepare_review();return
    for key in ['OPENAI_API_KEY','CODEX_API_KEY','ANTHROPIC_API_KEY','ANTHROPIC_AUTH_TOKEN','ANTHROPIC_BASE_URL','OPENAI_BASE_URL','CLAUDE_CODE_USE_BEDROCK','CLAUDE_CODE_USE_VERTEX','CLAUDE_CODE_USE_FOUNDRY']:
        os.environ.pop(key,None)
    with tempfile.TemporaryDirectory(prefix='koimplicit-600-') as neutral:
        os.chdir(neutral)
        adapters={k:get_adapter(v['provider'],**v.get('adapter_options',{})) for k,v in configs.items()}
        if args.stage=='generate':
            jobs=load_scenarios(SCENARIOS)
            if args.limit:jobs=jobs[:args.limit]
            parallel(jobs,lambda sc:generate_one(sc,plan['assignments'][sc.scenario_id],configs,adapters))
            if not args.limit:assemble(plan,configs)
        else:
            data=review_inputs(plan)
            for condition in ['local','full']:
                jobs=[(m,condition,i) for i in range(len(data['batches'])) for m in configs]
                if args.limit:jobs=jobs[:args.limit]
                parallel(jobs,lambda job:review_one(job,data,configs,adapters))
                if args.limit:break
            if not args.limit:save(RUN/'review_complete.json',{'completed_at':now(),'samples':600,'judgments':2400,'dialogues_sha256':data['dialogues_sha256']})

if __name__=='__main__':
    main()
