"""Select a reproducible balanced subset without changing dialogues or gold."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
from itertools import combinations
import csv
import hashlib
import json
from pathlib import Path

from koimplicit.benchmark import load_model_config
from koimplicit.payload import build_payload
from koimplicit.schema import load_dataset, write_jsonl
from koimplicit.scenarios import load_scenarios, save_scenarios
from koimplicit.validate import check_payload, validate_samples
from koimplicit.variations import pair_manifest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT/'datasets/expansion600_v2'
INTAKE = ROOT/'results/analysis/expansion600_human_intake.json'
OUT = ROOT/'datasets/expansion420_balanced_v1'
SCENARIOS = ROOT/'datasets/scenarios/expansion420_balanced_v1.jsonl'
SEED = 20261209
VARIANTS = {
    'XA': ('base','distractor','shift','shift_distractor'),
    'XB': ('speaker','addressee','third','third_distractor'),
    'XC': ('keep_other','keep_same','shift_other','shift_same'),
    'XD': ('vocative','adjacency','third_in_3p'),
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rank(value):
    return hashlib.sha256(f'{SEED}:{value}'.encode()).hexdigest()


def save(path, value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')


def select_balanced(rows, excluded, pairs):
    eligible = {r['sample_id']:r for r in rows if r['gold'] is not None and r['sample_id'] not in excluded}
    groups = defaultdict(lambda: defaultdict(list))
    for r in eligible.values(): groups[r['scenario_id'][:2]][r['scenario_id']].append(r)
    selected = set()
    for group in ('XA','XC','XD'):
        complete = [sid for sid, members in groups[group].items() if {r['variant'] for r in members} == set(VARIANTS[group])]
        n = 84 // len(VARIANTS[group])
        assert len(complete) >= n
        for sid in sorted(complete,key=rank)[:n]: selected.update(r['sample_id'] for r in groups[group][sid])
    # Keep all 17 complete B scenarios, then fill each cell to 21. The small
    # exact DP maximizes retained structural pairs among the incomplete families.
    b = groups['XB']; full = [sid for sid, members in b.items() if len(members)==4]
    assert len(full)==17
    for sid in full: selected.update(r['sample_id'] for r in b[sid])
    need = 21-len(full)
    states = {(0,0,0,0): ((0,0), ())}
    for sid in sorted(set(b)-set(full),key=rank):
        members = sorted(b[sid],key=lambda r:rank(r['sample_id']))
        options = [subset for n in range(len(members)+1) for subset in combinations(members,n)]
        next_states = {}
        for counts,(score,ids) in states.items():
            for subset in options:
                chosen = {r['sample_id'] for r in subset}
                delta = tuple(sum(r['variant']==v for r in subset) for v in VARIANTS['XB'])
                new_counts = tuple(a+c for a,c in zip(counts,delta))
                if max(new_counts)>need: continue
                retained = [p for p in pairs if p['scenario_id']==sid and {p['a'],p['b']} <= chosen]
                new_score = (score[0]+sum(p['is_single_variable_pair'] for p in retained),score[1]+len(retained))
                if new_counts not in next_states or new_score>next_states[new_counts][0]:
                    next_states[new_counts] = (new_score, ids+tuple(sorted(chosen,key=rank)))
        states = next_states
    selected.update(states[(need,)*4][1])
    for role in ('speaker','addressee','third_party'):
        pool = [r['sample_id'] for members in groups['XN'].values() for r in members if r['role']==role]
        assert len(pool)>=28
        selected.update(sorted(pool,key=rank)[:28])
    assert len(selected)==420 and not selected & excluded
    return selected, eligible


def main():
    assert not OUT.exists() and not SCENARIOS.exists(), 'Selection already exists; preserve frozen selection'
    intake = json.loads(INTAKE.read_text())
    assert intake['summary']['received_items']==81 and not intake['summary']['missing_assignments']
    review = json.loads((ROOT/'results/analysis/expansion600_v2_review.json').read_text())
    source_pairs = json.loads((SOURCE/'pairs.json').read_text())['pairs']
    excluded = {r['sample_id'] for r in intake['items'] if r['flags'] or r['note_flags']}
    assert len(excluded)==42
    sources = [SOURCE/'dialogues.jsonl', SOURCE/'labels.jsonl', SOURCE/'pairs.json', INTAKE,
               ROOT/'datasets/scenarios/expansion600_v2.jsonl', ROOT/'results/analysis/expansion600_v2_review.json',
               ROOT/'annotations/expansion600_v2_team3/assignment_manifest.json']
    sources += [ROOT/s['file'] for s in intake['submissions']]
    protected = {str(p.relative_to(ROOT)):sha(p) for p in sources}
    selected, eligible = select_balanced(review['items'],excluded,source_pairs)
    retained_pairs = {p['pair_id'] for p in source_pairs if {p['a'],p['b']} <= selected}
    followup = {r['sample_id']:r for r in intake['items']}
    original = {s.sample_id:s for s in load_dataset(SOURCE)}
    samples = []
    for sid in sorted(selected):
        s = original[sid].model_copy(deep=True)
        source_links = list(s.record.pair_ids)
        s.record.pair_ids = [p for p in source_links if p in retained_pairs]
        s.record.version = OUT.name
        s.label.validation_metadata['balanced_selection'] = {
            'source_dataset':SOURCE.name, 'seed':SEED, 'selection_manifest':'selection_manifest.json',
            'original_pair_ids':source_links, 'removed_incomplete_pair_ids':sorted(set(source_links)-retained_pairs),
            'human_followup_count':int(sid in followup),
            'human_followup_reference':({'review_id':followup[sid]['review_id'],'assignment':followup[sid]['assignment'],
                                         'intake_sha256':protected[str(INTAKE.relative_to(ROOT))]} if sid in followup else None),
            'annotation_status_preserved':True, 'official_benchmark_run':False}
        assert s.label.annotation_status=='candidate' and s.label.gold_referent_id is not None
        samples.append(s)
    scenarios = [s for s in load_scenarios(ROOT/'datasets/scenarios/expansion600_v2.jsonl') if s.scenario_id in {s.record.scenario_id for s in samples}]
    validation = validate_samples(samples,scenarios,ROOT/'prompts/mcq_v1.json')
    assert validation['n_errors']==0, validation
    pairs = pair_manifest(samples)
    assert not pairs['problems']
    items,gold,skipped = build_payload(samples,SEED,include_unreviewed=True)
    assert len(items)==420 and not skipped
    for model in ('codex_cli','claude_code_cli_sonnet','claude_code_cli'):
        assert not check_payload(items,gold,load_model_config(ROOT/'configs/models.json',model),ROOT/'prompts/mcq_v1.json',ROOT/'prompts/qa_v1.json')
    statuses = []
    for r in review['items']:
        sid = r['sample_id']
        status = 'selected' if sid in selected else 'quality_excluded' if sid in excluded else 'ambiguity_control_separate' if r['gold'] is None else 'balance_reserve'
        reasons = followup[sid]['flags']+followup[sid]['note_flags'] if sid in excluded else []
        statuses.append({'sample_id':sid,'scenario_id':r['scenario_id'],'group':r['scenario_id'][:2],
                         'variant':r['variant'],'status':status,'reasons':reasons})
    group_counts = Counter(s.record.scenario_id[:2] for s in samples)
    cells = {g:dict(Counter(s.record.variant for s in samples if s.record.scenario_id.startswith(g))) for g in VARIANTS}
    assert dict(group_counts)=={g:84 for g in ['XA','XB','XC','XD','XN']}
    for g,counts in cells.items(): assert set(counts.values())=={84//len(VARIANTS[g])}
    human_pairs = {p['source_pair_id']:p for p in intake['pairs']}
    pair_analysis = [{**p,'human_followup':human_pairs.get(p['pair_id']),
                      'single_variable_analysis_status':'excluded_compound' if not p['is_single_variable_pair'] else 'structural_candidate_human_pair_review_pending'} for p in pairs['pairs']]
    summary = {'n_samples':420,'n_scenarios':len(scenarios),'group_counts':dict(group_counts),'variant_counts':cells,
               'naturalistic_roles':dict(Counter(s.derived.gold_referent_role for s in samples if s.record.dataset=='naturalistic')),
               'overall_roles':dict(Counter(s.derived.gold_referent_role for s in samples)),
               'scenario_counts':dict(Counter(s.scenario_id[:2] for s in scenarios)),
               'disposition_counts':dict(Counter(s['status'] for s in statuses)),
               'retained_pairs':pairs['n_pairs'],'structural_single_pairs':pairs['n_single_variable'],'compound_pairs':pairs['n_compound'],
               'human_followup_items':sum(s.sample_id in followup for s in samples),'validation_errors':0,
               'validation_warnings':validation['n_warnings'],'payload_leak_issues':0,
               'annotation_status':'candidate','all_human_verified':False,'benchmark_run':False}
    manifest = {'created_at':datetime.now(timezone.utc).isoformat(),'seed':SEED,'source_sha256':protected,
                'script_sha256':sha(Path(__file__)),'selection_policy':[
                    'Exclude all 42 human field/note follow-up items conservatively; exclusion is not a claim that each item is invalid.',
                    'Keep gold-missing controls separate from accuracy evaluation.',
                    'Equal group counts and equal variant counts: 84 per A/B/C/D/N; A/B/C 21 per variant, D 28 per variant, N 28 per role.',
                    'A/C/D: select complete scenario blocks by SHA256(seed:scenario_id). N: rank by SHA256(seed:sample_id) within role.',
                    'B: preserve all 17 complete eligible scenarios; fill each variant to 21 via exact DP maximizing retained structural-single pairs, then all pairs, using deterministic hash-order ties.',
                    'No benchmark outputs used. Text, gold, author variables and annotation status stay unchanged. Only version and incomplete pair links change in copied records.',
                    'This balances item counts, not independent scenario counts or overall speaker/addressee/third-party roles. Cluster inference by scenario.',
                    'Compound pairs excluded from single-variable analysis; automatic structural checks do not establish human-validated minimal pairs.'
                ],'summary':summary,'items':statuses,'pair_analysis':pair_analysis}
    OUT.mkdir(parents=True)
    write_jsonl((s.record.model_dump(mode='json') for s in samples),OUT/'dialogues.jsonl')
    write_jsonl((s.label.model_dump(mode='json') for s in samples),OUT/'labels.jsonl')
    save_scenarios(scenarios,SCENARIOS)
    for filename,data in [('selection_manifest.json',manifest),('summary.json',summary),('pairs.json',pairs),('validation_report.json',validation)]:save(OUT/filename,data)
    with (OUT/'selection_decisions.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=['sample_id','scenario_id','group','variant','status','reasons']);writer.writeheader()
        writer.writerows({**r,'reasons':' / '.join(r['reasons'])} for r in statuses)
    for filename,data in [('items.jsonl',items),('gold.jsonl',gold)]:write_jsonl(data,ROOT/'data/processed'/OUT.name/filename)
    save(OUT/'artifact_hashes.json',{str(p.relative_to(ROOT)):sha(p) for p in [OUT/'dialogues.jsonl',OUT/'labels.jsonl',SCENARIOS,OUT/'selection_manifest.json',ROOT/'data/processed'/OUT.name/'items.jsonl',ROOT/'data/processed'/OUT.name/'gold.jsonl']})
    for path,digest in protected.items():assert sha(ROOT/path)==digest
    print(json.dumps(summary,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
