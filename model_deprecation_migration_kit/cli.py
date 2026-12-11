"""CLI: inventory | report | check | demo. check exits 1 when any surface is BLOCKED."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .core import gate_report, load_deprecations, inventory_estate

ROOT = Path(__file__).parent.parent
DEFAULT_DEPS = ROOT / "fixtures" / "deprecations.json"
DEFAULT_ESTATE = ROOT / "fixtures" / "seeded_estate"
CLEAN_ESTATE = ROOT / "fixtures" / "clean_estate"

def main(argv=None):
    p = argparse.ArgumentParser(prog="model-deprecation-migration-kit")
    sub = p.add_subparsers(dest="cmd")
    for name in ("inventory", "report", "check", "demo"):
        sp = sub.add_parser(name)
        sp.add_argument("--estate", default=str(DEFAULT_ESTATE))
        sp.add_argument("--deprecations", default=str(DEFAULT_DEPS))
    args = p.parse_args(argv)
    cmd = args.cmd or "demo"
    estate = getattr(args, "estate", str(DEFAULT_ESTATE))
    deps = getattr(args, "deprecations", str(DEFAULT_DEPS))
    if cmd == "inventory":
        d, cur = load_deprecations(deps)
        refs = inventory_estate(estate, d, cur)
        for r in refs:
            print(f"{r.surface:10s} {r.format:4s} {r.file} :: {r.key} = {r.raw_value} -> {r.resolved_model} [{r.status}/{r.id_kind}]")
        print(f"total={len(refs)} retired={sum(1 for r in refs if r.status=='retired')}")
        return 0
    rep = gate_report(estate, deps)
    if cmd == "report":
        print(json.dumps(rep, indent=2, sort_keys=True)); return 0
    if cmd == "check":
        blocked = [s for s, v in rep["surfaces"].items() if v["verdict"] == "BLOCKED"]
        if blocked:
            print(f"check: BLOCKED surfaces: {', '.join(blocked)} ({rep['retired_references']} retired references)")
            return 1
        print("check: READY - no retired references on any surface"); return 0
    # demo
    print("Model deprecation migration kit - demo (synthetic estate, synthetic deprecation table)")
    print(f"  seeded estate: {rep['total_references']} references by format {rep['references_by_format']}, {rep['retired_references']} retired, verdict {rep['overall_verdict']}")
    for s, v in rep["surfaces"].items():
        print(f"    {s}: {v['verdict']} ({v['references']} refs, {v['retired']} retired)")
    print(f"  hard cases: {rep['hard_cases']}")
    clean = gate_report(str(CLEAN_ESTATE), deps)
    print(f"  clean control estate: {clean['total_references']} references, {clean['retired_references']} retired, verdict {clean['overall_verdict']}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
