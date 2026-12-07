"""batch2_v1 실행 결과 요약: 조건별 정확도, 문맥 이득, 셀별 정확도, pair 종류별 일관성 (family cluster bootstrap)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, "src")
from koimplicit.benchmark import join_gold  # noqa: E402
from koimplicit.bootstrap import cluster_bootstrap, paired_item_difference  # noqa: E402
from koimplicit.metrics import entity_accuracy, distractor_error_rate, pair_consistency, metric_table  # noqa: E402

run_dir = Path(sys.argv[1])
gold = [json.loads(l) for l in open("data/processed/batch2_v1/gold.jsonl", encoding="utf-8")]
norm = [json.loads(l) for l in open(run_dir / "normalized.jsonl", encoding="utf-8")]
rows = join_gold(norm, gold)
N_BOOT, SEED, CL = 2000, 20261010, "family_id"
out = {"run_dir": str(run_dir), "n_rows": len(rows), "cluster": CL, "n_boot": N_BOOT}


def ci(rs, stat):
    return cluster_bootstrap(rs, CL, stat, n_boot=N_BOOT, seed=SEED)


conds = sorted({r["condition"] for r in rows})
out["accuracy"] = {}
for c in conds:
    sub = [r for r in rows if r["condition"] == c]
    out["accuracy"][c] = {
        "all": {**entity_accuracy(sub).as_dict(), **ci(sub, entity_accuracy)},
        "by_dataset": metric_table(sub, "dataset", entity_accuracy),
        "by_context_need": metric_table(sub, "context_need", entity_accuracy),
        "by_gold_role": metric_table(sub, "gold_role", entity_accuracy),
        "by_distractor_present": metric_table(sub, "distractor_present", entity_accuracy),
        "by_speaker_changed": metric_table(sub, "speaker_changed", entity_accuracy),
        "by_template": metric_table(sub, lambda r: r["item_id"][0], entity_accuracy),
        "distractor_error_rate": distractor_error_rate(sub).as_dict(),
    }
out["context_benefit_full_minus_target"] = ci(rows, paired_item_difference("full_mcq", "target_only_mcq"))
out["context_benefit_by_context_need"] = {
    k: ci([r for r in rows if r.get("context_need") == k], paired_item_difference("full_mcq", "target_only_mcq"))
    for k in sorted({str(r.get("context_need")) for r in rows}) if k != "None"
}

kinds = sorted({p.split(":", 1)[1] for r in rows for p in (r.get("pair_ids") or [])})
out["pairs"] = {}
for c in conds:
    for kind in kinds:
        sub = []
        for r in rows:
            if r["condition"] != c:
                continue
            ids = [p for p in (r.get("pair_ids") or []) if p.endswith(":" + kind)]
            if ids:
                sub.append({**r, "pair_ids": ids})
        pc = pair_consistency(sub)
        if pc["n_pairs"] == 0:
            continue
        out["pairs"][f"{c}|{kind}"] = {
            **pc,
            "pair_accuracy_ci": ci(sub, lambda rs: pair_consistency(rs)["pair_accuracy"]["value"]),
            "paired_harm_ci": ci(sub, lambda rs: pair_consistency(rs)["paired_harm"]["value"]),
        }
json.dump(out, sys.stdout, ensure_ascii=False, indent=1, default=str)


# 민감도: (1) 두 조건 모두 parse ok인 공통 집합, (2) 이름으로 답한 invalid를 후보 이름으로 매핑(사후 매핑, 주 결과 아님)
ok_items = {i for i in {r["item_id"] for r in rows} if all(r["parse_status"] == "ok" for r in rows if r["item_id"] == i)}
common = [r for r in rows if r["item_id"] in ok_items]
sens = {"common_ok_items": len(ok_items)}
for c in conds:
    sub = [r for r in common if r["condition"] == c]
    sens[f"common_ok|{c}"] = {**entity_accuracy(sub).as_dict(), **ci(sub, entity_accuracy)}
sens["common_ok|context_benefit"] = ci(common, paired_item_difference("full_mcq", "target_only_mcq"))


def remap(r):
    if r["parse_status"] != "invalid":
        return r
    try:
        name = json.loads(r.get("raw_text") or "{}").get("entity_id")
    except json.JSONDecodeError:
        return r
    hit = [c["entity_id"] for c in r["candidates"] if name in (c.get("label"), *(c.get("aliases") or []))]
    if len(hit) != 1:
        return r
    return {**r, "predicted_entity_id": hit[0], "parse_status": "ok", "name_mapped": True}


mapped = [remap(r) for r in rows]
for c in conds:
    sub = [r for r in mapped if r["condition"] == c]
    sens[f"name_mapped|{c}"] = {**entity_accuracy(sub).as_dict(), "n_mapped": sum(bool(r.get("name_mapped")) for r in sub)}
print(json.dumps(sens, ensure_ascii=False, indent=1), file=sys.stderr)
