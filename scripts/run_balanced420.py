"""Frozen four-model subscription CLI experiment; resumable raw records."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import html
import json
import os
from pathlib import Path
import shutil
import tempfile
import threading

from koimplicit.benchmark import load_model_config, run_benchmark, normalize_responses, join_gold, write_per_sample, run_baselines
from koimplicit.bootstrap import cluster_bootstrap, paired_item_difference
from koimplicit.metrics import entity_accuracy, is_correct, status_counts
from koimplicit.providers import get_adapter
from koimplicit.runner import load_prompt, PermanentError, TransientError
from koimplicit.schema import read_jsonl, write_jsonl
from koimplicit.validate import check_payload

ROOT=Path(__file__).resolve().parents[1]
RUN=ROOT/'results/runs/20261209_balanced420_cli'
DATA=ROOT/'datasets/expansion420_balanced_v1'
PAYLOAD=ROOT/'data/processed/expansion420_balanced_v1'
SEED=20261209
LOCK=threading.Lock()
COUNT=0


def now():return datetime.now(timezone.utc).isoformat()
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,d):
    p.parent.mkdir(parents=True,exist_ok=True)
    temporary=p.with_suffix(p.suffix+'.tmp');temporary.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n');temporary.replace(p)


def prepare():
    assert not (RUN/'plan.json').exists(),'Plan already frozen'
    for p,h in read(DATA/'artifact_hashes.json').items():assert sha(ROOT/p)==h,p
    RUN.mkdir(parents=True,exist_ok=True)
    for name in ['mcq_v1.json','qa_v1.json']:shutil.copyfile(ROOT/'prompts'/name,RUN/name)
    items=read_jsonl(PAYLOAD/'items.jsonl');gold=read_jsonl(PAYLOAD/'gold.jsonl')
    assert len(items)==len(gold)==420
    models={}
    for name,label,model in [('luna','codex_cli','gpt-6-luna'),('sol','codex_cli','gpt-6.2-sol'),('haiku','claude_code_cli','claude-haiku-5-5'),('sonnet','claude_code_cli_sonnet','claude-sonnet-5-5')]:
        cfg=load_model_config(ROOT/'configs/models.json',label)
        cfg.update(model_label=name,model_id=model,system='사용자의 질문에 요구된 형식으로만 답한다. 설명을 덧붙이지 않는다. 파일을 읽거나 도구를 사용하지 않는다.')
        cfg['decoding']={'reasoning_effort' if name in ('luna','sol') else 'effort':'medium','timeout':180}
        models[name]=cfg
        assert not check_payload(items,gold,cfg,RUN/'mcq_v1.json',RUN/'qa_v1.json')
    for part in range(2):
        selected=items[part::2];ids={i['item_id'] for i in selected}
        write_jsonl(selected,RUN/f'inputs/items_{part}.jsonl');write_jsonl((g for g in gold if g['item_id'] in ids),RUN/f'inputs/gold_{part}.jsonl')
    protected=[DATA/'dialogues.jsonl',DATA/'labels.jsonl',DATA/'selection_manifest.json',DATA/'pairs.json',PAYLOAD/'items.jsonl',PAYLOAD/'gold.jsonl',RUN/'mcq_v1.json',RUN/'qa_v1.json',Path(__file__)]
    protected += list((RUN/'inputs').glob('*.jsonl'))
    save(RUN/'plan.json',{'created_at':now(),'models':models,'conditions':['target_only_mcq','full_mcq','full_qa'],'seed':SEED,'n_items':420,'planned_calls':5040,
         'hashes':{str(p.relative_to(ROOT)):sha(p) for p in protected},'concurrency':8,'shards_per_model':2,
         'allow_unreviewed':True,'contains_unreviewed':True,'official_evaluation':False,
         'protocol':'Fresh CLI session per item, empty temporary working directory, no previous conversation. All target-only before Full MCQ, then QA. Same candidate order in MCQ conditions. Model IDs fixed, no aliases or fallback. Medium effort within each CLI, not equal compute across providers.',
         'preflight':'One existing development item per model, transport/model identity check only, no item or prompt tuning based on answers.',
         'scoring':'Existing structured MCQ parser and QA name mapper. Invalid/abstain/unmapped/missing scored wrong; report status separately. No answer-based retries or repairs. Transient transport failures retry at most twice; persistent infrastructure failure stops a shard. Raw call attempts append-only; successful payload cache reused on resume.',
         'analysis':{'bootstrap_clusters':'scenario_id','n_boot':2000,'seed':SEED,'confidence':.95,'primary':'accuracy and paired full_mcq-minus-target_only_mcq','subgroups':['group','gold_role','referent_changed','speaker_changed','distractor_present','dataset'],
                     'pairs':'208 structural-single pairs exploratory only; exclude 4 compound from single-variable summaries. Human minimal-pair validation incomplete.',
                     'qa':'Report unmapped separately; no automatic gold-aware correction. Preserve raw answers for blind manual review.',
                     'failures':'If missing responses occur, also report paired MCQ common-response subset.'},
         'limitations':['All 420 candidate; human follow-up on 25 selected items only.','Generated/reviewed with related models, not independent natural corpus. Sonnet evaluation overlaps review model.','Subscription CLI environment comparison, not isolated API model comparison.','One candidate-order seed and one run per condition; no repeated-decoding or candidate-order robustness run.','Balanced group item counts, not independent scenario counts or overall role counts.']})
    print('Plan frozen: 5040 calls, four models, three conditions.',flush=True)


class RecordedAdapter:
    def __init__(self,config,folder):
        self.inner=get_adapter(config['provider'],**config.get('adapter_options',{}));self.folder=folder;self.config=config
    def complete(self,request):
        global COUNT
        entry={'started_at':now(),'request':request}
        try:
            response=self.inner.complete(request);entry['response']=response
            actual=response.get('model')
            if actual and actual!=self.config['model_id']:raise RuntimeError(f'Model identity mismatch: {actual}')
            with LOCK:
                COUNT+=1
                if COUNT<=4 or COUNT%40==0:print(f'{now()} received {COUNT} new responses ({self.config["model_label"]}, {request["condition"]})',flush=True)
            return response
        except PermanentError as exc:
            entry['error']=str(exc)
            if 'cannot run cli' in str(exc):raise TransientError(str(exc)) from exc
            raise RuntimeError('CLI permanent failure; shard stopped: '+str(exc)) from exc
        except TransientError as exc:entry['error']=str(exc);raise
        except Exception as exc:entry['error']=str(exc);raise
        finally:
            entry['completed_at']=now()
            with (self.folder/'calls.jsonl').open('a') as f:f.write(json.dumps(entry,ensure_ascii=False)+'\n')


def protect(plan):
    for p,h in plan['hashes'].items():assert sha(ROOT/p)==h,p


def preflight(plan):
    if (RUN/'preflight_complete.json').exists():return
    from koimplicit.runner import build_request, call_with_retry
    item=read_jsonl(ROOT/'data/processed/batch2_dev_v1/items.jsonl')[0]
    def test(name,cfg):
        folder=RUN/'preflight'/name;folder.mkdir(parents=True,exist_ok=True)
        request=build_request(item,'target_only_mcq',load_prompt(RUN/'mcq_v1.json'),cfg)
        response,retries,error=call_with_retry(RecordedAdapter(cfg,folder),request)
        assert response and not error,(name,error)
        save(folder/'result.json',{'response':response,'retries':retries,'error':error})
        return name
    with ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(lambda kv:test(*kv),plan['models'].items()))
    save(RUN/'preflight_complete.json',{'completed_at':now(),'models':list(plan['models']),'purpose':'Transport checks on old development item only'})


def job(plan,name,condition,part):
    folder=RUN/name/f'{condition}_{part}';folder.mkdir(parents=True,exist_ok=True)
    item_path=RUN/f'inputs/items_{part}.jsonl';prompt=RUN/('qa_v1.json' if condition=='full_qa' else 'mcq_v1.json')
    result=run_benchmark(read_jsonl(item_path),read_jsonl(RUN/f'inputs/gold_{part}.jsonl'),[condition],RecordedAdapter(plan['models'][name],folder),load_prompt(prompt),plan['models'][name],folder,seed=SEED,items_path=item_path,prompt_path=prompt,allow_unreviewed=True)
    print(f'{now()} finished {name}/{condition}/{part}: {result["run"]}',flush=True)
    return result['run']


def run(plan):
    protect(plan)
    for key in ['OPENAI_API_KEY','CODEX_API_KEY','ANTHROPIC_API_KEY','ANTHROPIC_AUTH_TOKEN','ANTHROPIC_BASE_URL','OPENAI_BASE_URL','CLAUDE_CODE_USE_BEDROCK','CLAUDE_CODE_USE_VERTEX','CLAUDE_CODE_USE_FOUNDRY']:os.environ.pop(key,None)
    with tempfile.TemporaryDirectory(prefix='koimplicit420-') as neutral:
        os.chdir(neutral);preflight(plan)
        for condition in plan['conditions']:
            print(now(),'starting',condition,flush=True)
            results={};errors={}
            with ThreadPoolExecutor(max_workers=8) as pool:
                jobs={pool.submit(job,plan,name,condition,part):f'{name}/{condition}_{part}' for name in plan['models'] for part in range(2)}
                for f in as_completed(jobs):
                    key=jobs[f]
                    try:results[key]=f.result()
                    except Exception as exc:errors[key]=str(exc);print('JOB ERROR',key,str(exc),flush=True)
                    save(RUN/f'{condition}_progress.json',{'updated_at':now(),'results':results,'errors':errors})
            if errors:raise RuntimeError(errors)
        protect(plan);save(RUN/'completion.json',{'completed_at':now(),'n_jobs':5040,'new_responses_this_process':COUNT,'contains_unreviewed':True})


def analyze(plan):
    protect(plan);assert (RUN/'completion.json').exists()
    items=read_jsonl(PAYLOAD/'items.jsonl');gold=read_jsonl(PAYLOAD/'gold.jsonl');responses=[];calls=[]
    for name in plan['models']:
        for cond in plan['conditions']:
            for part in range(2):
                folder=RUN/name/f'{cond}_{part}';responses+=read_jsonl(folder/'responses.jsonl');calls+=read_jsonl(folder/'calls.jsonl')
    rows=join_gold(normalize_responses(responses,items,True),gold)
    assert len(rows)==5040 and len({(r['item_id'],r['condition'],r['model_label']) for r in rows})==5040
    for r in rows:r['scenario_id']=r['conversation_id'];r['group']=r['item_id'][1]
    write_jsonl(rows,RUN/'joined.jsonl');write_per_sample(rows,RUN/'per_sample.csv')
    def boot(rs,stat):return cluster_bootstrap(rs,'scenario_id',stat,n_boot=2000,seed=SEED)
    def score(rs):return {**entity_accuracy(rs).as_dict(),'statuses':status_counts(rs),'ci':boot(rs,entity_accuracy)}
    results={};subgroups=[]
    for name,cfg in plan['models'].items():
        group=[r for r in rows if r['model_label']==name]
        results[name]={'model_id':cfg['model_id'],'conditions':{cond:score([r for r in group if r['condition']==cond]) for cond in plan['conditions']},
                       'context_benefit':boot(group,paired_item_difference('full_mcq','target_only_mcq'))}
        for dim in plan['analysis']['subgroups']:
            for value in sorted({str(r.get(dim)) for r in group}):
                subgroups.append({'model':name,'dimension':dim,'value':value,'conditions':{c:entity_accuracy([r for r in group if r['condition']==c and str(r.get(dim))==value]).as_dict() for c in plan['conditions']}})
        if any(r['parse_status']=='missing' for r in group):
            common=set.intersection(*[{r['item_id'] for r in group if r['condition']==c and r['parse_status']!='missing'} for c in ['full_mcq','target_only_mcq']])
            results[name]['mcq_common_response']={c:score([r for r in group if r['condition']==c and r['item_id'] in common]) for c in ['full_mcq','target_only_mcq']}
    baseline=run_baselines(items,gold);base_summary={}
    for name,v in baseline.items():
        write_jsonl(v['rows'],RUN/f'baseline_{name}.jsonl');base_summary[name]=entity_accuracy(v['rows']).as_dict()
    pair_rows=[]
    for name in plan['models']:
        for cond in plan['conditions']:
            index={r['item_id']:r for r in rows if r['model_label']==name and r['condition']==cond}
            for p in read(DATA/'pairs.json')['pairs']:
                if not p['is_single_variable_pair']:continue
                sid,variants=p['pair_id'].split(':');a,b=variants.split('~');a=index[f'{sid}-{a}'];b=index[f'{sid}-{b}']
                pair_rows.append({'model':name,'condition':cond,'pair_id':p['pair_id'],'scenario_id':sid,'both_correct':int(is_correct(a) and is_correct(b)),
                                  'harm':int(is_correct(a) and not is_correct(b)),'recovery':int(not is_correct(a) and is_correct(b))})
    write_jsonl(pair_rows,RUN/'exploratory_pair_rows.jsonl')
    execution={'calls':len(calls),'successful_responses':sum('response' in c for c in calls),'error_attempts':sum('error' in c for c in calls),
               'statuses':status_counts(rows),'cli_versions':sorted({c.get('response',{}).get('cli_version') for c in calls if c.get('response',{}).get('cli_version')}),'dataset_unchanged':True}
    report={'status':'candidate_subscription_cli_exploratory','execution':execution,'models':results,'baselines':base_summary,'subgroups':subgroups,
            'pair_note':'208 structural-single pairs, exploratory only; four compound pairs excluded. Not human-validated minimal pairs.','plan':plan}
    save(RUN/'analysis.json',report)
    dest=ROOT/'results/analysis/balanced420_cli';save(dest.with_suffix('.json'),report)
    write_per_sample(rows,dest.with_suffix('.csv'))
    table=''
    for name,v in results.items():
        values=[f'{v["conditions"][c]["numerator"]}/420 ({v["conditions"][c]["value"]:.1%})' for c in plan['conditions']]
        table+='<tr><th>'+html.escape(v['model_id'])+'</th>'+''.join('<td>'+x+'</td>' for x in values)+f'<td>{v["context_benefit"]["point"]*100:+.1f} pp</td></tr>'
    dest.with_suffix('.html').write_text('<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>KoImplicit 420개 CLI 실험</title><style>body{font:16px/1.7 system-ui;max-width:1100px;margin:auto;padding:24px}table{border-collapse:collapse;width:100%}td,th{border:1px solid #ccc;padding:12px}.table{overflow:auto}</style><h1>420개 · 네 모델 CLI 실험</h1><p>후보 데이터 탐색 실험. 문항당 독립 세션, 모델별 medium 설정. 전체 사람 검증 완료 데이터가 아니며 API 모델 단독 성능으로 해석하지 않습니다.</p><div class="table"><table><tr><th>모델</th><th>목표 발화만 MCQ</th><th>전체 문맥 MCQ</th><th>전체 문맥 QA</th><th>문맥 이득</th></tr>'+table+'</table></div><p>정답·문항·프롬프트를 실행 전에 고정했습니다. 형식 오류·매핑 불가·무응답을 오답으로 포함했습니다. 세부 신뢰구간·유형별 결과·실행 기록은 JSON, 문항별 응답은 CSV에 보관했습니다.</p><p><a href="balanced420_cli.json" download>요약 JSON</a> · <a href="balanced420_cli.csv" download>문항별 CSV</a></p></html>')
    save(RUN/'verification.json',{'verified_at':now(),'jobs':5040,'unique_jobs':5040,'rows_per_model_condition':dict(Counter(r['model_label']+'/'+r['condition'] for r in rows)),
                                'source_hashes_match':True,'n_structural_pair_rows':len(pair_rows),'unit_tests_before_run':95})
    print(json.dumps({'execution':execution,'models':results},ensure_ascii=False,indent=2),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('stage',choices=['prepare','run','analyze','run-and-analyze']);parser.add_argument('--allow-unreviewed',action='store_true');args=parser.parse_args()
    if args.stage=='prepare':prepare()
    else:
        plan=read(RUN/'plan.json')
        if args.stage in ('run','run-and-analyze'):
            assert args.allow_unreviewed,'Explicit --allow-unreviewed required';run(plan)
        if args.stage in ('analyze','run-and-analyze'):analyze(plan)
