"""Luna-Haiku gap analysis from saved balanced420 responses; no model calls, no relabeling."""
from collections import Counter
import hashlib
import json
from pathlib import Path

from koimplicit.bootstrap import cluster_bootstrap
from koimplicit.schema import read_jsonl

ROOT=Path(__file__).resolve().parents[1]
RUN=ROOT/'results/runs/20261209_balanced420_cli'
DATA=ROOT/'datasets/expansion420_balanced_v1'
OUT=RUN/'gap_analysis.json'
SEED=20261209
MODELS=['luna','sol','haiku','sonnet']
CONDITIONS=['target_only_mcq','full_mcq','full_qa']
# Claude CLI does not report thinking tokens separately; a JSON-only answer is about 14 output tokens.
LONG_OUTPUT=30


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def ok(r):return r['predicted_entity_id']==r['gold_entity_id']
def acc(rs):
    rs=list(rs);k=sum(map(ok,rs))
    return {'numerator':k,'denominator':len(rs),'value':k/len(rs) if rs else None}
def boot(rs,stat):return cluster_bootstrap(rs,'scenario_id',stat,n_boot=2000,seed=SEED)
def mean_or_none(rs,f):
    rs=list(rs);return sum(map(f,rs))/len(rs) if rs else None


def reasoning_tokens(name,cond):
    values=[]
    for p in sorted(RUN.glob(f'{name}/{cond}_*/calls.jsonl')):
        for c in read_jsonl(p):
            v=(c.get('response') or {}).get('reasoning_output_tokens')
            if v is not None:values.append(v)
    return {'reported_calls':len(values),'calls_with_reasoning':sum(v>0 for v in values)}


def main():
    joined=RUN/'joined.jsonl';rows=read_jsonl(joined)
    assert len(rows)==5040
    index={(r['model_label'],r['condition'],r['item_id']):r for r in rows}
    items=sorted({r['item_id'] for r in rows})
    generator={d['sample_id']:(d.get('generation_metadata') or {}).get('model_id') for d in read_jsonl(DATA/'dialogues.jsonl')}
    full={m:[index[(m,'full_mcq',i)] for i in items] for m in MODELS}

    error_profile={}
    for m in MODELS:
        wrong=[r for r in full[m] if r['parse_status']=='ok' and not ok(r)]
        error_profile[m]={
            'valid_wrong':len(wrong),
            'predicted_current_speaker':sum(r['predicted_role']=='speaker' for r in wrong),
            'same_as_target_only_answer':sum(r['predicted_entity_id']==index[(m,'target_only_mcq',r['item_id'])]['predicted_entity_id'] for r in wrong),
            'most_recent_mentioned':sum(r['predicted_entity_id']==r['most_recent_mentioned_id'] for r in wrong),
            'designated_distractor':sum(bool(r['designated_distractor_id']) and r['predicted_entity_id']==r['designated_distractor_id'] for r in wrong),
            'gold_to_predicted_role':{f'{g}->{p}':n for (g,p),n in sorted(Counter((r['gold_role'],r['predicted_role']) for r in wrong).items(),key=str)},
            'predicted_speaker_all_items':sum(r['predicted_role']=='speaker' for r in full[m]),
            'target_only_to_full':{f'{a}->{b}':n for (a,b),n in sorted(Counter(('correct' if ok(index[(m,'target_only_mcq',i)]) else 'wrong','correct' if ok(index[(m,'full_mcq',i)]) else 'wrong') for i in items).items())},
        }

    paired=[{'scenario_id':index[('luna','full_mcq',i)]['scenario_id'],'luna':ok(index[('luna','full_mcq',i)]),'haiku':ok(index[('haiku','full_mcq',i)])} for i in items]
    luna_haiku={
        'luna_correct_haiku_wrong':sum(p['luna'] and not p['haiku'] for p in paired),
        'haiku_correct_luna_wrong':sum(p['haiku'] and not p['luna'] for p in paired),
        'full_mcq_difference_luna_minus_haiku':boot(paired,lambda rs:mean_or_none(rs,lambda p:p['luna']-p['haiku'])),
    }

    output_length={}
    for m in ['haiku','sonnet']:
        output_length[m]={}
        for cond in CONDITIONS:
            rs=[index[(m,cond,i)] for i in items]
            long=lambda r:(r.get('output_tokens') or 0)>LONG_OUTPUT
            output_length[m][cond]={
                'long_output':acc(r for r in rs if long(r)),'short_output':acc(r for r in rs if not long(r)),
                'short_output_ci':boot(rs,lambda s:mean_or_none([r for r in s if not long(r)],ok)),
            }

    by_generator={m:{g:acc(r for r in full[m] if generator[r['item_id']]==g) for g in sorted(set(generator.values()))} for m in MODELS}
    by_role={m:{v:acc(r for r in full[m] if r['gold_role']==v) for v in ['speaker','addressee','third_party']} for m in MODELS}
    tokens={m:{'full_mcq_median_input_tokens':sorted(r['input_tokens'] or 0 for r in full[m])[210],
               'reasoning':{c:reasoning_tokens(m,c) for c in ['target_only_mcq','full_mcq']}} for m in MODELS}

    data={
        'purpose':'Exploratory Luna-Haiku gap analysis for the KICS paper; derived from saved responses after results were known. No new model calls, gold, prompts or scores changed.',
        'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [joined,DATA/'dialogues.jsonl']},
        'long_output_threshold_tokens':LONG_OUTPUT,
        'notes':[
            'Long output is a proxy for Claude adaptive thinking; Claude CLI output_tokens are assumed to include thinking and are not reported separately.',
            'The model decides when to think, so the long/short split is observational, not a causal effect of thinking.',
            'Accuracy denominators count format errors as wrong; error_profile counts valid-format wrong answers only.',
            'Dataset items are candidate status; dialogues were generated and reviewed by gpt-6.1-sol and claude-sonnet-5-5.',
        ],
        'full_mcq_by_gold_role':by_role,
        'full_mcq_error_profile':error_profile,
        'luna_vs_haiku_full_mcq':luna_haiku,
        'accuracy_by_output_length':output_length,
        'full_mcq_by_generator':by_generator,
        'tokens':tokens,
    }
    OUT.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    print(OUT.relative_to(ROOT))


if __name__=='__main__':
    main()
