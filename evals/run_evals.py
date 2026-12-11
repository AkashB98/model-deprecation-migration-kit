#!/usr/bin/env python3
"""Golden evals: pin the planted retired references, hard cases, and gate verdicts.
Writes evals/eval_report.json (sorted keys, no timestamps -> byte-stable)."""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
from model_deprecation_migration_kit.core import gate_report
ROOT = pathlib.Path(__file__).parent.parent
DEPS = ROOT / "fixtures" / "deprecations.json"

def main():
    seeded = gate_report(str(ROOT / "fixtures" / "seeded_estate"), str(DEPS))
    clean = gate_report(str(ROOT / "fixtures" / "clean_estate"), str(DEPS))
    hc = seeded["hard_cases"]
    scenarios = []
    def sc(name, cond, detail):
        scenarios.append({"name": name, "passed": bool(cond), "detail": detail})
    sc("seeded_total_references", seeded["total_references"] == 23, f"total={seeded['total_references']}")
    sc("seeded_by_format", seeded["references_by_format"] == {"env": 3, "json": 13, "toml": 3, "txt": 4}, f"by_format={seeded['references_by_format']}")
    sc("seeded_retired_references", seeded["retired_references"] == 11, f"retired={seeded['retired_references']}")
    sc("env_indirection_found", hc["env_indirection_total"] == 2 and hc["env_indirection_retired"] == 1, f"hard={hc}")
    sc("fallback_retired_found", hc["fallback_retired"] == 2, f"fallback_retired={hc['fallback_retired']}")
    sc("floating_alias_retired_found", hc["floating_alias_retired"] == 1, f"floating={hc['floating_alias_retired']}")
    sc("dated_snapshot_retired_found", hc["dated_snapshot_retired"] >= 5, f"dated={hc['dated_snapshot_retired']}")
    sc("eval_baseline_invalidated", hc["eval_baseline_invalidated"] == 1, f"baseline={hc['eval_baseline_invalidated']}")
    sc("seeded_all_surfaces_blocked", all(v["verdict"] == "BLOCKED" for v in seeded["surfaces"].values()), f"verdicts={ {k: v['verdict'] for k, v in seeded['surfaces'].items()} }")
    sc("clean_surfaces_unflagged", clean["retired_references"] == 0 and all(v["verdict"] == "READY" for v in clean["surfaces"].values()), f"clean_retired={clean['retired_references']}")
    sc("clean_total_references", clean["total_references"] == 23, f"clean_total={clean['total_references']}")
    sc("deadline_ordering", seeded["deadline_order"] and seeded["deadline_order"][0]["retire_on"] == "2026-01-15" and [d["retire_on"] for d in seeded["deadline_order"]] == sorted(d["retire_on"] for d in seeded["deadline_order"]), f"first={seeded['deadline_order'][0] if seeded['deadline_order'] else None}")
    sc("replacements_mapped", all(r["replacement"] for r in seeded["references"] if r["status"] == "retired"), "every retired reference carries a replacement")
    report = {"passed": sum(1 for s in scenarios if s["passed"]), "total": len(scenarios),
              "scenarios": scenarios,
              "seeded_summary": {"total_references": seeded["total_references"], "references_by_format": seeded["references_by_format"],
                                 "retired_references": seeded["retired_references"], "hard_cases": hc,
                                 "surfaces": {k: v["verdict"] for k, v in seeded["surfaces"].items()}},
              "clean_summary": {"total_references": clean["total_references"], "retired_references": clean["retired_references"],
                                "surfaces": {k: v["verdict"] for k, v in clean["surfaces"].items()}}}
    out = pathlib.Path(__file__).parent / "eval_report.json"
    out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Wrote {out}")
    print(f"evals: {report['passed']}/{report['total']} passed")
    for s in scenarios: print(f"  {'PASS' if s['passed'] else 'FAIL'} {s['name']}: {s['detail']}")
    return 0 if report["passed"] == report["total"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
