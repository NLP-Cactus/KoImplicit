"""Evidence-led revision of flagged families; immutable v1 and blind v2 re-review."""
import argparse
from collections import Counter
import csv
from difflib import SequenceMatcher
import hashlib
import json
import os
from pathlib import Path
import random
import tempfile

import run_expansion600 as core
import report_expansion600 as previous_report
from koimplicit.benchmark import load_model_config
from koimplicit.providers import get_adapter
from koimplicit.schema import load_dataset, write_jsonl, build_sample
from koimplicit.scenarios import load_scenarios, save_scenarios
from koimplicit.validate import validate_samples, check_payload
from koimplicit.variations import pair_manifest
from koimplicit.payload import build_payload

ROOT=core.ROOT
SOURCE=ROOT/'datasets/expansion600_v1'
OUT=ROOT/'datasets/expansion600_v2'
RUN=ROOT/'results/runs/20261031_expansion600_polish'
SCENARIOS=ROOT/'datasets/scenarios/expansion600_v2.jsonl'
PREVIOUS=ROOT/'results/analysis/expansion600_review.json'
POLISH_RULES='''한국어 생략 주어 연구의 초안을 교정한다. 아래 사전 명세와 원문, 검수 의견을 읽고 근거가 명백한 문제만 고쳐라.
검수 모델은 틀릴 수 있다. 설명에서는 올바른 이름을 말하면서 답 ID를 다르게 적기도 했다. 정답 ID를 맞추기 위해 자연스러운 원문을 억지로 고치지 마라. 원문이 타당하면 action=keep으로 그대로 반환하고 이유를 설명한다.
gold, 참여자, 목표 화자 P2, 청자(모호성 대조군은 null, 나머지는 P1), 모호성 대조군 여부, 실험 조작 의도는 바꾸지 않는다. 검수자의 선택으로 gold를 덮어쓰지 않는다. 수정으로도 해결하기 어려운 의미 문제는 unresolved에 구체적으로 남겨라.
의미상 명확하지만 어색하면 최소한으로 고친다. '내가 한 건가? 기억이 안 나' 같은 억지 확인 질문은 상황에 맞는 자연스러운 피드백 요청으로 바꾼다. 목표 절에 나/너/내가/쟤/이름을 넣어서 정답을 명시하지 않는다. 자연스럽게 생략되어야 한다. 여러 사람이 공동으로 할 일은 단수 인물이 맡는 근거를 앞 문맥에서 세운다.
검수 통과한 짝 문항은 원칙적으로 보존한다. 다만 목표 문장 동일성, 같은 턴 수 등 비교 쌍을 바로잡는 데 필요하면 함께 수정하고 각 이유를 적는다. 같은 시나리오에서 어휘와 상황을 불필요하게 달리하지 않는다.
A: 네 변형의 턴 수, 화자 순서, 목표 문장을 같게 한다. distractor는 마지막 정답 이름 뒤에 도구를 빌려준 사람 같은 비주어로 넣고 행위 주체는 유지한다. '부탁해서'는 경쟁 인물이 실제 행위를 대신한 것으로 읽힐 수 있으므로 피한다. 기본형에 긴 도입을 더하거나 distractor형만 턴을 늘리지 않는다.
B: 네 변형의 턴 수와 목표 서술어를 같게 한다. 가능하면 목표 문장도 같게 한다. speaker/addressee/third는 인물 역할에 맞는 대화 상황으로 구별한다. third_distractor는 third의 행위 주체를 유지한 채 조력자 이름만 추가한다. 화자가 상대에게 자기 행동을 어색하게 설명하는 응답은 만들지 않는다.
C: 재설계가 필요하면 네 변형을 모두 4턴으로 맞춘다. 화자 순서는 P1,P2,P1,P2이고 같은 목표 문장을 사용한다. keep_other/shift_other의 anchor는 P1, keep_same/shift_same의 anchor는 P2다. keep는 T1, shift는 T2가 anchor이고 네 변형의 gold는 모두 T1이다. 마지막 절 인간 주어 규칙을 지켜 실제 anchor가 맞아야 한다.
C의 shift에서 T2의 무관한 일을 말한 뒤 갑자기 T1로 답하지 않는다. T2의 준비나 도움이 T1의 목표 행동에 이어지는 인과 관계를 세우고, 그 행동을 맡은 사람은 T1임을 앞에서 정한다. 같은 화자 조건의 중간 발화는 자연스러운 시간/장소/사물 확인일 수 있지만 사람 경험자나 생략된 사람 주어가 있으면 그것이 anchor가 된다는 점에 주의한다.
경쟁 개체 조작이 없는 변형에서 distractor_id를 단순히 'gold와 다른 사람'이나 'anchor'라는 이유로 기입하지 마라. C에는 이 변수를 조작하지 않으므로 null로 둔다. 조작하지 않은 다른 변수는 유지한다.
D: vocative/adjacency의 선행 문맥은 동일하게, 목표는 호격 유무만 다르게 한다. 호격 없는 버전도 실제 질문/제안에 대한 응답으로 청자가 확실해야 한다. third_in_3p는 두 사람 사이에 다른 참여자의 일을 묻고 답하는 자연스러운 구문으로 만든다.
D ambiguous는 단수 생략 주어와 청자가 두 참여자 중 누구인지 문맥만으로 확정되지 않는 자연스러운 대화다. 단지 마지막 발화자에게 답하는 구조로 한 명이 확실해지지 않게 한다. '너희 둘 다/둘이 같이' 같은 복수 주어로 바꾸거나 모호함을 설명하는 메타 문장을 넣지 않는다. 모호하다고 부자연스러워야 하는 것은 아니다. 이미 타당하면 보존한다.
새 문장을 쓰기 전에 제공된 scenario의 설계 의도를 확인한다. 원문은 독립 창작이며 외부 자료를 읽거나 인용하지 않는다. 기존 지시 중 출력 형식은 아래를 따른다.
모든 원래 변형을 포함한 JSON 객체 하나만 출력한다: {"items":[각 변형],"family_notes":"교정 근거","unresolved":["남은 문제 또는 빈 목록"]}.
각 변형 키: variant, action(keep/edit), change_reason, turns:[{speaker_id,text}], target_predicate, anchor_turn(1부터), anchor_referent_id, anchor_addressee_id, distractor_id, linguistic_cues:[근거], anchor_reason, rationale.
keep이면 turns와 target_predicate를 정확히 보존한다. 메타데이터 오류만 바로잡는 것도 가능하며 change_reason에 구분한다. edit이면 개선한 문장 전체를 적는다. 각 턴 1~2문장, 2~6턴. 목표는 마지막 턴이며 서술어 문자열이 그 안에 정확히 한 번 있어야 한다. anchor의 청자는 anchor 화자 자신이 아니다.
'''
NAME_GUARD='''추가 출력 규칙: referent_name과 addressee_name을 각각 답 ID에 대응하는 후보 이름으로 함께 적는다. ID가 null이면 이름도 null이다. Local은 addressee_name을 쓰지 않아도 된다. 한 문항의 후보 ID를 다른 문항에 쓰지 마라. 각 문항의 이름과 ID 대응을 마지막에 확인하라. 이는 출력 형식 검사이며 정답은 제공되지 않는다.
'''
ANCHOR_AUDIT='''지금은 C 초안의 작성자 자체 점검이다. 새 블라인드 검수 결과는 아직 없다. 이미 올바른 초안은 보존하되, 다음 두 문제를 반드시 확인하라.
1. anchor 발화의 마지막 절만 본다. '민재는 인쇄를 끝냈대. 이제 개막 인사만 남았지.'에서는 마지막 절이 비인간이므로 민재를 그 발화의 anchor로 선언할 수 없다. other의 3번 발화는 마지막 절에서 T1(keep)/T2(shift)가 실제 주어여야 한다. 뒤에 비인간 질문/절을 붙여 anchor를 지우지 마라. same의 3번 발화는 실제 비인간 주어이고 2번 발화 마지막 절이 T1/T2 주어여야 한다. 경험자를 비인간으로 잘못 보지 마라.
2. '태민이는 반주석 위치를 확인했다며?' 다음 '응, 무대 가운데 서서 독주할 거야'는 반주하는 태민이 독주한다는 듯하거나 답이 어긋난다. T2의 행위가 T1의 행동을 가능하게 하는 인과 관계를 실제 문장에 넣어라. 예를 들어 T1만 독주한다는 전제에서 T1이 가운데 자리를 요청하거나(keep) T2가 가운데 자리를 비워줬다면(shift), 공통 목표 '그럼 무대 가운데서 독주하겠네'는 자연스럽다. 서로 무관한 일을 나열하고 의미 제약만으로 정답을 강제하지 마라.
네 변형 모두 4턴, 목표 문장 동일, 마지막 목표 화자 P2, gold T1, other anchor 화자 P1, same anchor 화자 P2를 지킨다. keep은 아래 전달된 현재 초안과 동일함을 뜻한다. 메타데이터만 바꿔 검사를 통과하려 하지 말고 실제 문장과 일치시켜라. 고치기 어렵다면 unresolved에 남겨라.
'''

def configure():
    core.OUT=OUT;core.RUN=RUN;core.SCENARIOS=SCENARIOS

def read(p):return json.loads(p.read_text())

def protect(plan):
    for path,digest in plan['protected_sha256'].items():
        assert core.sha(ROOT/path)==digest, f'Protected source changed: {path}'

def setup():
    assert not (OUT/'revision_plan.json').exists(), 'Revision plan already frozen'
    OUT.mkdir(parents=True,exist_ok=True);RUN.mkdir(parents=True,exist_ok=True)
    report=read(PREVIOUS);source_plan=read(SOURCE/'plan.json')
    families=sorted({r['scenario_id'] for r in report['items'] if not r['review_pass']})
    ids=[r['sample_id'] for r in report['items'] if r['scenario_id'] in families]
    scenarios=load_scenarios(ROOT/'datasets/scenarios/expansion600_v1.jsonl')
    for sc in scenarios:
        if sc.scenario_id in families:
            sc.naturalness_constraints.append('v2 교정: 원래 gold 및 모호성 의도 보존. 원문과 검수 의견을 대조하고 타당한 원문은 유지. 비교 쌍은 턴 수와 목표 문장을 일치시키며 남은 문제를 별도 기록.')
    save_scenarios(scenarios,SCENARIOS)
    protected=[SOURCE/'dialogues.jsonl',SOURCE/'labels.jsonl',SOURCE/'plan.json',SOURCE/'review_summary.json',PREVIOUS,
               ROOT/'datasets/batch2_dev_v1/dialogues.jsonl',ROOT/'datasets/batch2_dev_v1/labels.jsonl']
    configs={k:load_model_config(ROOT/'configs/models.json',v) for k,v in {'gpt':'codex_cli','sonnet':'claude_code_cli_sonnet'}.items()}
    plan={'created_at':core.now(),'families':families,'review_ids':ids,'n_families':len(families),'n_review_items':len(ids),
          'assignments':source_plan['assignments'],'models':configs,'seed':20261031,
          'protected_sha256':{str(p.relative_to(ROOT)):core.sha(p) for p in protected},'scenario_sha256':core.sha(SCENARIOS),
          'polish_prompt':POLISH_RULES,'review_rules':core.REVIEW_RULES,'local_rules':core.LOCAL_RULES,'full_rules':core.FULL_RULES,'name_guard':NAME_GUARD,
          'review_protocol':'All selected families including unchanged companions; Local before Full, fresh sessions. At most 5 unrelated scenarios, globally unique neutral candidate IDs, names cross-checked against IDs. Unselected unchanged items carry v1 votes explicitly.',
          'decision_rules':read(SOURCE/'review_decision_rules.json')['full_pass_rules'],
          'scope':'One evidence-led editing pass, structural repairs only, then independent blind re-review. Do not iteratively tune text against new reviewer answers. No benchmark. All 600 remain candidates.',
          'comparability':'New review adds a name-ID format guard and smaller batches; changes in verdicts do not isolate the effect of text edits.'}
    core.save(OUT/'revision_plan.json',plan)
    old={s.sample_id:s for s in load_dataset(SOURCE)};pairs=read(SOURCE/'pairs.json')['pairs'];jobs={}
    for sid in families:
        rows=[]
        for r in report['items']:
            if r['scenario_id']!=sid:continue
            s=old[r['sample_id']];names=r['names']
            rows.append({'sample_id':s.sample_id,'variant':s.record.variant,'turns':[{'speaker_id':t.speaker_id,'text':t.text} for t in s.record.dialogue],
                         'target_predicate':s.record.target_predicate,'gold':s.label.gold_referent_id,'addressee':s.label.addressee_id,
                         'anchor_turn':s.label.anchor_turn,'anchor_referent_id':s.label.anchor_referent_id,'anchor_addressee_id':s.label.anchor_addressee_id,
                         'distractor_id':s.label.distractor_id,'linguistic_cues':s.label.validation_metadata.get('author_linguistic_cue_notes',s.label.linguistic_cues),
                         'anchor_reason':s.label.validation_metadata.get('anchor_reason',''),'rationale':s.label.author_rationale,
                         'flags':r['flags'],'reviewers':{m:{'referent_name':names.get(v['referent_id']),'addressee_name':names.get(v.get('addressee_id')),'ambiguity':v['ambiguity'],'naturalness':v['naturalness_1to5'],'notes':v['notes']} for m,v in r['votes'].items() if m.endswith('_full')}})
        jobs[sid]={'originals':rows,'pair_problems':[p for p in pairs if p['scenario_id']==sid and not p['is_single_variable_pair']]}
    core.save(RUN/'revision_specs.json',jobs)
    print(f'Frozen {len(families)} families / {len(ids)} re-review items; {600-len(ids)} carried unchanged.')

def edit_one(sc,plan,configs,adapters,jobs,prefix='generate_polish_',extra='',model_override=None):
    sid=sc.scenario_id;a=plan['assignments'][sid];originals={r['variant']:r for r in jobs[sid]['originals']}
    prompt=POLISH_RULES+extra+'\n'+json.dumps({'scenario':sc.model_dump(mode='json'),'variants':a['variants'],**jobs[sid]},ensure_ascii=False)
    def check(obj):
        assert isinstance(obj.get('family_notes'),str) and isinstance(obj.get('unresolved'),list)
        records=core.records(sc,a,obj,{'model':'validation','created':core.now()})
        changed=False
        for row,(rec,lab) in zip(obj['items'],records):
            assert row['action'] in ('keep','edit') and row['change_reason'].strip()
            before=originals[row['variant']]
            same=row['turns']==before['turns'] and row['target_predicate']==before['target_predicate']
            if row['action']=='keep':assert same,'keep must preserve original dialogue and predicate'
            changed|=not same
        if changed and a['group'] in ('A','B','C'):
            assert len({len(r.dialogue) for r,l in records})==1,'Keep turn counts equal within A/B/C family'
        if changed and a['group']=='C':
            assert all(len(r.dialogue)==4 for r,l in records),'Repaired C families use 4 turns each'
        report=validate_samples([build_sample(r,l) for r,l in records])
        assert report['n_errors']==0,str([i for i in report['issues'] if i['level']=='error'])
    editor=model_override or ('sonnet' if a['model']=='gpt' else 'gpt')
    return core.call(prefix+sid,editor,prompt,check,configs,adapters)

def assemble(plan):
    assert not (RUN/'review_inputs.json').exists(),'Do not rebuild after re-review begins'
    originals={s.sample_id:s for s in load_dataset(SOURCE)}
    final={sid:s.model_copy(deep=True) for sid,s in originals.items()};changes=[]
    scenarios={s.scenario_id:s for s in load_scenarios(SCENARIOS)}
    for sid in plan['families']:
        initial=read(RUN/'cache'/f'generate_polish_{sid}.json')
        audited=RUN/'cache'/f'generate_anchor_{sid}.json'
        cached=read(audited) if audited.exists() else initial;a=plan['assignments'][sid]
        model=cached['request']['model_id']
        meta={'model':model,'provider':'claude_cli' if model.startswith('claude') else 'codex_cli','created':cached['completed_at'],
              'prompt_version':'expansion600_polish_v1','request_sha256':cached['request_sha256'],'transport':'subscription_cli'}
        for row,(rec,lab) in zip(cached['parsed']['items'],core.records(scenarios[sid],a,cached['parsed'],meta)):
            old=originals[rec.sample_id]
            text_changed=rec.dialogue!=old.record.dialogue or rec.target_predicate!=old.record.target_predicate
            meta_changed=any(getattr(lab,k)!=getattr(old.label,k) for k in ['anchor_turn','anchor_referent_id','anchor_addressee_id','distractor_id'])
            if not text_changed:
                rec=old.record.model_copy(deep=True)
            else:
                rec.generation_metadata.original_generation=old.record.generation_metadata.model_dump(mode='json')
                rec.generation_metadata.edited_by=[model]
            rec.version='expansion600_v2'
            reason=row['change_reason']
            if audited.exists():
                first=next(r for r in initial['parsed']['items'] if r['variant']==row['variant'])
                reason='초기 교정: '+first['change_reason']+' / anchor 작성 점검: '+reason
                rec.generation_metadata.anchor_author_audit_model=model
                rec.generation_metadata.initial_edit_model=initial['request']['model_id']
                if text_changed:rec.generation_metadata.edited_by=list(dict.fromkeys([initial['request']['model_id'],model]))
            lab.validation_metadata.update({'prior_dataset':'expansion600_v1','prior_review_run':'results/runs/20261030_expansion600',
                'text_changed':text_changed,'metadata_changed':meta_changed,'revision_reason':reason,
                'family_unresolved':cached['parsed']['unresolved'],'source_author_labels_preserved':True,'review_source':'pending_v2',
                'prior_anchor':{'turn':old.label.anchor_turn,'referent':old.label.anchor_referent_id,'addressee':old.label.anchor_addressee_id}})
            assert lab.gold_referent_id==old.label.gold_referent_id and lab.addressee_id==old.label.addressee_id
            final[rec.sample_id]=build_sample(rec,lab)
            changes.append({'sample_id':rec.sample_id,'text_changed':text_changed,'metadata_changed':meta_changed,'reason':reason,'editor':model})
    for sid,s in final.items():
        s.record.version='expansion600_v2'
        if sid not in plan['review_ids']:
            s.label.validation_metadata['review_source']='carried_v1_unchanged'
    write_jsonl((s.record.model_dump(mode='json') for s in final.values()),OUT/'dialogues.jsonl')
    write_jsonl((s.label.model_dump(mode='json') for s in final.values()),OUT/'labels.jsonl')
    core.save(OUT/'revision_manifest.json',{'created_at':core.now(),'items':changes,'text_changed':sum(r['text_changed'] for r in changes),'metadata_changed':sum(r['metadata_changed'] for r in changes)})
    core.prepare_review()
    report=validate_samples(load_dataset(OUT),load_scenarios(SCENARIOS),ROOT/'prompts/mcq_v1.json');core.save(OUT/'validation_report.json',report)
    assert report['n_errors']==0,report
    protect(plan)
    print('Assembled 600, text changed:',sum(r['text_changed'] for r in changes),'errors:',report['n_errors'])

def review_inputs(plan):
    path=RUN/'review_inputs.json'
    if path.exists():
        d=read(path);assert d['dialogues_sha256']==core.sha(OUT/'dialogues.jsonl');return d
    samples=[s for s in load_dataset(OUT) if s.sample_id in plan['review_ids']]
    rng=random.Random(plan['seed']);rng.shuffle(samples);mapping={};batches=[]
    for i,s in enumerate(samples,1):
        rid=f'V{i:04d}';people=list(s.record.participants);rng.shuffle(people)
        ids={p.entity_id:f'E{i:04d}_{j}' for j,p in enumerate(people,1)};names={p.entity_id:p.name for p in people}
        lines=[]
        for t in s.record.dialogue:
            text=t.text
            if t.turn_index==s.record.target_turn:
                b,e=s.record.target_predicate_span;text=text[:b]+'[['+text[b:e]+']]'+text[e:]
            lines.append(names[t.speaker_id]+': '+text)
        entry={'review_id':rid,'candidates':[{'id':ids[p.entity_id],'name':p.name} for p in people],'full':'\n'.join(lines),'local':lines[-1]}
        batch=next((b for b in batches if len(b)<5 and all(mapping[r['review_id']]['scenario_id']!=s.record.scenario_id for r in b)),None)
        if batch is None:batch=[];batches.append(batch)
        batch.append(entry);mapping[rid]={'sample_id':s.sample_id,'scenario_id':s.record.scenario_id,'id_map':{v:k for k,v in ids.items()}}
    data={'dialogues_sha256':core.sha(OUT/'dialogues.jsonl'),'batches':batches,'mapping':mapping,'created_at':core.now()}
    core.save(path,data);return data

def review_one(job,data,configs,adapters):
    model,condition,index=job;batch=data['batches'][index]
    public=[{'review_id':r['review_id'],'candidates':r['candidates'],'dialogue':r[condition]} for r in batch]
    prompt=core.REVIEW_RULES+(core.LOCAL_RULES if condition=='local' else core.FULL_RULES)+NAME_GUARD+'\n'+json.dumps(public,ensure_ascii=False)
    assert not any(m['sample_id'] in prompt for m in data['mapping'].values())
    def check(obj):
        rows={r['review_id']:r for r in batch};js=obj['judgments']
        assert len(js)==len(rows) and {j['review_id'] for j in js}==set(rows),'Missing/duplicate review ID'
        for j in js:
            names={p['id']:p['name'] for p in rows[j['review_id']]['candidates']}
            assert j['ambiguity'] in ('unambiguous','ambiguous','uncertain')
            ref=j.get('referent_id');assert ref in names if j['ambiguity']=='unambiguous' else ref is None
            assert j.get('referent_name')==names.get(ref),'Referent name does not match chosen candidate ID'
            assert type(j['context_sufficient']) is bool and type(j['omitted_subject_valid']) is bool and isinstance(j['notes'],str)
            if condition=='full':
                assert type(j['naturalness_1to5']) is int and 1<=j['naturalness_1to5']<=5
                adr=j.get('addressee_id');assert adr is None or adr in names
                assert j.get('addressee_name')==names.get(adr),'Addressee name does not match chosen candidate ID'
    return core.call(f'review_{condition}_{model}_{index:03d}',model,prompt,check,configs,adapters)

def report(plan):
    data=read(RUN/'review_inputs.json');assert (RUN/'review_complete.json').exists()
    samples=load_dataset(OUT);old=read(PREVIOUS);oldby={r['sample_id']:r for r in old['items']}
    assert all(s.label.annotation_status=='candidate' and not s.label.validation_metadata.get('human_verified') for s in samples),'Do not overwrite later human adjudication'
    votes={s.sample_id:dict(oldby[s.sample_id]['votes']) if s.sample_id not in plan['review_ids'] else {} for s in samples}
    for condition in ['local','full']:
        for model in plan['models']:
            for i in range(len(data['batches'])):
                d=read(RUN/'cache'/f'review_{condition}_{model}_{i:03d}.json')
                for j in d['parsed']['judgments']:
                    m=data['mapping'][j['review_id']];votes[m['sample_id']][f'{model}_{condition}']={**j,'referent_id':m['id_map'].get(j.get('referent_id')),'addressee_id':m['id_map'].get(j.get('addressee_id'))}
    assert all(len(v)==4 for v in votes.values())
    pm=pair_manifest(samples);compound={x for p in pm['pairs'] if not p['is_single_variable_pair'] for x in [p['a'],p['b']]}
    rows=[]
    for s in samples:
        v=votes[s.sample_id];full=[v[f'{m}_full'] for m in plan['models']];g=s.label.gold_referent_id;f=[]
        if g is None:
            if any(j['ambiguity']!='ambiguous' for j in full):f.append('모호성 대조군 판정 확인')
        else:
            if any(j['ambiguity']!='unambiguous' for j in full):f.append('명료성 판정 확인')
            if any(j['referent_id']!=g for j in full):f.append('작성 의도와 지시 대상 불일치')
            if any(not j['context_sufficient'] for j in full):f.append('문맥 충분성 확인')
        if any(j['naturalness_1to5']<4 for j in full):f.append('자연스러움 확인')
        if any(not j['omitted_subject_valid'] for j in full):f.append('주어 생략 여부 확인')
        if any(j.get('addressee_id')!=s.label.addressee_id for j in full):f.append('청자 판정 확인')
        semantic=not f
        if s.record.scenario_id.startswith('XC') and (s.derived.speaker_changed!= (not s.record.variant.endswith('_same')) or s.derived.referent_changed!=s.record.variant.startswith('shift_')):f.append('C 설계 셀 확인')
        if s.record.scenario_id.startswith(('XA','XB')) and 'distractor' in s.record.variant and not s.derived.distractor_present:f.append('경쟁 개체 조작 확인')
        if s.sample_id in compound:f.append('복합 변형: pair 설계 확인')
        names={p.entity_id:p.name for p in s.record.participants};before=oldby[s.sample_id]
        rows.append({'sample_id':s.sample_id,'scenario_id':s.record.scenario_id,'dataset':s.record.dataset,'variant':s.record.variant,'gold':g,'gold_name':names.get(g),'addressee_name':names.get(s.label.addressee_id),'role':s.derived.gold_referent_role,
            'flags':f,'review_pass':not f,'semantic_review_pass':semantic,'dialogue':'\n'.join(names[t.speaker_id]+': '+t.text for t in s.record.dialogue),'target_predicate':s.record.target_predicate,
            'author_rationale':s.label.author_rationale,'anchor_reason':s.label.validation_metadata.get('anchor_reason',''),'votes':v,'names':names,'generation_model':s.record.generation_metadata.model,
            'before_dialogue':before['dialogue'],'before_flags':before['flags'],'before_pass':before['review_pass'],'text_changed':s.label.validation_metadata.get('text_changed',False),
            'revision_reason':s.label.validation_metadata.get('revision_reason','원문 유지'),'fresh_review':s.sample_id in plan['review_ids']})
        s.label.validation_metadata.update({'model_review_votes':v,'model_review_pass':semantic,'all_checks_pass':not f,'followup_flags':f,'human_verified':False,'review_completed':True,
            'review_source':'fresh_v2' if s.sample_id in plan['review_ids'] else 'carried_v1_unchanged','review_run':str(RUN.relative_to(ROOT)) if s.sample_id in plan['review_ids'] else 'results/runs/20261030_expansion600'})
    prior=load_dataset(ROOT/'datasets/batch2_dev_v1');combined=samples+prior;norm={s.sample_id:previous_report.normalize(s) for s in combined};near=[];exact=[]
    for i,a in enumerate(samples):
        for b in combined[i+1:]:
            if a.record.scenario_id==b.record.scenario_id:continue
            x,y=norm[a.sample_id],norm[b.sample_id]
            if x==y:exact.append([a.sample_id,b.sample_id])
            elif abs(len(x)-len(y))<max(len(x),len(y))*.15 and SequenceMatcher(None,x,y).ratio()>=.88:near.append([a.sample_id,b.sample_id])
    assert not exact,exact
    flagged={x for pair in near for x in pair};byid={s.sample_id:s for s in samples}
    for r in rows:
        if r['sample_id'] in flagged:
            r['flags'].append('다른 시나리오와 문장 유사도 확인');r['review_pass']=False
            byid[r['sample_id']].label.validation_metadata.update(all_checks_pass=False,followup_flags=r['flags'])
    write_jsonl((s.label.model_dump(mode='json') for s in samples),OUT/'labels.jsonl')
    validation=validate_samples(samples,load_scenarios(SCENARIOS),ROOT/'prompts/mcq_v1.json');assert validation['n_errors']==0
    items,gold,skipped=build_payload(samples,plan['seed'],include_unreviewed=True)
    leaks=check_payload(items,gold,plan['models']['gpt'],ROOT/'prompts/mcq_v1.json',ROOT/'prompts/qa_v1.json');assert not leaks
    assert len(items)==570 and len(skipped)==30
    for name,objects in [('items',items),('gold',gold)]:write_jsonl(objects,ROOT/f'data/processed/expansion600_v2/{name}.jsonl')
    for name,obj in [('validation_report',validation),('pairs',pm),('duplication_audit',{'exact':exact,'near':near,'threshold':.88})]:core.save(OUT/(name+'.json'),obj)
    summary={'n_samples':600,'n_scenarios':240,'model_review_pass':sum(r['semantic_review_pass'] for r in rows),'all_checks_pass':sum(r['review_pass'] for r in rows),'followup_count':sum(not r['review_pass'] for r in rows),
             'flag_counts':dict(Counter(f for r in rows for f in r['flags'])),'fresh_review_items':len(plan['review_ids']),'fresh_judgments':len(plan['review_ids'])*4,'carried_review_items':600-len(plan['review_ids']),
             'changed_texts':read(OUT/'revision_manifest.json')['text_changed'],'before_followup':196,'resolved_previous_flags':sum(not r['before_pass'] and r['review_pass'] for r in rows),'new_followup':sum(r['before_pass'] and not r['review_pass'] for r in rows),
             'followup_scenarios':len({r['scenario_id'] for r in rows if not r['review_pass']}),'semantic_followup':sum(not r['semantic_review_pass'] for r in rows),'design_only_followup':sum(r['semantic_review_pass'] and not r['review_pass'] for r in rows),
             'resolved_with_text_edit':sum(not r['before_pass'] and r['review_pass'] and r['text_changed'] for r in rows),'resolved_without_text_edit':sum(not r['before_pass'] and r['review_pass'] and not r['text_changed'] for r in rows),
             'pairs_single':pm['n_single_variable'],'pairs_compound':pm['n_compound'],'validation_errors':0,'validation_warnings':validation['n_warnings'],'payload_leak_issues':0,'near_duplicate_pairs':len(near),'human_verified':False,'official_benchmark_run':False,
             'comparability':plan['comparability'],'dataset_hashes':{n:core.sha(OUT/n) for n in ['dialogues.jsonl','labels.jsonl']}}
    core.save(OUT/'review_summary.json',summary);result={'summary':summary,'items':rows};dest=ROOT/'results/analysis/expansion600_v2_review'
    core.save(dest.with_suffix('.json'),result)
    with dest.with_suffix('.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['sample_id','scenario_id','text_changed','fresh_review','before_pass','review_pass','flags','revision_reason','dialogue']);w.writeheader();w.writerows({k:'; '.join(r[k]) if k=='flags' else r[k] for k in w.fieldnames} for r in rows)
    previous_report.render(dest.with_suffix('.html'),result)
    html=dest.with_suffix('.html').read_text().replace('신규 600개','600개 수정본').replace('expansion600_review.json','expansion600_v2_review.json').replace('expansion600_selected.csv','expansion600_v2_selected.csv')
    html=html.replace('두 모델 Local·Full 판정 총 2,400건.',f"새 검수 {len(plan['review_ids'])}개 / 기존 판정 유지 {600-len(plan['review_ids'])}개. 수정 {summary['changed_texts']}개. 확인 목록: 196개 → {summary['followup_count']}개.")
    html=html.replace('<details><summary>모델 판정과 작성 근거</summary>','<details><summary>수정 전후와 재검수</summary><p>원문 수정: ${r.text_changed?\'있음\':\'없음\'} / ${r.fresh_review?\'이번 재검수\':\'기존 판정 유지\'}</p><p>${esc(r.revision_reason)}</p><pre>${esc(r.before_dialogue)}</pre><p>이전 확인 사유: ${esc(r.before_flags.join(\' / \')||\'없음\')}</p>')
    dest.with_suffix('.html').write_text(html)
    protect(plan);print(json.dumps(summary,ensure_ascii=False,indent=2))

def main():
    configure();ap=argparse.ArgumentParser();ap.add_argument('stage',choices=['setup','edit','anchor-audit','assemble','review','report']);args=ap.parse_args()
    if args.stage=='setup':setup();return
    plan=read(OUT/'revision_plan.json');protect(plan);assert core.sha(SCENARIOS)==plan['scenario_sha256']
    assert plan['polish_prompt']==POLISH_RULES and plan['name_guard']==NAME_GUARD,'Frozen protocol changed'
    if args.stage=='assemble':assemble(plan);return
    if args.stage=='report':report(plan);return
    for key in ['OPENAI_API_KEY','CODEX_API_KEY','ANTHROPIC_API_KEY','ANTHROPIC_AUTH_TOKEN','ANTHROPIC_BASE_URL','OPENAI_BASE_URL','CLAUDE_CODE_USE_BEDROCK','CLAUDE_CODE_USE_VERTEX','CLAUDE_CODE_USE_FOUNDRY']:os.environ.pop(key,None)
    configs=plan['models']
    with tempfile.TemporaryDirectory(prefix='koimplicit-polish-') as neutral:
        os.chdir(neutral);adapters={k:get_adapter(v['provider'],**v.get('adapter_options',{})) for k,v in configs.items()}
        if args.stage=='edit':
            jobs=read(RUN/'revision_specs.json');scenarios=[s for s in load_scenarios(SCENARIOS) if s.scenario_id in plan['families']]
            core.parallel(scenarios,lambda sc:edit_one(sc,plan,configs,adapters,jobs));assemble(plan)
        elif args.stage=='anchor-audit':
            assert not (RUN/'review_inputs.json').exists(),'Author audit must precede blind review'
            scenarios=[s for s in load_scenarios(SCENARIOS) if s.scenario_id in plan['families'] and s.scenario_id.startswith('XC')]
            audit_plan={'created_at':core.now(),'prompt':ANCHOR_AUDIT,'scenarios':[s.scenario_id for s in scenarios],'reason':'Writer self-check after spotting invalid final-clause anchors and nonresponsive C transitions; no new blind review results used.'}
            if not (RUN/'anchor_audit_plan.json').exists():core.save(RUN/'anchor_audit_plan.json',audit_plan)
            else:assert read(RUN/'anchor_audit_plan.json')['prompt']==ANCHOR_AUDIT
            jobs={s.scenario_id:{'originals':read(RUN/'cache'/f'generate_polish_{s.scenario_id}.json')['parsed']['items'],'pair_problems':[]} for s in scenarios}
            core.parallel(scenarios,lambda sc:edit_one(sc,plan,configs,adapters,jobs,'generate_anchor_',ANCHOR_AUDIT,plan['assignments'][sc.scenario_id]['model']))
            assemble(plan)
        else:
            data=review_inputs(plan)
            for condition in ['local','full']:
                jobs=[(m,condition,i) for i in range(len(data['batches'])) for m in configs]
                core.parallel(jobs,lambda j:review_one(j,data,configs,adapters))
            core.save(RUN/'review_complete.json',{'completed_at':core.now(),'samples':len(plan['review_ids']),'judgments':len(plan['review_ids'])*4,'dialogues_sha256':data['dialogues_sha256']})

if __name__=='__main__':main()
